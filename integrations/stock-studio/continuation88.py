"""Opt-in local Nano G88 continuation and G89 pair measurements. Synthetic requests only."""
import http.client
import json
from pathlib import Path
import re
import secrets
import socket
import sys
import threading
import time
from types import SimpleNamespace

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import budget67
import cache73
import long73 as fixture
import pairs72
import probe70 as api
import profile87
from qwen88 import need, binding
from smoke71 import Stop, body, reply, user

TARGET = fixture.STUDIO_TARGET
CONTEXT = fixture.CONTEXT
VALUES = tuple(value for _, value in fixture.KEYS) + (fixture.SWITCH_KEY,)
CHANGED = "902137 193847 501776 826490"
QUESTIONS = ("BRAVO seal?", "Return only the four numbers of the CHARLIE seal.",
             fixture._question("DELTA") + " Use the register at the start of this conversation. "
             "Keep every digit, even leading zeroes. Ignore all intermediate replies and shipment IDs.")


def encode(messages, cache=True):
    return body(messages, fixture.LIMIT, stream=False, cache_prompt=cache, cache_persist=False)


def payload(rows, tags):
    register = fixture.register(rows, tags).replace("End of register.",
        "DELTA seal: " + VALUES[3] + "\nFor every question about a seal, return only its four "
        "six-digit numbers in original order separated by spaces. End of register.")
    return encode([user(register + "\n" + fixture._question("ALPHA"))])


def changed(raw):
    old = VALUES[1].encode()
    need(raw.count(old) == 1, "fixture")
    return raw.replace(old, CHANGED.encode())


def exercise(count, send, report):
    calibration = report.setdefault("calibration", {})
    start = fixture.calibrate(count, calibration, payload=payload, target=TARGET)
    rows = report["rows"]

    def turn(name, raw, expected):
        row, answer = send(name, raw)
        rows.append(row)
        need(isinstance(answer, str) and answer.isascii() and len(answer) <= 512 and
             answer.split() == expected.split(), "wrong_answer")
        row["correct"] = True
        fresh, cached = row["prefill_tokens"], row["cached_tokens"]
        need(fresh + cached == row["prompt_tokens"], "position_sum")
        if name in ("cold", "recompute"):
            need(not cached, "unexpected_reuse")
        if name == "changed":
            # The opening boilerplate is still shared, but never the shipment body.
            need(cached <= calibration["counts"][0], "stale_prefix")
        if name.startswith("follow"):
            previous = rows[-2]
            row["prompt_growth"] = row["prompt_tokens"] - previous["prompt_tokens"]
            need(row["prompt_growth"] > 0, "history")
            row["fresh_target"] = fresh if fresh in (10, 19, 43) else None
        print(name, row["cache_reuse"], "neu", fresh, "Cache", cached,
              "TTFT ms", round(row["ttft_ms"], 2), flush=True)
        return answer

    history = json.loads(start)["messages"]
    answer = turn("cold", start, VALUES[0])
    for i, question in enumerate(QUESTIONS, 1):
        history += [dict(role="assistant", content=answer), user(question)]
        raw = encode(history)
        answer = turn("follow_" + str(i), raw, VALUES[i])
        if i == 1:
            original, first = raw, answer
    turn("changed", changed(original), CHANGED)
    returned = turn("return", original, VALUES[1])
    fresh = turn("recompute", encode(json.loads(original)["messages"], False), VALUES[1])
    group = [rows[i] for i in (1, 5, 6)]
    need(len({r["input_tokens"] for r in group}) == 1, "request_drift")
    report["comparison"] = dict(identical_output=first == returned == fresh,
        same_prompt_length=len({r["prompt_tokens"] for r in group}) == 1,
        same_generated_length=len({r["generated_tokens"] for r in group}) == 1,
        first_source=group[0]["cache_reuse"], return_source=group[1]["cache_reuse"],
        warm_observed=any(r["cached_tokens"] >= TARGET for r in rows[1:4]),
        restore_observed=any(r["cache_reuse"] == "ram" and r["cache_restore_bytes"] > 0 for r in group),
        return_reuse=return_evidence(group[1], TARGET),
        fresh_positions=[r["prefill_tokens"] for r in rows[1:4]])


