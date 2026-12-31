"""Read local Gufo HTTP logs one line at a time. Export only allowlisted counters."""
from datetime import datetime
import json
from pathlib import Path
import re
import sys

CHAT = ("/v1/chat/completions", "/api/v1/chat/completions")
STAMP = re.compile(r"(\d{4}-\d\d-\d\d[ T]\d\d:\d\d:\d\d)(?:[.,](\d{1,6}))?")
COLOR = re.compile(r"\x1b\[[0-9;]*m")
MAX_LINE = 64 * 1024
MAX_CHAT = 10000
INTEGERS = ("prompt_tokens prefill_tokens cached_tokens generated_tokens draft_accepted "
            "draft_proposed draft_rounds cache_restore_bytes cache_snapshot_bytes "
            "cache_captured_capacity_bytes cache_global_ledger_bytes common_prefix_tokens "
            "nearest_checkpoint_tokens max_tokens images").split()
TIMES = ("duration_ms ttft_ms decode_tps prefill_tps cache_restore_ms cache_snapshot_ms "
         "client_ttft_ms client_ms").split()


def require(ok):
    if not ok:
        raise ValueError("invalid log evidence")


def number(fields, key, decimal=False):
    if key not in fields:
        return None
    s = fields[key]
    if decimal:
        require(re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,6})?", s))
        return float(s)
    require(re.fullmatch(r"[0-9]{1,19}", s))
    return int(s)


def interval(prefix):
    # Prefer the engine's own (innermost) civil clock. Never mix with adapter time.
    matches = list(STAMP.finditer(prefix))
    if not matches:
        return None
    stamp, digits = matches[-1].groups()
    dt = datetime.fromisoformat(stamp)
    base = ((dt.toordinal() * 86400 + dt.hour * 3600 + dt.minute * 60 + dt.second)
            * 1000000 + int((digits or "").ljust(6, "0")))
    return base, base + 10 ** (6 - len(digits or ""))


def latency(first, last):
    if not first or not last or last[1] < first[0]:
        return None
    return [round(max(0, last[0] - first[1]) / 1000, 3),
            round((last[1] - first[0]) / 1000, 3)]


def metrics(f, context):
    row = {key: number(f, key) for key in INTEGERS if key in f}
    row.update({key: number(f, key, True) for key in TIMES if key in f})
    prompt, fresh, cached, generated = (row[k] for k in INTEGERS[:4])
    require(0 < prompt == fresh + cached and (not context or prompt + generated <= context))
    require(f["cache"] in ("memory", "disk", "miss") and f["finish"] in (
        "stop", "stop_sequence", "length", "tool_calls"))
    require((f["cache"] == "miss") == (cached == 0))
    reuse = f.get("cache_reuse", {"miss": "none", "memory": "memory", "disk": "disk"}[f["cache"]])
    require((f["cache"], reuse) in (("memory", "live"), ("memory", "ram"),
            ("memory", "memory"), ("disk", "disk"), ("miss", "none")))
    require(cached or not (row.get("cache_restore_ms") or row.get("cache_restore_bytes")))
    require(0 <= row["ttft_ms"] <= row["duration_ms"] and (generated <= 1 or row["decode_tps"] > 0))
    if "client_ttft_ms" in row and "client_ms" in row:
        require(row["client_ttft_ms"] <= row["client_ms"])
    if "draft_accepted" in row or "draft_proposed" in row:
        require(row["draft_accepted"] <= min(generated, row["draft_proposed"]) and
                row.get("draft_rounds", 0) <= row["draft_proposed"])
        row["accepted_output_pct"] = round(100 * row["draft_accepted"] / generated, 3) if generated else None
    row.update(finish=f["finish"], reuse=reuse,
               size="short" if prompt <= 8192 else "long" if prompt >= 65536 else "middle",
               output="brief" if generated < 256 else "extended")
    if row.get("max_tokens") and context:
        row["requested_minus_capacity"] = prompt + row["max_tokens"] - context
    return row


def totals(rows):
    tokens = sum(r["generated_tokens"] for r in rows)
    # Match the historical comparison based on rounded engine rates.
    timed = [r for r in rows if r["decode_tps"] > 0]
    elapsed = sum(r["generated_tokens"] / r["decode_tps"] for r in timed)
    if any(r["generated_tokens"] and not r["decode_tps"] for r in rows):
        elapsed = None
    out = dict(turns=len(rows), generated_tokens=tokens, reconstructed_decode_ms=round(elapsed * 1000, 3) if elapsed else None,
               reconstructed_tps=round(tokens / elapsed, 3) if elapsed else None)
    for k in ("prompt_tokens", "prefill_tokens", "cached_tokens", "draft_accepted",
              "draft_proposed", "duration_ms", "ttft_ms", "client_ms", "client_ttft_ms"):
        out[k] = round(sum(r[k] for r in rows), 3) if rows and all(k in r for r in rows) else None
    if tokens and out["draft_accepted"] is not None:
        out["accepted_output_pct"] = round(100 * out["draft_accepted"] / tokens, 3)
    return out


