"""Bounded, local Nano checks, via the installed Studio host."""
import argparse
import ctypes as c
import http.client
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import threading
import time

import adapter_config as config
import smoke71
import compare71
from smoke71 import Stop
from field70 import evaluate, CHAT, COUNT
from gufo_model import first_split, resolve
from win_guard import child, owns_listener

ADAPTER = Path(__file__).resolve().parents[1]
HOST = "127.0.0.1"
WORDS = "red blue green yellow orange silver black white purple brown pink gold violet grey cyan indigo"
BODY = json.dumps(dict(model="gufo-nano", stream=False, max_tokens=96, temperature=0, reasoning_budget_tokens=0,
                       messages=[dict(role="user", content="Copy this line exactly, without quotes or commentary:\n"+WORDS)],
                       chat_template_kwargs={"enable_thinking": False})).encode()


def select_model(*, flash=False, check=False):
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
               title="G71 - Nano 95B UD-Q4_K_XL (Teil 1 von 2)",
               filter="Nano 95B\0*Nano*00001-of-00002.gguf\0\0", index=1, flags=0x81808)
    if flash:
        d.title = "G71 - Flash Next Offline-Plan (Teil 1 von 4)"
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


def request(proc, port, key=None, *, body=BODY, cancel=False, count_timeout=None):
    deadline = None
    timeout = 120 if key else 2
    path = CHAT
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
    anchor = next((re.fullmatch(r"G71 event=chat_end unix_ms=([0-9]{1,20})", s)
                   for s in reversed(lines) if s.startswith("G71 event=chat_end ")), None)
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


def chat(proc, port, key, state, step, body):
    started = time.monotonic()
    data = request(proc, port, key, body=body, cancel=step == "cancel")
    row = dict(step=step, client_ms=round(1000 * (time.monotonic() - started), 1))
    # HTTP usage.gufo times are not present in the native completion log.
    # Never retain the server's whole object, IDs, strings or unbounded numbers.
    if data is not None and "usage" in data:
        usage = data["usage"]
        metrics = usage.get("gufo", {})
        for name in ("prefill_ms", "decode_ms", "mean_inter_token_ms", "max_inter_token_ms", "prefill_chunks"):
            value = metrics.get(name)
            if type(value) in (int, float) and 0 <= value <= 1_000_000:
                row[name] = round(value, 3)
        for source, name in ((usage, "cached_tokens"), (metrics, "prefill_tokens")):
            if name in source:
                value = source[name]
                if type(value) is not int or not 0 <= value <= 1_000_000:
                    raise Stop("usage_invalid")
                row[name] = value
        for key_name, name in (("prompt_tokens", "prompt_tokens"), ("completion_tokens", "generated_tokens"),
                               ("draft_tokens", "draft_proposed"), ("draft_tokens_accepted", "draft_accepted")):
            value = usage.get(key_name)
            if type(value) is not int or not 0 <= value <= 1_000_000:
                raise Stop("usage_invalid")
            row[name] = value
    state.setdefault("observations", []).append(row)
    return data


def evidence(lines, state, *, live=False):
    calibration = len(state["comparison"].get("counts", ())) if "comparison" in state else None
    report = evaluate(lines.copy(), context=state.get("requested_context", 8192), live=live,
                      cancel_index=state.get("cancel_index"), calibration=calibration)
    for row, observed in zip(report["requests"], state.get("observations", ())):
        for name, value in observed.items():
            if name in ("prompt_tokens", "generated_tokens", "draft_proposed", "draft_accepted",
                        "cached_tokens", "prefill_tokens"):
                if row.get(name) != value:
                    report["verdict"] = "fail"
                    report["reasons"] = sorted(set(report["reasons"]) | {"usage_mismatch"})
            else:
                row[name] = value
    if report["requests"]:
        # Keep the original short-test metrics stable, never use a later chat.
        row = report["requests"][0]
        for key in ("ttft_ms", "prefill_tps", "decode_tps", "draft_accepted", "acceptance_pct", "prompt_tokens"):
            if key in row:
                report[key] = row[key]
    return report


