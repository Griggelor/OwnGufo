"""One opt-in, synthetic Nano Studio replay against a running loopback server."""
import argparse
import hashlib
import http.client
import itertools
import json
from pathlib import Path
import re
import secrets
import socket
import sys
import threading
import time

import long73
import pairs72
import probe70
import profile87
from smoke71 import Stop, unique

PREFIXES = ("/v1", "/api/v1")
LIMIT = 1 << 20
SHORT_HASH = "7ce52a489bea0f2acd432ca11e1a35c7104755fd4166333d9ffe86ceb55e814e"
SETTINGS = dict(seed=85, top_p=1, top_k=0, min_p=.01, presence_penalty=1,
                reasoning_effort="high", max_tokens=2048, verified_fields=32)


def require(ok, code):
    if not ok:
        raise Stop(code)


def parse(raw):
    def invalid(_):
        raise Stop("invalid_number")
    require(len(raw) <= LIMIT, "size")
    result = json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=invalid)
    require(isinstance(result, dict), "json_object")
    return result


def integer(value, low=0, high=1_000_000):
    require(type(value) is int and low <= value <= high, "counter")
    return value


def millis(value):
    require(type(value) in (float, int) and 0 < value <= 1_000_000, "time")
    return value


def fixture(report, long):
    """Recreate locally. No message, URL or model ID comes from a report."""
    context = long73.CONTEXT if long else 8192
    import profile88
    diagnostic = report.get("trial88") == "observe" and "trial87" not in report
    require(report.get("adapter_revision") == "G88" and report.get("generation") == 88
            and report.get("verdict") == "pass" and report.get("reasons") == []
            and (diagnostic or ("trial88" not in report and report.get("trial87") == "profile"))
            and report.get("argmax_original") is False and report.get("chats") == 1
            and report.get("requested_context") == context
            and report.get("temperature") == 1 and len(report["requests"]) == 1
            and report["run_info"]["unchanged"] is True and (diagnostic or "series_id" not in report["run_info"]),
            "studio_report")
    require(not (profile88.check(report, "observe") if diagnostic else profile87.check(report, "profile")), "studio_profile")
    sample = report["studio_sample"]
    require(all(type(sample[k]) is type(v) and sample[k] == v for k, v in SETTINGS.items()),
            "studio_settings")
    row = report["requests"][0]
    require(row["step"] == ("studio_long" if long else "studio_sample")
            and row["cache"] == "miss" and integer(row["cached_tokens"]) == 0
            and integer(row["cache_restore_bytes"]) == 0 and row["finish"] == "stop"
            and integer(row["prefill_tokens"], 1) == integer(row["prompt_tokens"], 1, context-2048)
            and integer(row["generated_tokens"], 1, 2048)
            and integer(row["draft_accepted"]) <= integer(row["draft_proposed"], 1)
            and row["draft_accepted"] <= row["generated_tokens"]
            and integer(row["draft_rounds"], 1) <= row["draft_proposed"]
            and pairs72.clock_valid(row)
            and pairs72.rate_valid(row, "decode", row["generated_tokens"])
            and pairs72.rate_valid(row, "prefill", row["prefill_tokens"]), "studio_evidence")
    if long:
        cal = report["studio_calibration"]
        require(cal["target"] == row["prompt_tokens"] == long73.STUDIO_TARGET
                and cal["max_tokens"] == 2048 and cal["fixture"] == 86
                and isinstance(cal["counts"], list) and 2 <= len(cal["counts"]) <= long73.MAX_COUNTS
                and all(integer(n, 1) for n in cal["counts"]) and cal["target"] not in cal["counts"][:-1]
                and cal["counts"][-1] == cal["target"]
                and cal["fixture_digest"] == sample["fixture_digest"], "calibration")
        n = integer(cal["rows"], 1, long73.MAX_ROWS)
        tags = integer(cal["tags"], 0, len(long73.TAGS))
        body = probe70.studio_payload(list(itertools.islice(long73._rows(), n)), tags)
    else:
        require("studio_calibration" not in report, "unexpected_long")
        body = probe70.studio_payload()
        require(hashlib.sha256(body).hexdigest() == SHORT_HASH, "short_fixture")
    require(hashlib.sha256(body).hexdigest() == sample["fixture_digest"], "fixture_digest")
    return body


def endpoint(port, prefix, model):
    require(type(port) is int and 1 <= port <= 65535 and prefix in PREFIXES, "endpoint")
    require(isinstance(model, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_./:+@-]{0,255}", model)
            and ".." not in model and "//" not in model, "local_model_id")