class Series:
    def __init__(self):
        self.rows = []
        self.pending = {}
        self.seen = set()
        self.chain = []
        self.load = 0
        self.context = None
        self.adapter = None
        self.counts = dict(http_400=0, context_400=0, adapter_no_room=0, other_failed=0, incomplete=0,
                           malformed=0, ambiguous=0, missing_receipt=0, context_400_ms=0.0)

    def cut(self):
        self.chain.clear()
        self.counts["incomplete"] += len(self.pending)
        self.pending.clear()
        self.adapter = None

    def feed(self, line):
        if "event=" not in line and "input_tokens=" not in line:
            return
        line = COLOR.sub("", line)
        pairs = [s.split("=", 1) for s in line.split() if "=" in s]
        f = dict(pairs)
        event = f.get("event")
        if event in ("load_completed", "shutdown_requested", "unload_completed"):
            self.cut()
            self.seen.clear()
            self.load += 1
            self.context = number(f, "context_tokens")
            return
        if event == "adapter_input":
            self.adapter = None
            if f.get("route") == "v1_chat_completions":
                self.adapter = dict(adapter_bytes=number(f, "bytes"))
            return
        if self.adapter is not None:
            if event == "media_read80":
                self.adapter["adapter_images"] = number(f, "images")
            if "input_tokens" in f and "count_ms" in f and "context" in f:
                self.adapter["adapter_tokens"] = number(f, "input_tokens")
                self.adapter["adapter_context"] = number(f, "context")
                if self.adapter["adapter_tokens"] >= self.adapter["adapter_context"]:
                    # bridge.py rejects before forwarding. No engine status was seen.
                    self.counts["adapter_no_room"] += 1
                    self.rows.append(dict(load=self.load, result="adapter_no_room", **self.adapter))
                    self.adapter = None
                    self.chain.clear()
        if event not in ("received", "completed") or f.get("path") not in CHAT or f.get("method") != "POST":
            return
        require(len(f) == len(pairs) and re.fullmatch(r"[a-zA-Z0-9_.:-]{1,96}", f["request"]))
        key = f["request"]
        stamp = interval(line.partition("request=")[0])
        if event == "received":
            require(key not in self.seen and key not in self.pending)
            require(len(self.pending) < 128)
            if self.pending:
                self.adapter = None
                self.chain.clear()
                self.counts["ambiguous"] += 1
                for item in self.pending.values():
                    item["parallel"] = True
                    item["adapter"] = {}
            self.pending[key] = dict(start=stamp, body_bytes=number(f, "body_bytes"),
                                     parallel=bool(self.pending), adapter=self.adapter or {}, path=f["path"])
            self.adapter = None
            return
        require(key not in self.seen)
        self.seen.add(key)
        attempt = self.pending.pop(key, None)
        if attempt is None:
            self.counts["missing_receipt"] += 1
            attempt = dict(start=None, body_bytes=None, parallel=False, adapter={}, path=f["path"])
            self.adapter = None
        require(attempt["path"] == f["path"])
        start = attempt["start"]
        ms = number(f, "duration_ms", True)
        status = number(f, "status")
        require(ms is not None and status is not None and 100 <= status <= 599)
        bounds = latency(start, stamp)
        if start and stamp and (not bounds or not bounds[0] - .051 <= ms <= bounds[1] + .051):
            self.counts["ambiguous"] += 1
            start = None
        if self.chain:
            previous = self.chain[-1]
            gap = latency(previous["end"], start)
            if not gap or gap[1] > 10000 or previous["path"] != f["path"] or attempt["parallel"]:
                self.chain.clear()
        row = dict(load=self.load, context=self.context, status=status, duration_ms=ms, result="invalid",
                   body_bytes=attempt["body_bytes"], **attempt["adapter"])
        self.rows.append(row)
        if status == 400:
            for field in ("prompt_tokens", "max_tokens", "images"):
                if field in f:
                    row[field] = number(f, field)
            if self.context and "prompt_tokens" in row and "max_tokens" in row:
                row["requested_minus_capacity"] = row["prompt_tokens"] + row["max_tokens"] - self.context
            self.counts["http_400"] += 1
            context_error = f.get("error_code") == "context_length_exceeded"
            row["result"] = "context_400" if context_error else "other_400"
            if context_error:
                self.counts["context_400"] += 1
                self.counts["context_400_ms"] += ms
                if start and stamp and not attempt["parallel"] and f.get("outcome") == "completed":
                    self.chain.append(dict(start=start, end=stamp, path=f["path"], duration=ms))
                    return
        elif (status == 200 and f.get("outcome") == "completed"
              and not f.get("error_code") and f.get("finish") != "cancelled"):
            row.update(metrics(f, self.context))
            row["result"] = "completed"
            row["possible_retries"] = len(self.chain)
            row["first_to_http_end_ms"] = [max(0, round(ms - .05, 3)), round(ms + .05, 3)]
            if self.chain:
                first = self.chain[0]["start"]
                overhead = latency(first, start)
                require(overhead is not None)
                failed = round(sum(item["duration"] for item in self.chain), 3)
                overhead[0] = max(overhead[0], round(failed - .05 * len(self.chain), 3))
                full = latency(first, stamp)
                low, high = max(0, overhead[0] + ms - .05), overhead[1] + ms + .05
                if full:
                    low, high = max(low, full[0]), min(high, full[1])
                if low > high or overhead[0] > overhead[1]:
                    self.counts["ambiguous"] += 1
                    row["possible_retries"] = 0
                else:
                    row["before_success_ms"] = overhead
                    row["first_to_http_end_ms"] = [round(low, 3), round(high, 3)]
                    row["failed_engine_ms"] = failed
            if "adapter_tokens" in row:
                row["count_delta"] = row["prompt_tokens"] - row["adapter_tokens"]
        else:
            row["result"] = "other_failed"
            self.counts["other_failed"] += 1
        self.chain.clear()

    def report(self):
        self.cut()
        require(self.rows or self.counts["incomplete"] or self.counts["malformed"])
        self.counts["context_400_ms"] = round(self.counts["context_400_ms"], 3)
        success = [r for r in self.rows if r.get("result") == "completed"]
        self.counts["possible_retries"] = sum(r["possible_retries"] for r in success)
        self.counts["retry_groups"] = sum(bool(r["possible_retries"]) for r in success)
        groups = {}
        for r in success:
            name = f'{r["load"]}_{r["size"]}_{r["reuse"]}_{r["output"]}_{r["finish"]}'
            groups.setdefault(name, []).append(r)
        return dict(schema="warm88", comparable=False, counts=self.counts, attempts=self.rows,
                    totals=totals(success), last_three=totals(success[-3:]),
                    longest_last_three=totals([max(success[-3:], key=lambda r: r["generated_tokens"])])
                    if success else None,
                    by_class={k: totals(rows) for k, rows in groups.items()})


