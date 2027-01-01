"""Bounded, local Nano checks, via the installed Studio host."""
import argparse
import ctypes as c
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import sys
import threading
import time

import adapter_config as config
import smoke71
import compare71
import pairs72
import long73
from smoke71 import Stop
from field70 import evaluate, summary86, CHAT, COUNT, CACHE_EVIDENCE, REUSE, MISSES
from gufo_model import first_split, resolve
from win_guard import child, owns_listener

ADAPTER = Path(__file__).resolve().parents[1]
HOST = "127.0.0.1"
WORDS = "red blue green yellow orange silver black white purple brown pink gold violet grey cyan indigo"
BODY = json.dumps(dict(model="gufo-nano", stream=False, max_tokens=96, temperature=0, reasoning_budget_tokens=0,
                       messages=[dict(role="user", content="Copy this line exactly, without quotes or commentary:\n"+WORDS)],
                       chat_template_kwargs={"enable_thinking": False})).encode()


def studio_payload(rows=None, tags=0):
    # Keep the greedy series intact. Exercise the actual Studio sampler and
    # require all 32 fields of a non-contiguous extraction, without a grammar.
    data = json.loads(compare71.payload(compare71.records()[:96] if rows is None else rows, tags))
    del data["reasoning_budget_tokens"]
    data.update(temperature=1, top_k=0, top_p=1, min_p=0.01, presence_penalty=1,
                repeat_penalty=1, frequency_penalty=0, reasoning_effort="high", seed=85,
                max_tokens=2048, chat_template_kwargs={"enable_thinking": True})
    return json.dumps(data).encode()


def studio_answer(data):
    choices = data.get("choices")
    if ("error" in data or not isinstance(choices, list) or len(choices) != 1
            or choices[0].get("finish_reason") != "stop"):
        raise Stop("finish")
    message = choices[0]["message"]
    answer = message.get("content")
    if (message.get("role") != "assistant" or message.get("tool_calls") or message.get("function_call")
            or not isinstance(answer, str) or [line.split() for line in answer.strip().splitlines()] !=
            [row.split()[::-1] for row in compare71.RUSH]):
        raise Stop("answer")


def select_model(*, flash=False, check=False, qwen=False):
    from ctypes import wintypes as w

    class Dialog(c.Structure):
        _fields_ = [
            ("size", w.DWORD), ("owner", w.HWND), ("instance", w.HINSTANCE),
            ("filter", w.LPCWSTR), ("custom", w.LPWSTR), ("max_custom", w.DWORD),
            ("index", w.DWORD), ("file", w.LPWSTR), ("limit", w.DWORD),
            ("filetitle", w.LPWSTR), ("max_title", w.DWORD), ("directory", w.LPCWSTR),
            ("title", w.LPCWSTR), ("flags", w.DWORD), ("offset", w.WORD),
            ("extension", w.WORD), ("default", w.LPCWSTR), ("data", c.c_ssize_t),
            ("hook", c.c_void_p), ("template", w.LPCWSTR), ("reserved", c.c_void_p),
            ("dwReserved", w.DWORD), ("flagsEx", w.DWORD)]
    if c.sizeof(Dialog) != 152:
        raise Stop("dialog_layout")
    api = c.WinDLL("comdlg32")
    api.GetOpenFileNameW.argtypes = [c.POINTER(Dialog)]
    api.GetOpenFileNameW.restype = w.BOOL
    name = c.create_unicode_buffer(32768)
    d = Dialog(size=c.sizeof(Dialog), file=c.cast(name, w.LPWSTR), limit=len(name),
               title="G88 - Nano 95B UD-Q4_K_XL (Teil 1 von 2)",
               filter="Nano 95B\0*Nano*00001-of-00002.gguf\0\0", index=1, flags=0x81808)
    if qwen:
        d.title = "G88 - Qwen4 35B UD-Q4_K_XL oder UD-Q8_K_XL (Teil 1 von 2)"
        d.filter = "Qwen4 Q4 oder Q8\0*Qwen4*UD-Q4_K_XL-00001-of-00002.gguf;*Qwen4*UD-Q8_K_XL-00001-of-00002.gguf\0\0"
    if flash:
        d.title = "G88 - Flash Next Offline-Plan (Teil 1 von 4)"
        d.filter = "Flash Next\0*Flash-Next*00001-of-00004.gguf\0\0"
    if check:
        return
    if api.GetOpenFileNameW(c.byref(d)):
        return name.value
    if api.CommDlgExtendedError():
        raise Stop("dialog_error")
    return None


def command(model, port, *, context=8192):
    if context not in (8192, 131072):
        raise Stop("context")
    first, profile = first_split(model)
    if profile.name != "gufo-nano":
        raise Stop("nano_only")
    parts = resolve(str(first), studio=True)
    if parts.mode != "mtp":
        raise Stop("mtp_required")
    return [ADAPTER / "llama-server.exe", "-m", first, "--port", str(port),
            "-c", str(context), "--parallel", "1", "--strict-vram", "--reasoning", "off"]


def _interrupt(sock):
    # Also bound a trickle of SSE heartbeats, which can defeat a read timeout.
    try:
        sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass


def request(proc, port, key=None, *, body=BODY, cancel=False, count_timeout=None, long_chat=False, responses=False):
    deadline = None
    timeout = (900 if long_chat else 120) if key else 2
    if responses and (not key or cancel or count_timeout is not None or long_chat):
        raise Stop("responses_mode")
    path = "/v1/responses" if responses else CHAT
    if count_timeout is not None:
        if not key or cancel or not 0 < count_timeout <= compare71.SECONDS:
            raise Stop("count_request")
        timeout, path = count_timeout, COUNT
    conn = http.client.HTTPConnection(HOST, port, timeout=timeout)
    try:
        conn.connect()
        if not owns_listener(proc, port):
            raise Stop("listener_owner")
        # Never reconnect implicitly, follow redirects or retry a chat.
        conn.auto_open = False
        if key:
            deadline = threading.Timer(timeout, _interrupt, args=(conn.sock,))
            deadline.daemon = True
            deadline.start()
            conn.request("POST", path, body, {"Content-Type": "application/json",
                                             "Authorization": "Bearer " + key})
        else:
            conn.request("GET", "/health")
        with conn.getresponse() as response:
            if not key and response.status == 503:
                return False
            if response.status != 200:
                if path == COUNT:
                    raise Stop("count_http")
                raise Stop("chat_http" if key else "health_http")
            if cancel:
                # Close the response file too. HTTPConnection has already detached
                # the socket when the adapter announces Connection: close.
                smoke71.first_delta(response)
                return
            raw = response.read(65537)
            if len(raw) > 65536 or (response.length is not None and response.length != 0):
                raise Stop("response_size")
            data = smoke71.decode(raw)
            if not key:
                return data.get("status") == "ok"
            return data
    finally:
        if deadline:
            deadline.cancel()
        conn.close()


def now_ms():
    return time.time_ns() // 1000000


def idle_start(lines):
    # CPython <3.13 on Windows can lag the embedded 3.14 clock by
    # one timer tick. Wait for a measured timestamp, never backdate it.
    anchor = next((re.fullmatch(r"G88 event=chat_end unix_ms=([0-9]{1,20})", s)
                   for s in reversed(lines) if s.startswith("G88 event=chat_end ")), None)
    if anchor:
        for _ in range(10):
            t = now_ms()
            if t >= int(anchor[1]):
                return t
            time.sleep(.01)
    raise Stop("clock_order")


def idle_period(proc, lines, idle):
    lines.append(f"event=field_idle begin=1 unix_ms={idle_start(lines)}")
    print("Antwort korrekt. Messe den Leerlauf.", flush=True)
    try:
        proc.wait(timeout=idle)
    except subprocess.TimeoutExpired:
        pass
    else:
        raise Stop("idle_exit")
    lines.append(f"event=field_idle end=1 unix_ms={now_ms()}")


