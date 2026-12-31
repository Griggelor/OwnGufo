"""Local comparison of consecutive Nano G88 probes (G80 and G81 archives separately). Never starts a process."""
import ctypes as c
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
from statistics import median
import tempfile
import time

import compare71 as fixture

PATTERN = re.compile(r"Nano-G88-(6001|131k)-[0-9]{8}-[0-9]{6}-[a-f0-9]{12}\.json")

ADAPTER = Path(__file__).resolve().parents[1]
CAPS = (8192, 131072)
SCHEMES = {"381b4222-f694-41f0-9685-ff5bb260df2e": "balanced",
           "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c": "performance",
           "a1841308-3541-4fab-bc81-f71556f20b4a": "saver",
           "e9a42b02-d5df-448d-aa00-03f14749eb61": "ultimate"}


# OEM and copied plans have private GUIDs. Use an unrelated random label for
# equality within one controller process, never a persistent fingerprint.
_custom_labels = {}


def known_scheme(value):
    return isinstance(value, str) and (
        value in SCHEMES.values() or re.fullmatch("custom-[0-9a-f]{24}", value) is not None)


def valid_scheme(value):
    return value == "unknown" or known_scheme(value)


class _Unavailable(str):
    """Keep the original string API and attach a bounded diagnostic for Journal."""
    def __new__(cls, status):
        value = super().__new__(cls, "unknown")
        value.status = status
        return value


def power():
    """PowerGetActiveScheme returns a LocalFree-owned GUID in Windows byte order."""
    if os.name != "nt":
        return _Unavailable("unsupported")
    try:
        from uuid import UUID
        get = c.WinDLL("powrprof").PowerGetActiveScheme
        get.argtypes = [c.c_void_p, c.POINTER(c.c_void_p)]
        get.restype = c.c_uint32
        free = c.WinDLL("kernel32").LocalFree
        free.argtypes, free.restype = [c.c_void_p], c.c_void_p
        ptr = c.c_void_p()
        if get(None, c.byref(ptr)) != 0 or not ptr.value:
            return _Unavailable("query_failed")
        try:
            guid = UUID(bytes_le=c.string_at(ptr, 16))
        finally:
            free(ptr)
        if not guid.int:
            return _Unavailable("query_failed")
        standard = SCHEMES.get(str(guid))
        if standard:
            return standard
        key = (os.getpid(), guid)
        if key not in _custom_labels:
            _custom_labels.setdefault(key, "custom-" + secrets.token_hex(12))
        return _custom_labels[key]
    except (OSError, AttributeError):
        return _Unavailable("unavailable")


def _status(value):
    if value == "unknown":
        return getattr(value, "status", "unavailable")
    return "standard" if value in SCHEMES.values() else "custom"


def model_stat(parts):
    """Cheap change detector only. Do not read tens of GiB or record file names."""
    second = parts.model.with_name(parts.model.name.replace("-00001-", "-00002-"))
    values = []
    for path in (parts.model, second, parts.draft, parts.mmproj):
        item = path.stat()
        values.append([item.st_size, item.st_mtime_ns])
    return hashlib.sha256(json.dumps(values).encode()).hexdigest()