def post(port, prefix, body, seconds):
    """Literal IPv4 socket. No discovery, credentials, proxy, redirects or retry."""
    started = time.perf_counter()
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=seconds)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as wire:
        wire.settimeout(min(5, seconds))
        wire.connect(("127.0.0.1", port))
        wire.settimeout(seconds)
        conn.sock = wire

        def expire():
            try:
                wire.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

        timer = threading.Timer(max(0, seconds - (time.perf_counter() - started)), expire)
        timer.daemon = True
        timer.start()
        try:
            conn.request("POST", prefix + "/chat/completions", body,
                         {"Content-Type": "application/json", "Connection": "close"})
            with conn.getresponse() as response:
                require(response.status == 200, "http_" + str(response.status))
                require(response.length is None or response.length <= LIMIT, "size")
                raw = response.read(LIMIT + 1)
                require(not response.length, "truncated")
            elapsed = time.perf_counter() - started
            require(elapsed < seconds, "deadline")
            return parse(raw), round(elapsed * 1000, 3)
        finally:
            timer.cancel()
            conn.close()


def reference(data, elapsed, model, base):
    probe70.studio_answer(data)
    flags = ["backend_version_unverified", "weights_unverified", "context_limit_unknown",
             "effective_sampling_unverified", "power_and_warmup_unverified",
             "output_token_identity_unknown"]
    out = dict(verified_fields=32, client_ms=millis(elapsed))
    if "model" not in data:
        flags.append("model_echo_missing")
    elif data["model"] != model:
        flags.append("model_echo_mismatch")
    usage = data.get("usage") if data.get("usage") is not None else {}
    require(isinstance(usage, dict), "usage")
    gufo = usage.get("gufo", {})
    details = usage.get("prompt_tokens_details", {})
    require(isinstance(gufo, dict) and isinstance(details, dict), "usage")
    for source, key, dest in (
            (usage, "prompt_tokens", "prompt_tokens"), (usage, "completion_tokens", "generated_tokens"),
            (usage, "draft_tokens", "draft_proposed"), (usage, "draft_tokens_accepted", "draft_accepted"),
            (gufo, "draft_rounds", "draft_rounds"), (gufo, "prefill_tokens", "prefill_tokens")):
        if key in source:
            out[dest] = integer(source[key])
    for key in ("prompt_tokens", "generated_tokens"):
        if key not in out:
            flags.append(key + "_missing")
        else:
            integer(out[key], 1, 2048 if key == "generated_tokens" else 1_000_000)
            if out[key] != base[key]:
                flags.append(key + "_different")
    if "total_tokens" in usage and {"prompt_tokens", "generated_tokens"} <= out.keys():
        require(integer(usage["total_tokens"]) == out["prompt_tokens"] + out["generated_tokens"], "total")
    if {"draft_accepted", "draft_proposed"} <= out.keys():
        require(out["draft_accepted"] <= out["draft_proposed"], "drafts")
    if {"draft_accepted", "generated_tokens"} <= out.keys():
        require(out["draft_accepted"] <= out["generated_tokens"], "drafts")
    if not out.get("draft_proposed"):
        flags.append("draft_activity_unproven")
    cached = [integer(s["cached_tokens"]) for s in (usage, details) if "cached_tokens" in s]
    if cached:
        require(len(set(cached)) == 1, "cache_conflict")
        out["cached_tokens"] = cached[0]
        if "prefill_tokens" in out and "prompt_tokens" in out:
            require(out["prefill_tokens"] + cached[0] == out["prompt_tokens"], "prefill_work")
    for k in ("cache_hit", "cache_disk_hit"):
        if k in gufo:
            require(type(gufo[k]) is bool, "cache")
    restored = integer(gufo.get("cache_restore_bytes", 0), 0, 2**64 - 1)
    if any(cached) or gufo.get("cache_hit") or gufo.get("cache_disk_hit") or restored:
        out["cache"] = "hit"
        flags.append("reference_cache_used")
    elif not cached or gufo.get("cache_hit") is not False or gufo.get("cache_disk_hit") is not False or (
            "prefill_tokens" not in out or "prompt_tokens" not in out):
        flags.append("reference_cache_unknown")
    else:
        out["cache"] = "miss"
    for phase, tokens in (("prefill", "prefill_tokens"), ("decode", "generated_tokens"), ("ttft", None)):
        key = phase + "_ms"
        if key not in gufo:
            flags.append(key + "_missing")
            continue
        if phase == "prefill" and out.get(tokens) == 0 and type(gufo[key]) in (int, float) and gufo[key] == 0:
            continue
        ms = millis(gufo[key])
        require(.000001 <= ms <= elapsed + .051, "reference_clock")
        out[key] = ms
        if tokens and out.get(tokens):
            out[phase + "_tps"] = round(1000 * out[tokens] / ms, 2)
    if "prefill_ms" in out and "ttft_ms" in out:
        require(out["prefill_ms"] <= out["ttft_ms"] + .051, "reference_clock")
    return out, flags