def check_plus(report, errors, expected):
    if (errors or report["verdict"] != "pass" or report.get("generation") != 71
            or report["chats"] != expected):
        raise Stop("plus_gate")
    # The watcher's reporting threshold is 512 MiB. Treat this much shared
    # growth after readiness as a reason to investigate before more work.
    base = report.get("initial_shared_mib")
    high = max(report["phases"].get(phase, {}).get("max_gpu_shared_mib", 0) for phase in ("chat", "idle"))
    if base is None or high - base >= 512:
        raise Stop("shared_growth")


def wait_idle(proc, lines, start):
    # The HTTP worker, native logger and memory watcher finish independently.
    deadline = time.monotonic() + 6
    while time.monotonic() < deadline and proc.poll() is None:
        batch = lines[start:]
        if (any(line.startswith("G71 event=chat_end ") for line in batch)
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
    idle_period(proc, lines, idle)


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
    if "comparison" in state:
        def count(body, remaining):
            data = request(proc, port, key, body=body, count_timeout=remaining)
            return data.get("input_tokens")

        print("Nano bereit. Kalibriere auf 6001 Positionen ohne Generierung.", flush=True)
        body = compare71.calibrate(count, state["comparison"])
        print("6001 gezaehlt. Pruefe genau eine Antwort.", flush=True)
        compare71.verify(chat(proc, port, key, state, "compare_6001", body))
        state["comparison"]["answer_verified"] = True
    else:
        print("Nano bereit. Pruefe eine Textantwort.", flush=True)
        answer = smoke71.reply(chat(proc, port, key, state, "copy", BODY))["content"]
        if not isinstance(answer, str) or " ".join(answer.split()) != WORDS:
            raise Stop("answer")
    if not ended.wait(5):
        raise Stop("missing_end")
    idle_period(proc, lines, idle)
    if state["plus"]:
        plus_checks(proc, port, key, lines, idle, state, errors)
    proc.stdin.write(b"field-stop\n")
    proc.stdin.close()
    if proc.wait(timeout=10) != 0:
        raise Stop("stop_error")


def run(argv, folder, port, *, idle=65, plus=False, compare=False, context=8192):
    if context != 8192 and (context != 131072 or not compare):
        raise Stop("context")
    state = dict(plus=plus, requested_context=context, temperature=0, reasoning_budget_tokens=0)
    if compare:
        if plus:
            raise Stop("exclusive_mode")
        if argv.count("-c") != 1 or ("-c", str(context)) not in zip(argv, argv[1:]):
            raise Stop("context")
        state["comparison"] = dict(target=compare71.TARGET, fixture=1, max_tokens=compare71.LIMIT)
        argv = [*argv, "--cache-ram-mib", "0"]
    key = secrets.token_urlsafe(32)
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(("GUFO_", "LLAMA_", "OWNGUFO_")) and k.upper() != "GPU_MAX_HW_QUEUES"}
    env.update(LLAMA_API_KEY=key, OWNGUFO_FIELD_TEST="1")
    ended = threading.Event()
    lines, errors = [], set()

    def pump(pipe):
        size = 0
        try:
            with pipe:
                while data := pipe.readline(65537):
                    size += len(data)
                    if len(data) > 65536 or size > 8 << 20 or len(lines) >= 20000:
                        errors.add("log_overflow")
                        continue
                    line = data.decode("utf-8", "replace").strip()
                    lines.append(line)
                    if line.startswith("G71 event=chat_end "):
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
    state.pop("observations", None)
    report.update(state)
    if plus:
        if tuple(state.get("steps", ())) != smoke71.STEPS or not state.get("tool_cleanup"):
            errors.add("plus_incomplete")
        elif report["verdict"] == "pass":
            try:
                check_plus(report, errors, len(smoke71.STEPS))
            except Stop as exc:
                errors.add(str(exc))
    if (report.get("generation") != 71 or report["chats"] != (len(smoke71.STEPS) if plus else 1) or
            lines.count("G71 event=field_stopped") != 1 or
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
    return report


def flash_plan(model):
    # The offline path has no process or hardware dependency.
    from budget67 import offline_fields
    first, profile = first_split(model)
    if profile.name != "gufo-flash-next":
        raise Stop("flash_only")
    parts = resolve(str(first), studio=True)
    data = offline_fields(parts, 131072)
    data.update(profile=profile.name, draft=parts.mode, flash_hold=True, context=131072,
                verdict="offline" if data.get("ngram_encoded_bytes") else "unknown", reasons=[])
    return data


def confirm_long_context():
    print("G71: 131072 Kontextplaetze, weiterhin nur 6001 frische Eingabepositionen.")
    try:
        answer = input("Nano-Plus und Nano-6001 mit G71 auf demselben Geraet bestanden "
                       "und jetzt den groesseren Kontext starten? [ja/Nein] ")
    except EOFError:
        return False
    return answer.strip().casefold() == "ja"


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    arg = parser.add_mutually_exclusive_group()
    arg.add_argument("--model")
    arg.add_argument("--check-install", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--flash-plan", action="store_true")
    mode.add_argument("--plus", action="store_true")
    mode.add_argument("--compare-6001", action="store_true")
    parser.add_argument("--long-context", action="store_true")
    args = parser.parse_args()
    if args.long_context and not args.compare_6001:
        parser.error("--long-context erfordert --compare-6001")
    if args.flash_plan:
        if args.check_install:
            select_model(flash=True, check=True)
            print("Flash dialog OK")
            return 0
        model = args.model or select_model(flash=True)
        if not model:
            return 0
        data = flash_plan(model)
        name = time.strftime("Flash-G71-%Y%m%d-%H%M%S-") + secrets.token_hex(3) + ".json"
        with (ADAPTER / name).open("x", encoding="utf-8") as output:
            json.dump(data, output, indent=2, allow_nan=False)
        print("Nur Offline-Plan. Kein GPU-Start.", data["verdict"], name)
        return 0
    if os.name != "nt" or not (ADAPTER / "llama-server.exe").is_file() or config.identity(config.engine_home(ADAPTER))[0] != config.NATIVE71:
        raise Stop("matching_G71_required")
    if args.check_install:
        select_model(check=True)
        print("G71 install OK")
        return 0
    if args.long_context and not confirm_long_context():
        print("Abgebrochen. Kein Modellstart.")
        return 0
    context = 131072 if args.long_context else 8192
    model = args.model or select_model()
    if not model:
        return 0
    with socket.socket() as sock:
        sock.bind((HOST, 0))
        port = sock.getsockname()[1]
    argv = command(model, port, context=context)
    prefix = "Nano-G71-Plus-" if args.plus else "Nano-G71-"
    if args.compare_6001:
        prefix = "Nano-G71-131k-" if args.long_context else "Nano-G71-6001-"
    name = prefix + time.strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(3) + ".json"
    with (ADAPTER / name).open("x", encoding="utf-8") as output:
        print(f"Starte G71 mit {context} Positionen und MTP. Bitte 65 Sekunden Leerlauf abwarten.", flush=True)
        if args.plus:
            print("Plus nach bestandener Kurzpruefung, danach nochmals 65 Sekunden Leerlauf.", flush=True)
        report = run(argv, ADAPTER, port, plus=args.plus, compare=args.compare_6001, context=context)
        json.dump(report, output, indent=2, allow_nan=False)
    print(report["verdict"].upper(), name, *report.get("preflight", ()), *report["reasons"])
    if "stop_details" in report:
        print("Stopp", report["stop_details"])
    return 0 if report["verdict"] == "pass" else 1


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