# Separate opening seals keep the shorter pair from warming the long pair.
PAIR_SEALS = {
    fixture.BOUNDARY_TARGET: (("157264 403612 628148 324701", "752611 742589 169832 293405"),
                              ("858114 524660 497357 127304", "632457 198754 320745 670140")),
    TARGET: (VALUES[:2], ("360759 521794 628571 783924", CHANGED)),
}


def return_evidence(row, target):
    cached = row["cached_tokens"]
    source = row["cache_reuse"]
    return dict(source=source, cached_tokens=cached, fresh_tokens=row["prefill_tokens"],
                depth="full_prefix" if cached >= target else "partial" if cached else "miss",
                ram_restored=source == "ram" and row["cache_restore_bytes"] > 0)


def pair_preflight(parts, report, requested=2048):
    # The adapter repeats this same gate immediately before loading the model.
    args = SimpleNamespace(strict_vram=True, memory_plan=False, ctx_size=CONTEXT,
                           cache_ram_mib=requested, cache_reserve_mib=8192, engine_label=api.config.NATIVE88)
    def record(line):
        data = dict(fields(line))
        if data.get("event") == "memory_preflight":
            report["preflight"] = {k:int(data[k]) for k in (
                "dedicated_free_bytes", "dxgi_local_free_bytes", "gpu_required_bytes",
                "ram_free_bytes", "commit_free_bytes", "host_required_bytes")
                if data.get(k, "").isdigit()}
    try:
        budget67.require67(args, parts, record)
    except ValueError:
        raise Stop("memory_preflight") from None
    report["preflight_selected_mib"] = args.cache_ram_mib
    need(args.cache_ram_mib == requested, "budget_reduced")


def pair_budget(state, requested=2048):
    key = cache73.budget_key82(state)
    need(key is not None and key[:2] == (requested, 8192), "cache_contract")
    need(key[2:] == (requested << 20, requested << 20), "budget_reduced")


def pair_backing(log, report):
    # The pinned Nano layout uses 64 KiB pages. This is the payload pool,
    # distinct from the host admission and the configured cache budget.
    requested = report["requested_mib"]
    marker = "G89 Nano extended checkpoint admission"
    need(sum(marker in s for s in log) == int(requested == 4096), "cache_marker")
    event = one(log, "event=backing_prepared ")
    need(event.get("backing") == "host_pages" and event.get("schema") == "component-cache-v1",
         "cache_backing")
    sizes = {k:int(event[k]) for k in ("committed_bytes", "capacity_bytes", "prepare_ms")
             if re.fullmatch(r"[0-9]{1,20}", event.get(k, ""))}
    report["backing_prepared"] = sizes
    pages = {2048: 28980, 4096: 58018}
    need(sizes.get("committed_bytes") == sizes.get("capacity_bytes") == pages[requested] * 65536,
         "cache_backing")