def analyze(stream):
    series = Series()
    for line in stream:
        require(len(line) <= MAX_LINE and len(series.rows) < MAX_CHAT)
        try:
            series.feed(line)
        except (KeyError, ValueError, OverflowError):
            series.counts["malformed"] += 1
            series.cut()
    return series.report()


def bounded_lines(handle):
    while True:
        line = handle.readline(MAX_LINE + 1)
        if not line:
            return
        require(len(line) <= MAX_LINE)
        yield line


def main(args):
    if args == ["--check-install"]:
        test = analyze(["request=r1 event=completed method=POST path=/v1/chat/completions "
                        "status=400 duration_ms=70.0 outcome=completed error_code=context_length_exceeded"])
        require(test["counts"]["context_400"] == 1 and not test["totals"]["turns"])
        print("G88 warm88 OK")
        return 0
    require("--check-install" not in args)
    if not args:
        print("Lokales Gufo-Protokoll hierher ziehen und Enter drücken.", file=sys.stderr)
        args = [input().strip()]
    source = Path(args[0].strip('"'))
    require(not str(source).startswith(("//", "\\\\")))
    options = args[1:]
    require(not options or options == ["--stdout"] or (len(options) == 2 and options[0] == "--out"))
    require(source.is_file())
    with source.open("r", encoding="utf-8-sig", errors="replace") as handle:
        report = analyze(bounded_lines(handle))
    data = json.dumps(report, indent=2, allow_nan=False)
    if options == ["--stdout"]:
        print(data)
    else:
        dest = Path(options[1]) if options else source.with_name(
            "G88-Warm-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".json")
        require(dest.suffix.lower() == ".json" and not str(dest).startswith(("//", "\\\\")))
        with dest.open("x", encoding="utf-8") as handle:
            handle.write(data + "\n")
        c = report["counts"]
        print("G88 · erfolgreiche Antworten", report["totals"]["turns"],
              "· HTTP 400", c["http_400"], "· davon Kontext", c["context_400"])
        if options:
            print("Bereinigter Bericht geschrieben.")
        else:
            print("Bericht neben der Eingabedatei", dest.name)
    if report["counts"]["malformed"] or report["counts"]["incomplete"]:
        print("Unvollständige Messung. Fehlerzähler im Bericht prüfen.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError, EOFError, IndexError, OverflowError):
        print("Keine gültige Auswertung. Logdatei und Ausgabeziel prüfen.", file=sys.stderr)
        sys.exit(2)