def run(path, port, prefix, model, long, interactive=False):
    endpoint(port, prefix, model)
    require(path.suffix.lower() == ".json" and not str(path).startswith(("//", "\\\\"))
            and path.is_file(), "local_json")
    with path.open("rb") as f:
        report = parse(f.read(LIMIT + 1))
    body = fixture(report, long)
    base = report["requests"][0]
    if interactive:
        print("Nur bereits geladenes lokales Nano mit Gufo 0.46 verwenden. Keine Cloud-Weiterleitung.")
        print("Ein POST an 127.0.0.1", port, prefix, "Modell", model,
              "G88-Eingabetokens", base["prompt_tokens"], "Ausgabelimit 2048.")
        if input("Jetzt senden? [ja/Nein] ").strip().lower() != "ja":
            print("Abgebrochen. Keine Anfrage.")
            return 0
    payload = parse(body)
    payload["model"] = model
    name = "Nano-G88-Referenz-" + secrets.token_hex(8) + ".json"
    target = path.with_name(name)
    summary = dict(schema="nano-reference-88", mode="long" if long else "short",
                   fixture_digest=hashlib.sha256(body).hexdigest(), comparable=False,
                   status="incomplete", requested_context=report["requested_context"],
                   own={k: base[k] for k in ("prompt_tokens", "prefill_tokens", "cached_tokens",
                        "generated_tokens", "client_ms", "ttft_ms", "prefill_ms", "decode_ms",
                        "prefill_tps", "decode_tps", "draft_proposed", "draft_accepted", "draft_rounds")})
    target.touch(exist_ok=False)
    pairs72.replace_report(target, summary)
    print("Bericht neben der Eingabedatei", name, flush=True)
    try:
        data, elapsed = post(port, prefix, json.dumps(payload).encode(), 300 if long else 120)
        ref, flags = reference(data, elapsed, model, base)
    except (Stop, ValueError, TypeError, KeyError, AttributeError, IndexError, RecursionError,
            OSError, http.client.HTTPException, OverflowError) as exc:
        summary.update(status="failed", error=str(exc) if isinstance(exc, Stop) else "transport_or_format")
        pairs72.replace_report(target, summary)
        raise
    summary.update(status="fields_verified", reference=ref, limitations=flags)
    pairs72.replace_report(target, summary)
    print("32 Felder korrekt. Einzelmessungen ohne Geschwindigkeitsurteil.")
    for title, row in (("G88", summary["own"]), ("Referenz", ref)):
        print(title, "HTTP ms", row["client_ms"], "Decode Token/s", row.get("decode_tps", "unbekannt"))
    print("Grenzen", ", ".join(flags))
    return 0


def main(args=None):
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--check-install", action="store_true")
    cli.add_argument("--report", type=Path)
    cli.add_argument("--model")
    cli.add_argument("--port", type=int)
    cli.add_argument("--api-prefix", choices=PREFIXES, default="/v1")
    cli.add_argument("--long", action="store_true")
    args = sys.argv[1:] if args is None else args
    opts = cli.parse_args(args)
    if opts.check_install:
        require(probe70.config.ADAPTER_REVISION == "G88" and
                hashlib.sha256(probe70.studio_payload()).hexdigest() == SHORT_HASH, "installation")
        print("G88 reference OK")
        return 0
    if not args:
        path = Path(input("Lokaler G88-Studio-JSON-Bericht (Pfad hierher ziehen): ").strip().strip('"'))
        mode = input("Last wie im Bericht [kurz/lang]: ").strip().lower()
        require(mode in ("kurz", "lang"), "mode")
        port = int(input("Port des laufenden lokalen Lemonade-Servers [13305]: ").strip() or "13305")
        prefix = input("API-Pfad /v1 oder /api/v1 [/v1]: ").strip() or "/v1"
        model = input("Genaue lokale Nano-Modell-ID: ").strip()
        return run(path, port, prefix, model, mode == "lang", True)
    require(opts.report is not None, "report_required")
    return run(opts.report, opts.port, opts.api_prefix, opts.model, opts.long)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Stop as exc:
        print("Abbruch", exc)
    except (ValueError, KeyError, TypeError, IndexError, AttributeError, RecursionError, OverflowError,
            OSError, http.client.HTTPException, EOFError, KeyboardInterrupt):
        print("Abbruch. Lokalen Bericht, Schreibrechte und laufenden Server pruefen.")
    raise SystemExit(2)