def exercise_pairs(count, send, report):
    """Two independent A–B–A–B histories per size with uncached controls."""
    for target, seals in PAIR_SEALS.items():
        trial = dict(target=target, calibration={}, returns={})
        report.setdefault("pairs", []).append(trial)

        def ask(step, raw, expected, initial=False):
            name = str(target) + "_" + step
            row, answer = send(name, raw, target=target, initial=initial)
            report["rows"].append(row)
            need(isinstance(answer, str) and answer.isascii() and len(answer) <= 512
                 and answer.split() == expected.split(), "wrong_answer")
            row["correct"] = True
            need(row["count_delta"] == 0, "count")
            if step.startswith("recompute"):
                need(not row["cached_tokens"] and row.get("cache_miss_reason") == "disabled",
                     "unexpected_reuse")
            print(name, row["cache_reuse"], "neu", row["prefill_tokens"], "Cache",
                  row["cached_tokens"], "TTFT ms", round(row["ttft_ms"], 2), flush=True)
            return row, answer

        histories = {}
        for label, (alpha, bravo) in zip("AB", seals):
            def register(rows, tags):
                return payload(rows, tags).replace(VALUES[0].encode(), alpha.encode()).replace(
                    VALUES[1].encode(), bravo.encode())

            raw = fixture.calibrate(count, trial["calibration"].setdefault(label, {}),
                                    payload=register, target=target)
            _, answer = ask("cold_" + label, raw, alpha, initial=True)
            histories[label] = json.loads(raw)["messages"] + [
                dict(role="assistant", content=answer), user(QUESTIONS[0])]
        returned = {label: ask("return_" + label, encode(histories[label]), bravo)
                    for label, (_, bravo) in zip("AB", seals)}
        for label, (_, bravo) in zip("AB", seals):
            row, answer = returned[label]
            cold, control = ask("recompute_" + label, encode(histories[label], False), bravo)
            need(row["prompt_tokens"] == cold["prompt_tokens"], "request_drift")
            evidence = return_evidence(row, target)
            trial["returns"][label] = evidence
            evidence["identical_output"] = answer == control
            need(answer == control and row["generated_tokens"] == cold["generated_tokens"],
                 "output_drift")
            for key in ("ttft_ms", "client_ms"):
                evidence["recompute_minus_return_" + key] = round(cold[key] - row[key], 3)
        trial["both_full_prefix"] = all(r["depth"] == "full_prefix" for r in trial["returns"].values())
        trial["both_ram_restored"] = all(r["ram_restored"] for r in trial["returns"].values())


def fields(line):
    return re.findall(r"(?:^|\s)(\w+)=(\S*)", line)


def one(lines, fragment):
    found = [fields(line) for line in lines if fragment in line]
    need(len(found) == 1 and len(dict(found[0])) == len(found[0]), "event_count")
    return dict(found[0])


def validate(lines, row):
    count = one(lines, "G88 input_tokens=")
    options = one(lines, "G88 event=chat_options ")
    need(options.get("temperature") == "0@request" and options.get("enable_thinking") == "0"
         and options.get("reasoning_budget_tokens") == "0@request", "options")
    row["input_tokens"] = int(count["input_tokens"])
    row["count_delta"] = row["prompt_tokens"] - row["input_tokens"]
    need(0 < row["input_tokens"] <= CONTEXT - fixture.LIMIT and count["context"] == str(CONTEXT)
         and (row["step"] != "cold" or row["count_delta"] == 0), "count")
    end = one([s for s in lines if "event=completed " in s], "path=" + api.CHAT + " ")
    need(all(end.get(k) == v for k, v in dict(method="POST", status="200", outcome="completed",
         finish="stop", cache_schema="component-cache-v1").items()), "completion")
    for k in ("cache", "prompt_tokens", "prefill_tokens", "cached_tokens", "generated_tokens",
              "draft_proposed", "draft_accepted", "draft_rounds", "cache_reuse", "cache_captures",
              "cache_captured_capacity_bytes", "cache_global_ledger_bytes"):
        need(end.get(k) == str(row[k]), "counter_mismatch")
    need(int(end.get("cache_snapshot_bytes", "0")) == row["cache_snapshot_bytes"]
         and "cache_snapshot_ms" in row, "snapshot")
    for k in ("ttft_ms", "cache_restore_ms", "decode_tps", "prefill_tps"):
        need(abs(float(end[k]) - row[k]) <= .05001, "timing_mismatch")
    row.update(duration_ms=float(end["duration_ms"]), count_ms=float(count["count_ms"]))
    need(pairs72.clock_valid(row), "clock")
    obs, first = {}, []
    for line in lines:
        if "event=nano_step87 " in line:
            pairs = fields(line)
            need(profile87.observe(pairs, obs) and not obs.get("invalid"), "step")
            if len(first) < 2:
                v = dict(pairs)
                first.append(dict(source=v["source"], **{k:int(v[k]) for k in
                    ("proposals","accepted","calls","rows","round_us","draft_us","target_us","wait_saved")}))
    total = obs.get("total", {})
    need(total and all(total.get(k) == row["draft_" + name] for k, name in
         (("rounds","rounds"), ("proposals","proposed"), ("accepted","accepted"))), "trace_sum")
    row.update(first_steps=first, trace=total)