def breakdown(metrics, row):
    """Only numeric cache costs, scheduler counters and known fixed enums."""
    def count(source, key, target):
        value = source.get(key)
        if type(value) is int and 0 <= value < 2**64:
            row[target] = value
        else:
            row["usage_mismatch"] = True

    for key in ("active_decode_prefill_chunks", "max_prefill_chunk_tokens", "max_prefill_layer_groups",
                "prefill_yield_rounds", "resident_requests_at_admission", "requested_logical_concurrency",
                "client_queue_depth_at_submit", "queue_depth_at_submit", "physical_execution_width"):
        if key in metrics:
            count(metrics, key, {"queue_depth_at_submit":"queue_depth",
                                 "physical_execution_width":"batch_width"}.get(key, key))
    for key in ("queue_ms", "shared_prefix_wait_ms", "cache_disk_enqueue_ms"):
        if key in metrics:
            value = metrics[key]
            if type(value) not in (int, float) or not 0 <= value <= 1_000_000:
                row["usage_mismatch"] = True
            else:
                row[key] = value
    if "cache_miss_reason" in metrics:
        if metrics["cache_miss_reason"] in MISSES:
            row["cache_miss_reason"] = metrics["cache_miss_reason"]
        else:
            row["usage_mismatch"] = True
        count(metrics, "cache_common_prefix_tokens", "common_prefix_tokens")
        count(metrics, "cache_checkpoint_tokens", "nearest_checkpoint_tokens")
    if "component_cache" in metrics:
        component = metrics["component_cache"]
        if (not isinstance(component, dict) or component.get("schema") != "component-cache-v1"
                or component.get("reuse") not in REUSE):
            row["usage_mismatch"] = True
            return
        row["cache_reuse"] = component["reuse"]
        for key in ("captures", "captured_capacity_bytes", "global_ledger_bytes"):
            count(component, key, "cache_" + key)
        for key in ("deepest_live_tokens", "deepest_ram_tokens", "deepest_disk_tokens", "selected_tokens",
                    "prefilled_tokens", "restored_bytes", "remapped_bytes", "borrowed_capacity_bytes",
                    "copied_payload_bytes", "shared_payload_bytes", "global_peak_ram_bytes",
                    "global_ram_bytes", "global_peak_ledger_bytes", "global_peak_persistence_pinned_bytes"):
            if key in component:
                count(component, key, "component_" + key)


def chat(proc, port, key, state, step, body):
    # CPython 3.12 on Windows may read the same coarse monotonic tick
    # before and after the entire loopback exchange. Keep timeouts separate.
    started = time.perf_counter_ns()
    data = request(proc, port, key, body=body, cancel=step == "cancel", long_chat=step in long73.STEPS or step == "studio_long")
    row = dict(step=step, client_ms=round((time.perf_counter_ns() - started)/1_000_000, 3))
    # HTTP usage.gufo times are not present in the native completion log.
    # Never retain the server's whole object, IDs, strings or unbounded numbers.
    if data is not None:
        if (not isinstance(data, dict) or not isinstance(data.get("usage"), dict)
                or not isinstance(data["usage"].get("gufo"), dict)):
            # Keep the native log, idle window and orderly stop available
            # even if a backend omitted the entire HTTP usage channel.
            row["usage_missing"] = True
            state.setdefault("observations", []).append(row)
            return data
        usage = data["usage"]
        metrics = usage["gufo"]
        breakdown(metrics, row)
        for name in ("mean_inter_token_ms", "max_inter_token_ms", "cache_snapshot_ms"):
            value = metrics.get(name)
            if type(value) in (int, float) and 0 <= value <= 1_000_000:
                row[name] = round(value, 3)
        for name in ("prefill_ms", "decode_ms", "ttft_ms", "cache_restore_ms"):
            value = metrics.get(name)
            if type(value) not in (int, float) or not 0 <= value <= 1_000_000:
                raise Stop("usage_timing")
            row[name] = value
        for source, key_name, name in (
                (usage, "prompt_tokens", "prompt_tokens"), (usage, "completion_tokens", "generated_tokens"),
                (usage, "draft_tokens", "draft_proposed"), (usage, "draft_tokens_accepted", "draft_accepted"),
                (usage, "cached_tokens", "cached_tokens"), (metrics, "prefill_tokens", "prefill_tokens"),
                (metrics, "draft_rounds", "draft_rounds"), (metrics, "prefill_chunks", "prefill_chunks")):
            value = source.get(key_name)
            if type(value) is not int or not 0 <= value <= 1_000_000:
                raise Stop("usage_fresh" if name in ("cached_tokens", "prefill_tokens") else "usage_invalid")
            row[name] = value
        # metrics.rs writes both the total and the OpenAI prompt breakdown.
        # Preserve the log and primary counters on disagreement, never the bad value.
        details = usage.get("prompt_tokens_details")
        if (type(usage.get("total_tokens")) is not int
                or usage["total_tokens"] != row["prompt_tokens"] + row["generated_tokens"]
                or not isinstance(details, dict) or type(details.get("cached_tokens")) is not int
                or details["cached_tokens"] != row["cached_tokens"]):
            row["usage_mismatch"] = True
        for name in ("cache_restore_bytes", "cache_snapshot_bytes", "cache_disk_queued_bytes"):
            value = metrics.get(name)
            if type(value) is not int or not 0 <= value < 2**64:
                raise Stop("usage_cache")
            row[name] = value
        hit, disk = metrics.get("cache_hit"), metrics.get("cache_disk_hit")
        if type(hit) is not bool or type(disk) is not bool or (disk and not hit):
            raise Stop("usage_cache")
        row["cache"] = "disk" if disk else "memory" if hit else "miss"
        if not hit and (row["cache_restore_bytes"] or row["cache_restore_ms"]):
            raise Stop("usage_cache")
        if row["prefill_tokens"] and not row["prefill_chunks"]:
            raise Stop("usage_prefill")
        # result.rs logs work/time to one decimal place. Calculate from the
        # unrounded JSON times before rounding diagnostic fields for storage.
        for phase, tokens, rate in (("prefill", "prefill_tokens", "prompt_tokens_per_second"),
                                    ("decode", "generated_tokens", "completion_tokens_per_second")):
            ms = row[phase + "_ms"]
            if 0 < ms < .000001:
                raise Stop("usage_timing")
            expected = row[tokens] * 1000 / ms if ms else 0
            # HTTP emits full precision. Allow floating point operation order
            # (decode divides by seconds), not the separate one-decimal log tolerance.
            value = usage.get(rate)
            if (type(value) not in (int, float) or not 0 <= value <= 1e15
                    or abs(value - expected) > 1e-12 * expected):
                row["usage_mismatch"] = True
            row[phase + "_tps"] = expected
            row[phase + "_ms"] = round(ms, 3)
    state.setdefault("observations", []).append(row)
    return data


def evidence(lines, state, *, live=False):
    if state.get("prefill_cancel"):
        return evaluate(lines.copy(), context=8192, measure=True, cancel_index=0, prefill_cancel=True,
                        calibration=len(state["cancel_calibration"].get("counts", ())))
    calibration = len(state["comparison"].get("counts", ())) if "comparison" in state else None
    if "studio_calibration" in state:
        calibration = len(state["studio_calibration"].get("counts", ()))
    report = evaluate(lines.copy(), context=state.get("requested_context", 8192), live=live,
                      cancel_index=state.get("cancel_index"), calibration=calibration,
                      measure=True, long_test=state.get("long_test"), studio85=bool(state.get("studio_sample")),
                      plain89=state.get("plain89", False))
    reasons = set(report["reasons"])
    observations = state.get("observations", ())
    if len(report["requests"]) != len(observations):
        reasons.add("usage_count")
    for row, observed in zip(report["requests"], observations):
        if observed["step"] == "vision" and row.get("vision_encoded") != 1:
            reasons.add("vision_execution")
        if observed["step"] != "cancel" and any(row.get(k) != observed.get(k) for k in CACHE_EVIDENCE):
            reasons.add("cache_evidence_mismatch")
        for name, value in observed.items():
            if name in CACHE_EVIDENCE:
                continue
            if name in ("usage_missing", "usage_mismatch"):
                reasons.add(name)
            elif name in ("prompt_tokens", "generated_tokens", "draft_proposed", "draft_accepted",
                          "draft_rounds", "cached_tokens", "prefill_tokens", "cache",
                          "cache_snapshot_bytes", "cache_disk_queued_bytes", "queue_depth", "batch_width"):
                if row.get(name) != value:
                    reasons.add("usage_mismatch")
            elif name in ("ttft_ms", "cache_restore_ms", "prefill_tps", "decode_tps", "queue_ms", "shared_prefix_wait_ms"):
                if name not in row or abs(row[name] - value) > .050001:
                    reasons.add("usage_timing_mismatch")
            else:
                row[name] = value
        if (observed["step"] != "cancel" and not observed.get("usage_missing")
                and not pairs72.clock_valid(row)):
            reasons.add("request_clock")
    if reasons != set(report["reasons"]):
        report.update(verdict="fail", reasons=sorted(reasons))
    if report["requests"]:
        # Keep the original short-test metrics stable, never use a later chat.
        row = report["requests"][0]
        for key in ("ttft_ms", "prefill_tps", "decode_tps", "draft_accepted", "acceptance_pct", "prompt_tokens"):
            if key in row:
                report[key] = row[key]
    return report