def replace_report(path, data):
    # A previous phase remains readable if serialization or a write fails.
    # Only called for a fresh random name reserved with exclusive creation.
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as out:
            temp = Path(out.name)
            json.dump(data, out, indent=2, allow_nan=False)
            out.flush()
            os.fsync(out.fileno())
        os.replace(temp, path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


class Journal:
    def __init__(self, path, context, engine, parts):
        self.path, self.context, self.parts = path, context, parts
        self.info = dict(id=secrets.token_hex(12), started_ms=time.time_ns()//1000000,
                         engine=engine, model_stat=model_stat(parts), scheme=power())
        self.info["scheme_status"] = _status(self.info["scheme"])
        self.info["scheme"] = str(self.info["scheme"])
        path.touch(exist_ok=False)
        self.stage("load")

    def stage(self, stage):
        replace_report(self.path, dict(verdict="incomplete", generation=88, reasons=["interrupted_or_running"],
                                       requested_context=self.context, run_info=self.info, last_stage=stage))

    def finish(self, report, *, series_scheme=None):
        try:
            same = model_stat(self.parts) == self.info["model_stat"]
        except OSError:
            same = False
        self.info.update(ended_ms=time.time_ns()//1000000, scheme_end=power(), unchanged=same)
        self.info["scheme_end_status"] = _status(self.info["scheme_end"])
        self.info["scheme_end"] = str(self.info["scheme_end"])
        changed = set()
        if not same:
            changed.add("model_changed")
        if (self.info["scheme_end"] != self.info["scheme"] or
                series_scheme is not None and self.info["scheme"] != series_scheme):
            changed.add("power_changed")
        if changed:
            report.pop("cold_image_sample", None)
            report.update(verdict="fail", reasons=sorted(set(report["reasons"]) | changed))
            if "verification_profile" in report:
                import metrics79
                report["verification_profile"] = metrics79.summarize(report)
        report["run_info"] = self.info
        replace_report(self.path, report)


class Invalid(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise Invalid(reason)


def number(value, lower=0, upper=10**9, *, integer=False):
    require(type(value) in ((int,) if integer else (int, float)) and lower <= value <= upper, "metric")
    return value


def growth_ok(report):
    # The watcher's reporting threshold is 512 MiB. Treat this much shared
    # growth after readiness as a reason to investigate before more work.
    base = report.get("initial_shared_mib")
    high = max(report["phases"].get(phase, {}).get("max_gpu_shared_mib", 0)
               for phase in ("ready", "prepare", "chat", "idle"))
    # When a poll spans a phase transition its result cannot be counted
    # in either window. Preserve that peak for the escalation decision.
    peak = report.get("peak_since_ready_mib")
    if peak is None and report.get("phase_overlaps"):
        peak = report.get("max_gpu_shared_mib", 0)
    high = max(high, peak or 0)
    return base is not None and high - base < 512


def clock_valid(row):
    """The non-streaming client encloses each measured phase, even on a cache hit.

    Keep scopes separate. Native logs round to 0.1 ms, the client and JSON
    timers to 0.001 ms. Never add intervals that may overlap.
    """
    try:
        client = number(row["client_ms"], .001)
        duration = number(row["duration_ms"], .001)
        first = number(row["ttft_ms"], .001)
        work = max(number(row[k]) for k in ("prefill_ms", "decode_ms"))
        return (first <= duration and first <= client + .050501
                and work <= client + .001001 and work <= duration + .050501
                and number(row["count_ms"]) <= client + .050501
                and number(row["cache_restore_ms"]) <= client + .050501)
    except (Invalid, KeyError, TypeError):
        return False


def rate_valid(row, phase, tokens):
    """Reconcile the native one-decimal rate with the persisted HTTP duration."""
    ms = number(row[phase+"_ms"], .001)
    rate = number(row[phase+"_tps"], .000001)
    return abs(rate * ms - 1000*tokens) <= .050001*ms + .000501*rate


def matching_mode(report, generation, fast=1):
    """G80 predates the host control. Never infer the G81 arm from a missing field."""
    if (type(generation) is not int or type(report.get("generation")) is not int
            or report["generation"] != generation):
        return False
    if generation not in (80, 81, 82, 83, 84, 85, 86, 87, 88) or type(fast) is not int or fast not in (0, 1):
        return False
    if (generation in (82, 83, 84, 85, 86, 87, 88) or "adapter_revision" in report) and (
            not isinstance(report.get("adapter_revision"), str) or
            not re.fullmatch(rf"G{generation}(?:R[0-9]+)?", report["adapter_revision"])):
        return False
    if generation == 80 and fast != 1:
        return False

    def matches(scope):
        if generation == 80:
            return "fast81" not in scope
        return type(scope.get("fast81")) is int and scope["fast81"] == fast

    if not matches(report):
        return False
    # Guard against a relabelled control or a mixture of arms in a saved file.
    for scope in (report, *report["requests"]):
        if "fast81" in scope and not matches(scope):
            return False
        if not all(matches(cell) for cell in scope.get("verify_costs", {}).values()):
            return False
    return True


def normalized(data, context, *, generation=88):
    """Read only fields needed for comparison, never copy an input object to output."""
    require(data["verdict"] == "pass" and data["reasons"] == [] and matching_mode(data, generation)
            and data["plus"] is False and data["chats"] == 1 and len(data["requests"]) == 1
            and data["capacity_check"] is True and data["hip_runtime_verified"] is True
            and data["idle_ms"] >= 60000 and data["mtp_sources"]
            and set(data["mtp_sources"]) <= {"top", "lanes"}, "run")
    if generation in (82, 83, 84, 85, 86, 87, 88):
        import cache73
        require(cache73.budget_key82(data) == (0, 8192, 0, 0), "cache_budget")
    info, task, row, load = data["run_info"], data["comparison"], data["requests"][0], data["load"]
    require(all(re.fullmatch(r"[a-f0-9]{64}", info[k]) for k in ("engine", "model_stat"))
            and re.fullmatch(r"[a-f0-9]{24}", info["id"]) and info["unchanged"] is True, "identity")
    require(info["scheme"] == info["scheme_end"] and valid_scheme(info["scheme"]), "power")
    start = number(info["started_ms"], 1, 10**14, integer=True)
    end = number(info["ended_ms"], start+60000, 10**14, integer=True)
    require(data["requested_context"] == data["context"] == load["context_tokens"] == context
            and data["temperature"] == data["reasoning_budget_tokens"] == 0
            and load["sessions"] == 1 and load["speculative"] == "mtp" and row["step"] == "compare_6001"
            and task["answer_verified"] is True and task["fixture"] == 1
            and task["max_tokens"] == fixture.LIMIT and task["target"] == fixture.TARGET, "setup")
    count = number(len(task["counts"]), 2, fixture.MAX_COUNTS, integer=True)
    require(task["counts"][-1] == fixture.TARGET and data["calibration_requests"] == count
            and data["count_completions"] == count+1, "calibration")
    rows = number(task["rows"], 1, fixture.MAX_ROWS, integer=True)
    tags = number(task["tags"], 0, len(fixture.TAGS), integer=True)
    body = fixture.payload(fixture.records()[:rows], tags)
    digest = hashlib.sha256(body).hexdigest()
    require(digest == task["fixture_digest"], "fixture")
    require(row["input_tokens"] == row["prompt_tokens"] == row["prefill_tokens"] == fixture.TARGET
            and row["cached_tokens"] == row["cache_restore_ms"] == row["cache_restore_bytes"] == 0
            and row["cache"] == "miss" and row["draft_rounds"] > 0 and row["draft_proposed"] > 0, "fresh")
    generated = number(row["generated_tokens"], 65, fixture.LIMIT, integer=True)
    key = (info["engine"], info["model_stat"], info["scheme"], digest, generated,
           number(load["draft_limit"], 1, integer=True), number(data["trunk_bytes"], 1, 2**64, integer=True),
           number(data["mtp_bytes"], 1, 2**64, integer=True), data.get("adapter_revision"))
    values = {k: number(row[k], .000001) for k in ("ttft_ms", "prefill_tps", "decode_tps", "client_ms")}
    values["count_ms"] = number(row["count_ms"])
    require(clock_valid(row), "clock")
    for phase, tokens in (("prefill", fixture.TARGET), ("decode", generated)):
        require(rate_valid(row, phase, tokens), "timing")
        values[phase+"_ms"] = row[phase+"_ms"]
    values.update(load_ms=number(load["elapsed_ms"], .001),
                  shared_mib=number(data["max_gpu_shared_mib"], 0, 4095),
                  dedicated_mib=number(data["max_gpu_dedicated_mib"], 1),
                  ram_free_mib=number(data["min_ram_free_mib"], 8192),
                  commit_free_mib=number(data["min_commit_free_mib"], 8192))
    if "series_id" in info:
        require(re.fullmatch(r"[a-f0-9]{24}", info["series_id"]), "identity")
    return dict(key=key, start=start, end=end, id=info["id"], values=values,
                series=info.get("series_id"))


def read(path):
    def no_duplicates(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), "duplicate_field")
        return obj
    require(not path.is_symlink() and path.is_file(), "file")
    with path.open("rb") as f:
        raw = f.read(256*1024+1)
    require(len(raw) <= 256*1024, "size")
    return json.loads(raw, object_pairs_hook=no_duplicates, parse_constant=lambda _: require(False, "number"))


def analyze(folder, *, generation=88):
    require(type(generation) is int and generation in (80, 81, 82, 83, 84, 85, 86, 87, 88), "generation")
    pattern = re.compile(PATTERN.pattern.replace("G88-", f"G{generation}-"))
    # Newest uninterrupted 8k -> 131k series only. No searching past a rejected run.
    paths = sorted((p for p in folder.iterdir() if pattern.fullmatch(p.name)), reverse=True,
                   key=lambda p: p.name.split("-", 3)[-1])
    def get_report(path, expected):
        require((pattern.fullmatch(path.name)[1] == "131k") == (expected == CAPS[1]), "order")
        return read(path)
    return _compare(paths, get_report, generation=generation)


def current_pair(small, large, sid):
    """Compare only this series, independently of other starts and files in the folder."""
    generation = small.get("generation") if small.get("generation") in (81, 82, 83, 84, 85, 86, 87) else 88
    return _compare([large, small], lambda report, context: report, sid, generation=generation)


def _compare(items, get_report, sid=None, *, generation=88):
    runs, ids = [], set()
    stop = None
    for item in items[:24]:
        try:
            expected = CAPS[1 - len(runs) % 2]
            entry = normalized(get_report(item, expected), expected, generation=generation)
            if sid is not None:
                require(entry["series"] == sid, "different_series")
            if expected == CAPS[0]:
                require(entry["series"] == runs[-1]["series"], "different_series")
            require(entry["id"] not in ids, "duplicate_run")
            if runs:
                require(entry["end"] <= runs[-1]["start"], "overlap")
                require(entry["key"] == runs[-1]["key"], "different_setup")
            ids.add(entry["id"])
            runs.append(entry)
        except Invalid as exc:
            stop = str(exc)
            break
        except (OSError, TypeError, ValueError, KeyError, IndexError, AttributeError, RecursionError, OverflowError):
            stop = "invalid_report"
            break
    n = len(runs)//2
    result = dict(generation=generation, pairs=n, files=len(items), unused_files=len(items)-2*n,
                  boundary=stop or ("limit" if len(items) > 24 else "end"),
                  status="no_pair", clocks_verified=False, fresh_positions=fixture.TARGET)
    if not n:
        return result
    key = runs[0]["key"]
    result.update(status="series" if n >= 3 and key[2] != "unknown" else "exploratory",
                  power_scheme=key[2], output_tokens=key[4], metrics={},
                  run_ids=[v["id"] for v in reversed(runs[:2*n])])
    # Preserve the individual timing comparisons. A median can hide a
    # slow run. Mark differences for investigation, not attribution.
    result["individual"] = []
    for i in reversed(range(n)):
        b, a = runs[2*i:2*i+2]
        flagged = []
        for name, old in a["values"].items():
            delta = b["values"][name] - old
            if name.endswith("_ms") and delta >= max(10, .05*old):
                flagged.append(name)
        result["individual"].append(dict(id_8192=a["id"], id_131072=b["id"],
                                         at_8192=a["values"], at_131072=b["values"],
                                         slower_phases=flagged))
    for name in runs[0]["values"]:
        large = [r["values"][name] for r in runs[:2*n:2]]
        small = [r["values"][name] for r in runs[1:2*n:2]]
        change = [b-a for a,b in zip(small, large)]
        summary = dict(median_8192=median(small), median_131072=median(large),
                       median_difference=round(median(change), 3),
                       min_difference=round(min(change), 3), max_difference=round(max(change), 3))
        if min(small) > 0:
            summary["median_change_pct"] = round(median(100*d/a for d,a in zip(change,small)), 2)
        result["metrics"][name] = summary
    return result


def main():
    report = analyze(ADAPTER)
    print("G88 Offline-Vergleich. Kein Modellstart. Paare:", report["pairs"],
          "Status:", report["status"], "Grenze:", report["boundary"])
    if not report["pairs"]:
        return 1
    name = time.strftime("Vergleich-G88-%Y%m%d-%H%M%S-")+secrets.token_hex(6)+".json"
    with (ADAPTER/name).open("x", encoding="utf-8") as out:
        json.dump(report, out, indent=2, allow_nan=False)
    print("Median bei 8192 und 131072 Plaetzen. Je 6001 frische Positionen. Takt separat pruefen.")
    for key, values in report["metrics"].items():
        print(key, values["median_8192"], "->", values["median_131072"])
    for index, pair in enumerate(report["individual"],1):
        if pair["slower_phases"]:
            print("Bitte pruefen, Paar", index, *pair["slower_phases"])
    print(name)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError):
        print("Bericht oder Verzeichnis nicht lesbar oder schreibbar.")
        raise SystemExit(2)