def guard(lines):
    baseline = None
    for line in lines:
        need("event=memory_stop" not in line, "memory_stop")
        need(not any(marker in line for marker in ("[ERROR]", "event=load_failed",
             "event=adapter_incomplete", "device_lost", "event=nano_wide result=failed")), "engine")
        if "event=memory" not in line and "event=strict_vram" not in line:
            continue
        v = dict(fields(line))
        if v.get("event") == "strict_vram":
            need(v.get("result") in ("allow", "device"), "strict")
        if v.get("event") in ("memory", "memory_window", "memory_summary"):
            if v.get("phase") == "ready" and baseline is None:
                baseline = int(v["gpu_shared_mib"])
            for k in ("ram_free_mib","commit_free_mib","min_ram_free_mib","min_commit_free_mib"):
                need(k not in v or int(v[k]) >= 8192, "reserve")
            for k in ("gpu_shared_mib", "max_gpu_shared_mib", "peak_since_ready_mib"):
                if k in v:
                    if v[k] == "unknown" and v.get("phase") == "load":
                        continue
                    check_growth = k == "peak_since_ready_mib" or v["event"] != "memory_summary"
                    need(0 <= int(v[k]) < 4096 and (baseline is None or not check_growth or
                         int(v[k])-baseline < 512), "shared")


def run(argv, port, report):
    key, lines, errors = secrets.token_urlsafe(32), [], []

    def pump(pipe):
        size = 0
        try:
            while raw := pipe.readline(65537):
                size += len(raw)
                if len(raw) > 65536 or size > 16*1024*1024:
                    if not errors:
                        errors.append("log_limit")
                    continue
                lines.append(raw.decode("utf-8", "replace").strip())
        except Exception:
            errors.append("reader")

    def checked():
        need(not errors, errors[0] if errors else "reader")
        guard(lines.copy())

    def count(raw, timeout):
        checked()
        return api.request(proc, port, key, body=raw, count_timeout=timeout)["input_tokens"]

    def send(name, raw, *, target=TARGET, initial=None):
        checked()
        start, state = len(lines), {}
        data = api.chat(proc, port, key, state, fixture.STEPS[0], raw)
        api.wait_idle(proc, lines, start)
        checked()
        row, = state["observations"]
        row["step"] = name
        need(not row.get("usage_missing") and not row.get("usage_mismatch")
             and data.get("cache_persist") is False and row["cache_disk_queued_bytes"] == 0, "usage")
        first = name == "cold" if initial is None else initial
        fixture.record_usage(data, int(not first), {"turns":[]}, target=target)
        validate(lines[start:], row)
        return row, reply(data)["content"]

    reader = None
    try:
        with api.child(argv, api.field_env(key), api.ADAPTER, capture=True) as proc:
            reader = threading.Thread(target=pump, args=(proc.stdout,), daemon=True)
            reader.start()
            try:
                deadline = time.monotonic() + 390
                while time.monotonic() < deadline:
                    checked()
                    need(proc.poll() is None, "startup")
                    try:
                        if api.request(proc, port) and any(" phase=ready " in s for s in lines):
                            break
                    except (OSError, http.client.HTTPException):
                        pass
                    time.sleep(.25)
                else:
                    raise Stop("load_timeout")
                log = lines.copy()
                state = api.evaluate(log, context=CONTEXT, live=True, measure=True)
                engine = one(log, "G88 engine=")
                need(engine["engine"] == api.config.NATIVE88 and engine["sha256"] == report["engine"][:16]
                     and state.get("generation") == 88 and state.get("verdict") != "fail"
                     and not set(state["reasons"]) - {"chat","chat_window","idle_window","mtp_execution"}
                     and state.get("loaded_hip_sha256") == report["hip_runtime_sha256"], "startup_evidence")
                report.update(cache_budget82=state["cache_budget82"], capacity_plan=state["capacity_plan"])
                if report.get("kind") == "cache_pair":
                    pair_budget(state, report["requested_mib"])
                    pair_backing(log, report)
                    exercise_pairs(count, send, report)
                else:
                    exercise(count, send, report)
                proc.stdin.write(b"field-stop\n")
                proc.stdin.close()
                need(proc.wait(timeout=20) == 0, "shutdown")
            finally:
                proc.stdin.close()
    finally:
        if reader and reader.ident is not None:
            reader.join(4)
            need(not reader.is_alive(), "drain")
            proc.stdout.close()
    checked()
    one(lines, "G88 event=field_stopped")
    summary = one(lines, "event=memory_summary ")
    report["memory"] = {k:int(summary[k]) for k in ("samples","min_ram_free_mib","min_commit_free_mib",
                         "max_gpu_shared_mib","peak_since_ready_mib","max_gpu_dedicated_mib")}
    need(report["memory"]["samples"] > 0, "memory_samples")