def check_plus(report, errors, expected):
    if (errors or report["verdict"] != "pass" or report.get("generation") != 88
            or report["chats"] != expected):
        raise Stop("plus_gate")
    check_growth(report)


def check_growth(report):
    if not pairs72.growth_ok(report):
        raise Stop("shared_growth")


def wait_idle(proc, lines, start):
    # The HTTP worker, native logger and memory watcher finish independently.
    deadline = time.monotonic() + 6
    while time.monotonic() < deadline and proc.poll() is None:
        batch = lines[start:]
        if (any(line.startswith("G88 event=chat_end ") for line in batch)
                and any("event=completed " in line and "path="+CHAT+" " in line for line in batch)
                and any("event=memory " in line and " phase=idle " in line for line in batch)):
            return
        time.sleep(.025)
    raise Stop("step_incomplete")


def plus_checks(proc, port, key, lines, idle, state, errors):
    first = evidence(lines, state)
    check_plus(first, errors, 1)
    state["short_idle_ms"] = first["idle_ms"]
    state["short_gate"] = True
    # Keep every watcher record in the final evaluation. Only the controller's
    # two markers move to a separate namespace for the second idle interval.
    for i, line in enumerate(lines.copy()):
        if line.startswith("event=field_idle "):
            lines[i] = line.replace("field_idle", "field_short_idle")
    state["steps"] = ["copy"]

    def send(step, body):
        index = len(state["steps"])
        if step != smoke71.STEPS[index]:
            raise Stop("step_order")
        print("Nano Plus", step, flush=True)
        state["active"] = step
        stage(state, step)
        start = len(lines)
        data = chat(proc, port, key, state, step, body)
        if step == "cancel":
            state["cancel_index"] = index
        wait_idle(proc, lines, start)
        check_plus(evidence(lines, state, live=True), errors, index+1)
        state["steps"].append(step)
        return data

    smoke71.exercise(send, state)
    state.pop("active")
    stage(state, 'plus_idle')
    idle_period(proc, lines, idle)


def stage(state, phase):
    if (journal := state.get("_journal")) is not None:
        journal.stage(phase)


def exercise(proc, port, key, lines, ended, idle, state, errors):
    deadline = time.monotonic() + 390
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise Stop("startup")
        try:
            if request(proc, port):
                break
        except (OSError, http.client.HTTPException):
            pass
        time.sleep(.25)
    else:
        raise Stop("load_timeout")
    def count(body, remaining):
        data = request(proc, port, key, body=body, count_timeout=remaining)
        return data.get("input_tokens")

    if state.get("prefill_cancel"):
        import cancel79
        # Always cross the first 5632-row narrow pass, with output headroom.
        # A wide pass may still finish too soon. Never count that as success.
        stage(state, "cancel_calibration")
        body = compare71.calibrate(count, state["cancel_calibration"])
        stage(state, "prefill_cancel")
        start = len(lines)
        result = cancel79.probe(proc, port, key, lines, body=body)
        state["cancel_test"] = result
        if result["verdict"] != "pass":
            errors.update(result["reasons"])
            raise Stop("prefill_cancel")
        # Never mistake the interrupted first chat's end for the recovery end.
        deadline = time.monotonic() + 6
        while sum(s.startswith("G88 event=chat_end ") for s in lines[start:]) < 2:
            if time.monotonic() >= deadline or proc.poll() is not None:
                raise Stop("recovery_end")
            time.sleep(.025)

    if "long_test" in state:
        def send(step, body):
            if step != long73.STEPS[0]:
                # Only check memory before continuing. Full evidence still
                # needs all three replies, idle measurements and shutdown.
                partial = evaluate(lines.copy(), live=True, context=long73.CONTEXT,
                                   long_test=state["long_test"], measure=True)
                check_growth(partial)
                if partial.get("wide_attempts", {}).get("failed"):
                    raise Stop("wide_allocation")
            print("Nano Lang", step, flush=True)
            start = len(lines)
            data = chat(proc, port, key, state, step, body)
            wait_idle(proc, lines, start)
            return data

        target = long73.BOUNDARY_TARGET if state["long_test"].get("boundary79") else long73.TARGET
        print(f"Nano bereit. Zaehle auf {target} frische Positionen.", flush=True)
        try:
            exercise_long = long73.exercise
            if state["long_test"].get("multimodal"):
                import agent73
                exercise_long = agent73.exercise
            elif state["long_test"].get("switch_test"):
                exercise_long = long73.switch_exercise
            exercise_long(count, send, state["long_test"], lambda phase: stage(state, phase))
        except Stop as exc:
            if str(exc) != "long_reuse":
                raise
            errors.add(str(exc))
    elif "comparison" in state:
        print("Nano bereit. Kalibriere auf 6001 Positionen ohne Generierung.", flush=True)
        stage(state, "calibration")
        body = compare71.calibrate(count, state["comparison"])
        print("6001 gezaehlt. Pruefe genau eine Antwort.", flush=True)
        stage(state, "compare_6001")
        compare71.verify(chat(proc, port, key, state, "compare_6001", body))
        state["comparison"]["answer_verified"] = True
    elif state.get("studio_sample"):
        print("Nano bereit. Pruefe 32 Zahlen mit Studio-Sampling und MTP.", flush=True)
        if "studio_calibration" in state:
            stage(state, "studio_calibration")
            trial = state["studio_calibration"]
            payload = long73.calibrate(count, trial, payload=studio_payload, target=long73.STUDIO_TARGET)
            trial.update(fixture=86, max_tokens=2048)
            state["studio_sample"]["fixture_digest"] = trial["fixture_digest"]
            stage(state, "studio_long")
            studio_answer(chat(proc, port, key, state, "studio_long", payload))
        else:
            stage(state, "studio_sample")
            studio_answer(chat(proc, port, key, state, "studio_sample", studio_payload()))
        state["studio_sample"]["verified_fields"] = 32
    elif not state.get("prefill_cancel"):
        print("Nano bereit. Pruefe eine Textantwort.", flush=True)
        stage(state, "copy")
        answer = smoke71.reply(chat(proc, port, key, state, "copy", BODY))["content"]
        if not isinstance(answer, str) or " ".join(answer.split()) != WORDS:
            raise Stop("answer")
        # Only the public, synthetic copy fixture reaches this point.
        # Compare byte-exact output across HIP runs, including whitespace.
        state["copy_digest"] = hashlib.sha256(answer.encode("utf-8")).hexdigest()
    if not ended.wait(5):
        raise Stop("missing_end")
    stage(state, "idle")
    idle_period(proc, lines, idle)
    if state["plus"]:
        plus_checks(proc, port, key, lines, idle, state, errors)
    stage(state, "shutdown")
    proc.stdin.write(b"field-stop\n")
    proc.stdin.close()
    if proc.wait(timeout=10) != 0:
        raise Stop("stop_error")