def launch(path, *, pair=False, requested=2048):
    need(requested == 2048 or (pair and requested == 4096), "arguments")
    engine, hip = binding()
    first, profile = api.first_split(path)
    need(profile.name == "gufo-nano", "nano_only")
    parts = api.resolve(str(first), studio=True)
    before = pairs72.model_stat(parts)
    with socket.socket() as sock:
        sock.bind((api.HOST, 0))
        port = sock.getsockname()[1]
    argv = api.command(first, port, context=CONTEXT) + ["--cache-ram-mib",str(requested)]
    report = dict(generation=88, adapter_revision=api.config.ADAPTER_REVISION, kind="continuation",
                  context=CONTEXT, profile=profile.name, draft="mtp", engine=engine, hip_runtime_sha256=hip,
                  model_stat=before, rows=[], verdict="incomplete", approved=False)
    if pair:
        report.update(kind="cache_pair", package_version="G89", pairs=[], requested_mib=requested)
    prefix = "Nano-G89-Cache-" if pair else "Nano-G88-Fortsetzung-"
    if requested == 4096:
        prefix += "Plus-"
    out = api.ADAPTER / (prefix + secrets.token_hex(8) + ".json")
    out.touch(exist_ok=False)
    print("Bericht", out.name, flush=True)
    pairs72.replace_report(out, report)
    try:
        if pair:
            pair_preflight(parts, report, requested)
        run(argv, port, report)
        need(api.resolve(str(first), studio=True) == parts and pairs72.model_stat(parts) == before
             and binding() == (engine, hip), "changed_files")
        if pair:
            short, long = report["pairs"]
            need([short["target"], long["target"]] == list(PAIR_SEALS), "pair_order")
            report["verdict"] = "measured" if long["both_full_prefix"] else "no_pair_reuse_128k"
            print("Beide Präfixe vollständig wiederverwendet (65.528 / 128.000)",
                  short["both_full_prefix"], "/", long["both_full_prefix"])
        else:
            report["verdict"] = "measured" if report["comparison"]["warm_observed"] else "no_deep_reuse"
    except Stop as exc:
        report.update(verdict="failed", reason=str(exc) if re.fullmatch("[a-z_]{1,48}", str(exc)) else "guard")
        raise
    finally:
        pairs72.replace_report(out, report)
    print(report["verdict"], "Keine Hardwarefreigabe.", out.name)
    return 0 if report["verdict"] == "measured" else 2


def main(args):
    if args == ["--check-install"]:
        need(changed(payload([],0)) != payload([],0) and CONTEXT == 131072 and TARGET == 128000, "fixture")
        return 0
    pair = args[:1] in (["--cache-pair"], ["--cache-wide"])
    requested = 4096 if args[:1] == ["--cache-wide"] else 2048
    if pair:
        args = args[1:]
    if not args:
        prompt = (f"Nano-Cachetest mit {requested} MiB und zwölf Anfragen starten?" if pair else
                  "Nano-Langtest mit sieben Anfragen starten?")
        if input(prompt + " [ja/Nein] ").strip().lower() != "ja":
            return 0
        path = api.select_model()
    elif len(args) == 2 and args[0] == "--model":
        path = args[1]
    else:
        raise Stop("arguments")
    return launch(path, pair=pair, requested=requested) if path else 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (Exception, KeyboardInterrupt) as exc:
        print("Fortsetzung abgebrochen.", str(exc) if isinstance(exc, Stop) and
              re.fullmatch("[a-z_]{1,48}", str(exc)) else "Prüfung fehlgeschlagen.")
        sys.exit(1)