def score_image_run(report, observed):
    """Only score the two rates together on the verified cold image request."""
    if report.get("verdict") != "pass" or not report.get("long_test", {}).get("multimodal"):
        return
    if len(observed) != 3 or len(report.get("requests", ())) != 3:
        return
    row, http = report["requests"][0], observed[0]
    if (row.get("vision_encoded") != 1 or row.get("prefill_tokens") != long73.TARGET or
            row.get("cached_tokens") != 0 or row.get("generated_tokens", 0) <= 64 or
            http.get("step") != long73.STEPS[0] or report["long_test"].get("codes_verified") != 32):
        return
    prefill, decode = http["prefill_tps"], http["decode_tps"]
    sources = row.get("draft_sources", {})
    # At equal work, reducing the phase time to rate/target of its current
    # value reaches the target. No overlap assumption, never sum the phases.
    def cuts(pp, tg):
        return dict(prefill=max(0.0, 100 * (1 - prefill / pp)),
                    decode=max(0.0, 100 * (1 - decode / tg)))

    report["cold_image_sample"] = dict(fresh=long73.TARGET, generated=row["generated_tokens"],
        prefill_tps=prefill, decode_tps=decode, ttft_ms=row["ttft_ms"],
        mtp_first_dispatch=row.get("mtp_first_dispatch", []),
        verified_rounds={name: data["rounds"] for name, data in sources.items()},
        required_time_cut_pct={"2500_100": cuts(2500, 100), "3000_130": cuts(3000, 130)},
        at_least_2000_50=prefill >= 2000 and decode >= 50,
        at_least_2000_70=prefill >= 2000 and decode >= 70,
        at_least_2500_100=prefill >= 2500 and decode >= 100,
        at_least_3000_130=prefill >= 3000 and decode >= 130)
    if report.get("generation") in (81, 82, 83, 84, 85, 86, 87, 88) and row.get("finish") != "cancelled":
        import metrics79
        budget = metrics79.time_budget81(row, http, report.get("fast81"))
        if budget is not None:
            report["cold_image_sample"]["time_budget81"] = budget


def field_env(key):
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(("GUFO_", "LLAMA_", "OWNGUFO_")) and k.upper() != "GPU_MAX_HW_QUEUES"}
    env.update(LLAMA_API_KEY=key, OWNGUFO_FIELD_TEST="1")
    return env


def run(argv, folder, port, *, idle=65, plus=False, compare=False, context=8192, journal=None,
        long_test=False, multimodal=False, switch_test=False, prefill_cancel=False, boundary=False, single=False, q8_base=False, host_base=False, studio_sample=False, argmax_original=False, trial87=None, trial88=None):
    import profile87
    import profile88
    if trial88 is not None and (not studio_sample or argmax_original or trial87 is not None
                                or trial88 not in profile88.MODES):
        raise Stop("exclusive_mode")
    if trial87 is not None and (not studio_sample or argmax_original or trial87 not in profile87.MODES):
        raise Stop("exclusive_mode")
    if argmax_original and (not studio_sample or context != 8192):
        raise Stop("exclusive_mode")
    if (single or q8_base or host_base) and (not long_test or boundary or multimodal or switch_test
                                             or sum(map(bool, (single, q8_base, host_base))) > 1):
        raise Stop("exclusive_mode")
    if boundary and (not long_test or switch_test or multimodal):
        raise Stop("exclusive_mode")
    if prefill_cancel and (plus or compare or long_test or context != 8192):
        raise Stop("exclusive_mode")
    if ((multimodal or switch_test) and not long_test) or (multimodal and switch_test):
        raise Stop("exclusive_mode")
    if (long_test and context != long73.CONTEXT) or (context != 8192 and (context != 131072 or not (compare or long_test or studio_sample))):
        raise Stop("context")
    state = dict(_journal=journal, plus=plus, requested_context=context, temperature=0, reasoning_budget_tokens=0)
    if studio_sample:
        if plus or compare or long_test or prefill_cancel:
            raise Stop("exclusive_mode")
        state.pop("reasoning_budget_tokens")
        state["argmax_original"] = argmax_original
        if context == long73.CONTEXT:
            state["studio_calibration"] = {}
            argv = [*argv, "--cache-ram-mib", "0"]
        state.update(temperature=1, studio_sample=dict(seed=85, top_p=1, top_k=0, min_p=.01,
                     presence_penalty=1, reasoning_effort="high", max_tokens=2048,
                     fixture_digest=hashlib.sha256(studio_payload()).hexdigest() if context == 8192 else None))
    if prefill_cancel:
        state.update(prefill_cancel=True, cancel_calibration={})
        argv = [*argv, "--cache-ram-mib", "0"]
    if compare or long_test or prefill_cancel or "studio_calibration" in state:
        if plus or (compare and long_test):
            raise Stop("exclusive_mode")
        if argv.count("-c") != 1 or ("-c", str(context)) not in zip(argv, argv[1:]):
            raise Stop("context")
    if long_test:
        state["long_test"] = dict(multimodal=True) if multimodal else {}
        if boundary:
            state["long_test"]["boundary79"] = True
        if switch_test:
            state["long_test"]["switch_test"] = True
        argv = [*argv, "--cache-ram-mib", "2048"]
    if compare:
        state["comparison"] = dict(target=compare71.TARGET, fixture=1, max_tokens=compare71.LIMIT)
        argv = [*argv, "--cache-ram-mib", "0"]
    key = secrets.token_urlsafe(32)
    env = field_env(key)
    if trial88:
        if trial88 in profile88.PLAIN:
            state["plain89"] = True
        state["trial88"] = trial88
        env["OWNGUFO_TRIAL88"] = trial88
    if trial87:
        state["trial87"] = trial87
        env["OWNGUFO_TRIAL87"] = trial87
    if argmax_original:
        env["OWNGUFO_CONTROL86"] = "original"
    if single:
        env["OWNGUFO_FILTER_CONTROL80"] = "single"
    if host_base:
        env["OWNGUFO_HOST_CONTROL81"] = "original"
    if q8_base:
        env["OWNGUFO_Q8_CONTROL80"] = "original"
    ended = threading.Event()
    lines, errors = [], set()

    def pump(pipe):
        size = 0
        try:
            with pipe:
                while data := pipe.readline(65537):
                    size += len(data)
                    if len(data) > 65536 or size > (32 if trial88 else 8) << 20 or len(lines) >= (65536 if trial88 else 20000):
                        errors.add("log_overflow")
                        continue
                    line = data.decode("utf-8", "replace").strip()
                    lines.append(line)
                    if line.startswith("G88 event=chat_end "):
                        ended.set()
        except OSError:
            errors.add("log_read")

    try:
        with child(argv, env, folder, capture=True) as proc:
            reader = threading.Thread(target=pump, args=(proc.stdout,), daemon=True)
            reader.start()
            try:
                exercise(proc, port, key, lines, ended, idle, state, errors)
            finally:
                proc.stdin.close()
    except KeyboardInterrupt:
        errors.add("cancelled")
    except Stop as exc:
        errors.add(str(exc))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError,
            http.client.HTTPException, subprocess.SubprocessError, RecursionError):
        errors.add("transport_or_process")
    finally:
        if "reader" in locals() and reader.is_alive():
            reader.join(4)
            if reader.is_alive():
                errors.add("log_drain")

    report = evidence(lines, state)
    state.pop("_journal", None)
    observations = state.pop("observations", ())
    report.update(state, adapter_revision=config.ADAPTER_REVISION)
    if plus:
        if tuple(state.get("steps", ())) != smoke71.STEPS or not state.get("tool_cleanup"):
            errors.add("plus_incomplete")
        elif report["verdict"] == "pass":
            try:
                check_plus(report, errors, len(smoke71.STEPS))
            except Stop as exc:
                errors.add(str(exc))
    if report.get("filter80", {}).get("enabled") != int(not single) and report["verdict"] == "pass":
        errors.add("filter80_mode")
    if ("fast81" in report or host_base) and report.get("fast81") != int(not host_base):
        errors.add("host81_mode")
    if (q8_base or "q8_dispatch80" in report) and report.get("q8_dispatch80", {}).get("split") != int(not q8_base):
        errors.add("q8_mode")
    report["package_version"] = "G89"
    partial_gpu = False
    if studio_sample and report["verdict"] == "pass":
        if trial88:
            failures = profile88.check(report, trial88)
            partial_gpu = trial88 == "observe" and profile88.partial_observe(report)
            if not partial_gpu:
                errors.update(failures)
            if not failures or partial_gpu:
                report["timing88"] = profile88.evidence(report)
        if trial87:
            failures = profile87.check(report, trial87)
            errors.update(failures)
            if not failures:
                report["timing87"] = profile87.insights(report["native87"], report["requests"][0])
        if report["native86"].get("launch_top32") != 1:
            errors.add("mtp32_unverified")
        if argmax_original and report["native86"]["total"]["reuse"]:
            errors.add("verify86_control")
        if context == long73.CONTEXT and not pairs72.growth_ok(report):
            errors.add("shared_growth")
    if long_test and report["verdict"] == "pass":
        # A peak after the last reply must still disqualify the measurement,
        # even when there will be no further stage to protect.
        if not pairs72.growth_ok(report):
            errors.add("shared_growth")
        import trials80
        if not trials80.q8_evidence(report, int(not q8_base), cold=False):
            errors.add("q8_dispatch")
    if (report.get("generation") != 88 or report["chats"] != (len(smoke71.STEPS) if plus else len(long73.STEPS) if long_test else 2 if prefill_cancel else 1) or
            lines.count("G88 event=field_stopped") != 1 or
            sum("event=memory_summary " in line for line in lines) != 1):
        errors.add("incomplete_run")
    if errors:
        report.update(verdict="fail", reasons=sorted(errors.union(report["reasons"])))
    for line in lines:
        if "event=memory_preflight " in line:
            for name in ("dedicated_free_bytes", "dxgi_local_free_bytes", "ram_free_bytes",
                         "commit_free_bytes", "gpu_required_bytes", "host_required_bytes", "gpu_est_context_limit"):
                if m := re.search(rf"\b{name}=([0-9]{{1,20}})(?:\s|$)", line):
                    report[name] = int(m[1])
            if m := re.search(r"\breason=([a-z_,]+)(?:\s|$)", line):
                report["preflight"] = [s for s in m[1].split(",") if re.fullmatch(
                    r"(?:dedicated|dxgi_local|ram|commit)_(?:unknown|low)|unknown_plan|within_estimate", s)]
    if long_test:
        import cache73
        analysis = "switch_analysis" if switch_test else "prefix_analysis"
        report[analysis] = cache73.summarize_switch(report) if switch_test else cache73.summarize(report)
        if report[analysis]["status"] == "inconsistent" and report["verdict"] == "pass":
            report.update(verdict="fail", reasons=sorted(set(report["reasons"]) | {"prefix_conflict"}))
        if multimodal:
            score_image_run(report, observations)
    if partial_gpu and report["verdict"] == "pass" and not errors:
        report.update(verdict="partial", reasons=["trial88_gpu_coverage"])
    import metrics79
    report["verification_profile"] = metrics79.summarize(report)
    return report


def flash_plan(model):
    # No HIP enumeration, process creation or GGUF tensor loading.
    from budget67 import _splits, flash_scenarios, offline_fields
    from gufo_model import flash_mtp_option

    def signature(files):
        # Detect a changed component between header reads. Same metadata
        # cannot establish identity or payload integrity.
        return [(st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)
                for st in (f.stat() for f in files)]

    first, profile = first_split(model)
    if profile.name != "gufo-flash-next":
        raise Stop("flash_only")
    parts = resolve(str(first), studio=True)
    files = [*_splits(parts), parts.draft, parts.mmproj]
    before = signature(files)
    data = offline_fields(parts, 131072)
    scenarios = {parts.mode: flash_scenarios(data, parts.mode)}
    companion = "primary"
    if parts.mode == "dflash2":
        try:
            option = flash_mtp_option(parts)
            if option is None:
                companion = "absent"
            else:
                extra = [option.draft]
                stamp = signature(extra)
                if (option.mmproj.resolve() != parts.mmproj.resolve()
                        or option.draft.samefile(parts.draft)):
                    raise ValueError("ambiguous companion")
                other = offline_fields(option, 131072)
                if stamp != signature(extra) or not other.get("inventory_complete"):
                    raise ValueError("incomplete or changed companion")
                scenarios[option.mode] = flash_scenarios(other, option.mode)
                companion = "included"
        except (ValueError, OSError):
            companion = "unverified"
    if signature(files) != before:
        raise Stop("flash_files_changed")
    from memory_watch import pal_override81
    data.update(pal_override81=pal_override81(os.environ), backend_verified=False,
                profile=profile.name, draft=parts.mode, flash_hold=True, context=131072,
                adapter_revision=config.ADAPTER_REVISION, context_scenarios=scenarios,
                optional_mtp=companion, launch_allowed=False,
                verdict="offline" if data.get("ngram_encoded_bytes") else "unknown", reasons=[])
    return data


def confirm_long_run(multimodal=False, switch_test=False):
    if switch_test:
        print("Separater Dialogwechsel A-B-A. Beim Ruecksprung koennen erneut 130000 Positionen anfallen.")
        try:
            return input("Nano-Serie erfolgreich und jetzt den Wechsel testen? [ja/Nein] ").strip().casefold() == "ja"
        except EOFError:
            return False
    if multimodal:
        print("Zusaetzlich ein synthetisches Bild und ein isolierter lokaler Schreibtest mit Ruecklesen.")
    print("G88 mit 130000 frischen Eingabepositionen und zwei Folgefragen. Mehrere Minuten GPU-Last.")
    try:
        answer = input("Nano-Plus, Nano-6001 und Nano-131k mit G88 auf demselben Geraet bestanden "
                       "und jetzt den Langtest starten? [ja/Nein] ")
    except EOFError:
        return False
    return answer.strip().casefold() == "ja"


def confirm_long_context():
    print("G88: 131072 Kontextplaetze, weiterhin nur 6001 frische Eingabepositionen.")
    try:
        answer = input("Nano-Plus und Nano-6001 mit G88 auf demselben Geraet bestanden "
                       "und jetzt den groesseren Kontext starten? [ja/Nein] ")
    except EOFError:
        return False
    return answer.strip().casefold() == "ja"


def confirm_series():
    print("G88 startet nacheinander Plus, 6001, 131k, Lang und Agent mit einem lokalen Nano-Modell.")
    print("Fuenf Modellstarts, insgesamt 6 x 65 s Leerlauf, zweimal 130000 Eingabepositionen, Testbild und isolierter Schreibtest.")
    print("Andere Modelle vorher entladen. Bei Fehlern oder auffaelligem Shared-Anstieg stoppt die Reihe.")
    try:
        return input("Alle fuenf Pruefungen jetzt starten? [ja/Nein] ").strip().casefold() == "ja"
    except EOFError:
        return False


def series(model, digest):
    first, profile = first_split(model)
    if profile.name != "gufo-nano":
        raise Stop("nano_only")
    sequence = dict(id=secrets.token_hex(12), model=pairs72.model_stat(resolve(str(first), studio=True)),
                    generation=88, adapter_revision=config.ADAPTER_REVISION, verdict="incomplete", runs=[])
    path = ADAPTER / (time.strftime("Nano-G88-Serie-%Y%m%d-%H%M%S-") + sequence["id"][:12] + ".json")
    path.touch(exist_ok=False)
    print("Sammelbericht", path.name, flush=True)
    for i, (step, context, plus, compare, long_test, agent) in enumerate((
            ("plus", 8192, True, False, False, False),
            ("6001", 8192, False, True, False, False),
            ("131k", 131072, False, True, False, False),
            ("long", 131072, False, False, True, False),
            ("agent", 131072, False, False, True, True)), 1):
        print(f"Nano Serie {i}/5", flush=True)
        sequence["stage"] = step
        pairs72.replace_report(path, sequence)
        try:
            code = launch(model, digest, context, plus, compare, long_test, agent, sequence=sequence)
        except Stop as exc:
            sequence.update(verdict="fail", reason=str(exc))
            pairs72.replace_report(path, sequence)
            raise
        if code:
            sequence.update(verdict="fail", reason="stage_failed")
            pairs72.replace_report(path, sequence)
            return 1
        if step == "131k":
            # A different valid output length can prevent comparison without
            # invalidating the individual functional tests or the next stage.
            pair = pairs72.current_pair(sequence["runs"][1], sequence["runs"][2], sequence["id"])
            sequence["capacity_pair"] = pair
            print("Kapazitaetsvergleich", pair["status"], pair["boundary"], flush=True)
    sequence.update(verdict="pass", stage="complete")
    pairs72.replace_report(path, sequence)
    print("Serie beendet.", path.name)
    return 0


def filter_trial(model, digest, *, q8=False, host=False):
    if host and q8:
        raise Stop("exclusive_mode")
    import driver79
    import trials80
    first, profile = first_split(model)
    if profile.name != "gufo-nano":
        raise Stop("nano_only")
    sequence = dict(id=secrets.token_hex(12), model=pairs72.model_stat(resolve(str(first), studio=True)),
                    display_driver=driver79.version(), engine=digest, generation=88, order="ABBA",
                    adapter_revision=config.ADAPTER_REVISION,
                    verdict="incomplete", runs=[])
    label = "Host" if host else "Q8" if q8 else "Filter"
    sequence["experiment"] = label
    path = ADAPTER / (time.strftime(f"Nano-G88-{label}-%Y%m%d-%H%M%S-") + sequence["id"][:12] + ".json")
    path.touch(exist_ok=False)
    print(label, "Vergleich", path.name, flush=True)
    for i, mode in enumerate(trials80.ORDER, 1):
        sequence["stage"] = i
        pairs72.replace_report(path, sequence)
        arms = ("gemeinsamer Kernel","spezialisierte Kernel") if q8 else ("einzeln","gebuendelt")
        if host:
            arms = ("bisheriger Hostpfad", "kurze Suche und reduzierte Warteaufrufe")
        print(f"Nano {label} {i}/4", arms[mode], flush=True)
        try:
            if driver79.version() != sequence["display_driver"]:
                raise Stop("driver_changed")
            if launch(model, digest, 131072, False, False, True, False,
                      sequence=sequence, single=not (q8 or host) and not mode, q8_base=q8 and not mode,
                      **({"host_base": not mode} if host else {})):
                raise Stop("stage_failed")
            if driver79.version() != sequence["display_driver"]:
                raise Stop("driver_changed")
            summary = trials80.check(sequence)
        except Stop as exc:
            sequence.update(verdict="fail", reason=str(exc))
            pairs72.replace_report(path, sequence)
            raise
    sequence.update(verdict="pass", stage="complete", summary=summary)
    pairs72.replace_report(path, sequence)
    if host:
        print("Hostvergleich, je zwei Laeufe. Decode-Zeit %+.2f %%." %
              summary["metrics"]["decode_ms"]["fast_change_pct"], path.name)
        return 0
    key = "split_change_pct" if q8 else "grouped_change_pct"
    print(label, "je zwei Laeufe. Prefill-Zeit %+.2f %%." %
          summary["metrics"]["prefill_ms"][key], path.name)
    return 0


def compare_winners86(records, sequence):
    """Two independent paired deltas. Only meaningful with matching observed work."""
    if len(records) != 4:
        raise Stop("verify86_incomplete")
    baseline = None
    ids, order, times = set(), [], []
    previous = -1
    for report, reference in zip(records, (True, False, False, True)):
        check_plus(report, set(), 1)
        row, = report["requests"]
        info = report["run_info"]
        fixture = report["studio_sample"]
        paths = report["native86"]
        counts = paths["total"]
        if (info["id"] in ids or info["series_id"] != sequence["id"] or info["engine"] != sequence["engine"]
                or info["model_stat"] != sequence["model"] or not info["unchanged"]
                or not pairs72.known_scheme(info["scheme"]) or info["scheme"] != info["scheme_end"]
                or not previous <= info["started_ms"] < info["ended_ms"]
                or report["requested_context"] != 8192 or report["adapter_revision"] != "G88"
                or report["argmax_original"] is not reference or not pairs72.clock_valid(row)
                or row["cache"] != "miss" or row["cached_tokens"] or row["prefill_tokens"] != row["prompt_tokens"]
                or fixture["fixture_digest"] != hashlib.sha256(studio_payload()).hexdigest()
                or fixture["verified_fields"] != 32 or paths.get("launch_top32") != 1
                or not counts["listed"] or bool(counts["reuse"]) == reference
                or counts["reuse"] > counts["listed"] or not summary86(paths)):
            raise Stop("verify86_proof")
        previous = info["ended_ms"]
        ids.add(info["id"])
        # Costs include zero-proposal passes. Compare identical shape, source and work.
        work = (fixture, info["scheme"], row["prompt_tokens"], row["generated_tokens"],
                {k:{name:v[name] for name in ("rounds", "accepted", "proposed")}
                 for k,v in row["verify_costs"].items()},
                {k:{name:n for name,n in v.items() if name not in ("reuse", "reused_passes")}
                 for k,v in paths["sources"].items()})
        if baseline is not None and work != baseline:
            raise Stop("verify86_work")
        baseline = work
        verify_us = sum(v["verify_us"] for v in row["verify_costs"].values())
        if not verify_us or not row["decode_ms"]:
            raise Stop("verify86_clock")
        order.append("original" if reference else "reuse")
        times.append(dict(verify_us=verify_us, decode_ms=row["decode_ms"],
                          generated=row["generated_tokens"], avoided_calls=counts["reused_passes"]))
    if times[1]["avoided_calls"] != times[2]["avoided_calls"]:
        raise Stop("verify86_coverage")
    return dict(order=order, samples=times, saved_pct=[
        {key:round(100*(1-times[b][key]/times[a][key]), 3) for key in ("verify_us", "decode_ms")}
        for a,b in ((0,1),(3,2))])


def verify_trial86(model, digest):
    first, profile = first_split(model)
    if profile.name != "gufo-nano":
        raise Stop("nano_only")
    seq = dict(id=secrets.token_hex(12), model=pairs72.model_stat(resolve(str(first), studio=True)),
               engine=digest, generation=88, adapter_revision=config.ADAPTER_REVISION, verdict="incomplete", runs=[])
    path = ADAPTER / (time.strftime("Nano-G88-Verifikation-%Y%m%d-%H%M%S-") + seq["id"][:12] + ".json")
    path.touch(exist_ok=False)
    print("Sammelbericht", path.name, flush=True)
    try:
        for i, original in enumerate((True, False, False, True), 1):
            pairs72.replace_report(path, seq)
            print("Messung", i, "von 4", "Original" if original else "Wiederverwendung", flush=True)
            if launch(first, digest, 8192, False, False, False, False, sequence=seq,
                      studio_sample=True, argmax_original=original):
                raise Stop("verify86_launch")
            row = seq["runs"][-1]
            if bool(row.get("native86", {}).get("total", {}).get("reuse")) == original:
                raise Stop("verify86_no_contrast")
        result = compare_winners86(seq["runs"], seq)
        seq.update(verdict="pass", comparison=result)
        print("Eingesparte Zeit in Prozent je Paar", result["saved_pct"])
        return 0
    except Stop as exc:
        seq.update(verdict="fail", reasons=[str(exc)])
        raise
    finally:
        pairs72.replace_report(path, seq)


def laboratory88(model, digest, context, experiment):
    import driver79
    import series88
    import profile88
    first, profile = first_split(model)
    if profile.name != "gufo-nano":
        raise Stop("nano_only")
    order = profile88.plan(experiment)
    seq = dict(id=secrets.token_hex(12), model=pairs72.model_stat(resolve(str(first), studio=True)),
               engine=digest, generation=88, adapter_revision=config.ADAPTER_REVISION, package_version="G89",
               order=order, experiment=experiment, runs=[], verdict="incomplete",
               display_driver=driver79.version(), requested_context=context)
    if len(order)>1:
        print("Pruefe Gewichte vor der Serie. Alle vier Dateien werden einmal gelesen.", flush=True)
        seq["weights"]=series88.content(resolve(str(first), studio=True))
    tag = "Lang" if context == 131072 else "Kurz"
    path = ADAPTER / (time.strftime(f"Nano-G88-Messung-{tag}-%Y%m%d-%H%M%S-") + seq["id"][:12] + ".json")
    path.touch(exist_ok=False)
    print("Sammelbericht", path.name, flush=True)
    try:
        for i, mode in enumerate(order, 1):
            pairs72.replace_report(path, seq)
            if driver79.version() != seq["display_driver"]:
                raise Stop("driver_changed")
            print("Messung", i, "von", len(order), mode, flush=True)
            status = launch(first, digest, context, False, False, False, False, sequence=seq,
                            studio_sample=True, trial88=mode)
            if driver79.version() != seq["display_driver"]:
                raise Stop("driver_changed")
            if len(seq["runs"]) != i:
                raise Stop("trial88_launch")
            row = seq["runs"][-1]
            if status:
                if (status == 2 and experiment == "observe" and row.get("verdict") == "partial"
                        and profile88.partial_observe(row)):
                    seq.update(verdict="partial", reasons=row["reasons"],
                               comparison=dict(comparable=False, reasons=["diagnostic_only"]))
                    return 2
                raise Stop("trial88_measurement")
            if (row.get("trial88") != mode or profile88.check(row, mode)
                    or row["studio_sample"] != seq["runs"][0]["studio_sample"]):
                raise Stop("trial88_proof")
        seq.update(comparison=profile88.comparison(seq["runs"], experiment), verdict="pass")
        if seq["display_driver"] == "unknown":
            seq["comparison"]["comparable"] = False
            seq["comparison"]["reasons"].append("unknown_driver")
        print("G88 Messung bestanden.", path.name, *seq["comparison"]["reasons"])
        return 0
    except Stop as exc:
        seq.update(verdict="fail", reasons=[str(exc)])
        raise
    except (ValueError, KeyError, TypeError, ArithmeticError, IndexError):
        seq.update(verdict="fail", reasons=["trial88_proof"])
        raise Stop("trial88_proof") from None
    finally:
        pairs72.replace_report(path, seq)


def laboratory87(model, digest, long_context):
    """Characterize activation and correctness. No speed ranking for different work."""
    import profile87
    first, profile = first_split(model)
    if profile.name != "gufo-nano":
        raise Stop("nano_only")
    modes = ("profile", "combined") if long_context else profile87.MODES
    context = long73.CONTEXT if long_context else 8192
    seq = dict(id=secrets.token_hex(12), model=pairs72.model_stat(resolve(str(first), studio=True)),
               engine=digest, generation=88, adapter_revision=config.ADAPTER_REVISION, order=list(modes),
               verdict="incomplete", runs=[], evidence=[])
    path = ADAPTER / (time.strftime("Nano-G88-Labor-%Y%m%d-%H%M%S-") + seq["id"][:12] + ".json")
    path.touch(exist_ok=False)
    print("Sammelbericht", path.name, flush=True)
    try:
        for i, mode in enumerate(modes, 1):
            pairs72.replace_report(path, seq)
            print("Messung", i, "von", len(modes), mode, flush=True)
            if launch(first, digest, context, False, False, False, False, sequence=seq,
                      studio_sample=True, trial87=mode):
                raise Stop("trial87_launch")
            row = seq["runs"][-1]
            if (row.get("trial87") != mode or profile87.check(row, mode) or
                    row["studio_sample"] != seq["runs"][0]["studio_sample"]):
                raise Stop("trial87_proof")
            observed = profile87.insights(row["native87"], row["requests"][0])
            observed.update(mode=mode, same_measured_work=profile87.same_work(seq["runs"][0],row))
            seq["evidence"].append(observed)
            pairs72.replace_report(path, seq)
        seq.update(verdict="pass")
        print("Funktion und Messdaten geprueft. Pfadaktivitaet im Sammelbericht unter evidence.")
        return 0
    except Stop as exc:
        seq.update(verdict="fail", reasons=[str(exc)])
        raise
    finally:
        pairs72.replace_report(path, seq)


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    arg = parser.add_mutually_exclusive_group()
    arg.add_argument("--model")
    arg.add_argument("--check-install", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--flash-plan", action="store_true")
    mode.add_argument("--long-agent", action="store_true")
    mode.add_argument("--switch-test", action="store_true")
    mode.add_argument("--boundary", action="store_true")
    mode.add_argument("--prefill-cancel", action="store_true")
    import profile88
    mode.add_argument("--lab88", choices=("observe", "noise", "overhead", *profile88.TRIALS))
    mode.add_argument("--lab87", action="store_true")
    mode.add_argument("--verify-trial", action="store_true")
    mode.add_argument("--studio-sample", action="store_true")
    mode.add_argument("--qwen-budget", action="store_true")
    mode.add_argument("--filter-trial", action="store_true")
    mode.add_argument("--q8-trial", action="store_true")
    mode.add_argument("--host-trial", action="store_true")
    mode.add_argument("--series", action="store_true")
    mode.add_argument("--long-test", action="store_true")
    mode.add_argument("--plus", action="store_true")
    mode.add_argument("--compare-6001", action="store_true")
    parser.add_argument("--long-context", action="store_true")
    args = parser.parse_args()
    if args.long_context and not (args.compare_6001 or args.studio_sample or args.lab87 or args.lab88):
        parser.error("--long-context erfordert --compare-6001 oder --studio-sample, --lab87 oder --lab88")
    if args.flash_plan:
        if args.check_install:
            select_model(flash=True, check=True)
            print("Flash dialog OK")
            return 0
        model = args.model or select_model(flash=True)
        if not model:
            return 0
        data = flash_plan(model)
        name = time.strftime("Flash-G88-%Y%m%d-%H%M%S-") + secrets.token_hex(3) + ".json"
        with (ADAPTER / name).open("x", encoding="utf-8") as output:
            json.dump(data, output, indent=2, allow_nan=False)
        print("Flash bleibt gesperrt. Offline-Plan ohne GPU-Start.", data["verdict"], name)
        for mode, rows in data["context_scenarios"].items():
            for row in rows:
                value = row.get("device_prefill_vision_subset_bytes")
                amount = "unbekannt" if value is None else f"{value/(1<<30):.2f} GiB"
                excess = row.get("reference_host_promotion_excess_bytes")
                host = "unbekannt" if excess is None else f"{excess/(1<<30):.2f} GiB"
                print(mode, row["context"], "Prefill inkl. Bildwachstum", amount,
                      row.get("phase_status", "unknown"), "Hostueberschreitung bei PLE-Promotion", host)
        print("Referenz 92 GiB GPU und 24 GiB Host nach Reserve. Teilwerte sind keine Startfreigabe.")
        return 0
    if os.name != "nt" or not (ADAPTER / "llama-server.exe").is_file():
        raise Stop("matching_G88_required")
    label, digest = config.identity(config.engine_home(ADAPTER))
    if label != config.NATIVE88:
        raise Stop("matching_G88_required")
    if args.qwen_budget:
        import qwen80
        if args.check_install:
            select_model(qwen=True, check=True)
            print("G88 install OK")
            return 0
        try:
            ok = input("Qwen4 Q4 oder Q8 mit acht kurzen Budgetversuchen und 65 s Leerlauf starten? [ja/Nein] ").strip().casefold() == "ja"
        except EOFError:
            ok = False
        if not ok:
            print("Abgebrochen. Kein Modellstart.")
            return 0
        model = args.model or select_model(qwen=True)
        return qwen80.launch(sys.modules[__name__], model, digest) if model else 0
    if args.check_install:
        select_model(check=True)
        print("G88 install OK")
        return 0
    if args.verify_trial:
        try:
            ok = input("Vier Nano-Studio-Starts im Wechsel mit je 65 s Leerlauf fuer den Argmax-Vergleich? [ja/Nein] ").strip().casefold() == "ja"
        except EOFError:
            ok = False
        if not ok:
            print("Abgebrochen. Kein Modellstart.")
            return 0
        model = args.model or select_model()
        return verify_trial86(model, digest) if model else 0
    if args.lab88:
        n = len(profile88.plan(args.lab88))
        context = 131072 if args.long_context else 8192
        print("G88 Nano", args.lab88, context, "Kontextplaetze,", n, "Starts mit je 65 s Leerlauf.")
        try:
            ok = input("Andere Server beenden. Messung starten? [ja/Nein] ").strip().casefold() == "ja"
        except EOFError:
            ok = False
        if not ok:
            print("Abgebrochen. Kein Modellstart.")
            return 0
        model = args.model or select_model()
        return laboratory88(model, digest, context, args.lab88) if model else 0
    if args.lab87:
        count = "Zwei Starts mit je 128000 frischen Eingabepositionen" if args.long_context else "Sechs kurze Starts"
        try:
            ok = input(f"{count} mit Nano und je 65 s Leerlauf. Labor starten? [ja/Nein] ").strip().casefold() == "ja"
        except EOFError:
            ok = False
        if not ok:
            print("Abgebrochen. Kein Modellstart.")
            return 0
        model = args.model or select_model()
        return laboratory87(model, digest, args.long_context) if model else 0
    if args.studio_sample:
        context = long73.CONTEXT if args.long_context else 8192
        if args.long_context:
            print("128000 frische Eingabepositionen mit aktivem Denken. Mehrere Minuten GPU-Last.")
        try:
            ok = input(f"Nano mit Studio-Sampling, {context} Kontext und 65 s Leerlauf starten? [ja/Nein] ").strip().casefold() == "ja"
        except EOFError:
            ok = False
        if not ok:
            print("Abgebrochen. Kein Modellstart.")
            return 0
        model = args.model or select_model()
        return launch(model, digest, context, False, False, False, False, studio_sample=True, trial87="profile") if model else 0
    if args.filter_trial or args.q8_trial or args.host_trial:
        try:
            ok = input("Nach bestandener Serie 4 x 130000 frische Positionen mit Neustart und je 65 s Leerlauf? [ja/Nein] ").strip().casefold() == "ja"
        except EOFError:
            ok = False
        if not ok:
            print("Abgebrochen. Kein Modellstart.")
            return 0
        model = args.model or select_model()
        return filter_trial(model, digest, q8=args.q8_trial, host=args.host_trial) if model else 0
    if args.boundary:
        try:
            ok = input("65528 frische Positionen und zwei Folgefragen nach erfolgreicher Serie? [ja/Nein] ").strip().casefold() == "ja"
        except EOFError:
            ok = False
        if not ok:
            print("Abgebrochen. Kein Modellstart.")
            return 0
    if args.prefill_cancel:
        try:
            ok = input("Abbruch bei 6001 frischen Positionen nach bestandener Kurzpruefung? [ja/Nein] ").strip().casefold() == "ja"
        except EOFError:
            ok = False
        if not ok:
            print("Abgebrochen. Kein Modellstart.")
            return 0
    if args.series:
        if not confirm_series():
            print("Abgebrochen. Kein Modellstart.")
            return 0
        model = args.model or select_model()
        if not model:
            return 0
        return series(model, digest)
    if args.long_agent or args.switch_test:
        args.long_test = True
    if ((args.long_context and not confirm_long_context()) or
            (args.long_test and not confirm_long_run(args.long_agent, args.switch_test))):
        print("Abgebrochen. Kein Modellstart.")
        return 0
    if args.boundary:
        args.long_test = True
    context = 131072 if args.long_context or args.long_test else 8192
    model = args.model or select_model()
    if not model:
        return 0
    return launch(model, digest, context, args.plus, args.compare_6001, args.long_test, args.long_agent,
                  switch_test=args.switch_test, **({"prefill_cancel": True} if args.prefill_cancel else {"boundary": True} if args.boundary else {}))


def launch(model, digest, context, plus, compare, long_test, multimodal, *, sequence=None, switch_test=False, prefill_cancel=False, boundary=False, single=False, q8_base=False, host_base=False, studio_sample=False, argmax_original=False, trial87=None, trial88=None):
    with socket.socket() as sock:
        sock.bind((HOST, 0))
        port = sock.getsockname()[1]
    argv = command(model, port, context=context)
    prefix = "Nano-G88-Plus-" if plus else "Nano-G88-"
    if studio_sample:
        prefix = "Nano-G88-Studio-Lang-" if context == long73.CONTEXT else "Nano-G88-Studio-"
        if argv[-2:] != ["--reasoning", "off"]:
            raise Stop("reasoning")
        argv[-1] = "on"
    if argmax_original:
        prefix = "Nano-G88-Argmax-"
    if single:
        prefix = "Nano-G88-Einzeln-"
    elif host_base:
        prefix = "Nano-G88-HostBasis-"
    elif q8_base:
        prefix = "Nano-G88-Q8Basis-"
    elif long_test:
        prefix = "Nano-G88-Agent-" if multimodal else "Nano-G88-Lang-"
    if boundary:
        prefix = "Nano-G88-Grenze-"
    if prefill_cancel:
        prefix = "Nano-G88-Abbruch-"
    if switch_test:
        prefix = "Nano-G88-Wechsel-"
    if compare:
        prefix = "Nano-G88-131k-" if context == 131072 else "Nano-G88-6001-"
    if sequence and sequence.get("package_version") == "G89":
        prefix = prefix.replace("G88", "G89")
    name = prefix + time.strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(6) + ".json"
    parts = resolve(str(argv[2]), studio=True)
    if sequence is not None:
        if (pairs72.model_stat(parts) != sequence["model"] or
                config.identity(config.engine_home(ADAPTER)) != (config.NATIVE88, digest)):
            raise Stop("series_changed")
    journal = pairs72.Journal(ADAPTER / name, context, digest, parts)
    if sequence is not None:
        journal.info["series_id"] = sequence["id"]
    print(f"Starte {config.ADAPTER_REVISION} mit {context} Positionen und MTP. Bitte 65 Sekunden Leerlauf abwarten.", flush=True)
    if plus:
        print("Plus nach bestandener Kurzpruefung, danach nochmals 65 Sekunden Leerlauf.", flush=True)
    report = run(argv, ADAPTER, port, plus=plus, compare=compare, context=context, journal=journal,
                 long_test=long_test, multimodal=multimodal, switch_test=switch_test,
                 **({"trial88": trial88} if trial88 else {}),
                 **({"trial87": trial87} if trial87 else {}),
                 **({"studio_sample": True, "argmax_original": argmax_original} if studio_sample else {"prefill_cancel": True} if prefill_cancel else {"boundary": True} if boundary else {"single": True} if single else
                    {"q8_base": True} if q8_base else {"host_base": True} if host_base else {}))
    baseline = sequence["runs"][0]["run_info"]["scheme"] if sequence and sequence["runs"] else None
    journal.finish(report, series_scheme=baseline)
    if sequence is not None:
        sequence["runs"].append(report)
    print(report["verdict"].upper(), name, *report.get("preflight", ()), *report["reasons"])
    if timing := report.get("timing87"):
        print("GPU-Zeitpaare", timing["timed"], "MTP-Aufrufe", timing["mtp_calls"],
              "Schritte mit MTP ohne Vorschlag", timing["paid_zero"])
        print("Einzelziehung kompakt", timing["compact"], "voll", timing["full"],
              "Neue MTP-Vorschlaege", timing["mtp_kept"], "Lernschritte", timing["lookup_trained"])
    if head := summary86(report.get("native86", {})):
        print("Verifikation. Argmax-Aufrufe gespart", head["avoided_argmax_calls"],
              "Zeilen wiederverwendet", head["reused_argmax_rows"],
              "Listenueberlauf", head["overflow_rows"])
        print("Sampling inkl. Bonus. Kompakt", head["compact"], "Voll", head["full"])
    if "stop_details" in report:
        print("Stopp", report["stop_details"])
    if "post_exit_stop" in report:
        print("Messung nach Prozessende", report["post_exit_stop"])
    if trial88 == "observe" and report["verdict"] == "partial":
        import profile88
        if profile88.partial_observe(report):
            print("32 Felder korrekt. GPU-Profil unvollstaendig. Nur Diagnose, kein Leistungsvergleich.")
            return 2
    if report["verdict"] != "pass":
        return 1
    if studio_sample:
        print("32 Felder korrekt. Kompakte Auswahl bestaetigt. Decode", report.get("decode_tps"), "t/s.")
    if "cold_image_sample" in report:
        sample = report["cold_image_sample"]
        print("130000 Positionen inkl. Bild und Werkzeugkatalog. Prefill %.1f t/s, Decode %.1f t/s bei %d Ausgabetokens."
              % (sample["prefill_tps"], sample["decode_tps"], sample["generated"]))
        if budget := sample.get("time_budget81"):
            print("Host-Warteaufrufe eingespart", budget["skipped_syncs"],
                  "Gefuehrte Aufrufe", budget["guided_calls"], "Greedy-Aufrufe", budget["greedy_calls"])
            if budget["greedy_calls"]:
                print("Moegliche Greedy-Uebergaenge (nur beobachtet)", budget["eligible_handoffs"])
            target = budget["targets"]["2500_100"]
            print("Bis 2500/100 einzusparen. Prefill %.2f ms, Decode %.2f ms."
                  % (target["prefill_ms_to_save"], target["decode_ms_to_save"]))
    if sequence is not None:
        # A bare functional PASS is insufficient to step up the load.
        check_plus(report, set(), len(smoke71.STEPS) if plus else 3 if long_test else 1)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Stop as exc:
        print("Abbruch", exc)
    except (ValueError, OSError):
        print("Bitte Paket, Schreibrechte, Modellteile, Drafter und BF16-Projektor pruefen.")
    except KeyboardInterrupt:
        print("Test abgebrochen.")
    raise SystemExit(2)
