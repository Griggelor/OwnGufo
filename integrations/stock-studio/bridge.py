"""Gufo for stock Studio's local engine directory. One user, one slot."""
from __future__ import annotations

import argparse
import hashlib
import hmac
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import select
import socket
import sys
import threading
import time
from urllib.parse import urlsplit

from gufo_model import command, resolve
from win_guard import child, child_cpu_seconds, device_lines, owns_listener

HOST = "127.0.0.1"
CHAT = "/v1/chat/completions"
COUNT = CHAT + "/input_tokens"
LIMIT = 128 * 1024 * 1024
GETS = {"/props", "/slots", "/v1/slots", "/models", "/v1/models", "/ready"}
POSTS = {CHAT, COUNT, "/apply-template", "/tokenize", "/completion",
         "/v1/completions", "/v1/responses", "/v1/responses/input_tokens"}
HELP = """Gufo Studio adapter G64 for Nano, Flash-Next and Qwen4 GGUF (one GPU and one slot)
-m, --model FILE             first split
-c, --ctx-size N             total context (0 selects 262144)
--port PORT                  Studio loopback port
--host HOST                  127.0.0.1 only
--alias NAME                 local served name
--parallel N                 one session
--api-key-file FILE          Studio bearer key
--mmproj FILE                BF16 vision projector
--mtp-model FILE             Q8_0 MTP head (automatic by default)
--dflash-model FILE          DFlash2 Q4_K_M for supported Qwen profiles
--spec-default               select the native Gufo draft profile
--chat-template-kwargs JSON  Studio thinking defaults for chat
--no-context-shift           preserves context boundaries
--list-devices               query HIP runtime
--direct                     native Gufo control, port 8091 by default
--version                    show adapter version
"""
_revision = Path(__file__).with_name("gufo-revision.txt")
ENGINE = _revision.read_text(encoding="ascii").strip()[:12] if _revision.is_file() else "source"
VERSION = f"version: Gufo Studio G64 / Gufo {ENGINE}, MTP, DFlash2 and vision"


def note(message):
    print("G64 " + message, file=sys.stderr, flush=True)


class Options(argparse.ArgumentParser):
    def error(self, message):
        # Never echo unknown values or authentication material.
        raise ValueError("Invalid launch arguments. Use --help for the supported profile.")


def parse(argv):
    p = Options(add_help=False, allow_abbrev=False)
    p.add_argument("-m", "--model")
    p.add_argument("-c", "--ctx-size", type=int, default=0)
    p.add_argument("--host", default=HOST)
    p.add_argument("--port", type=int)
    p.add_argument("--alias", "-a")
    p.add_argument("--parallel", "-np", type=int, default=1)
    p.add_argument("--api-key-file")
    p.add_argument("--mmproj")
    p.add_argument("--mtp-model")
    p.add_argument("--dflash-model")
    p.add_argument("--direct", action="store_true")
    p.add_argument("--no-context-shift", action="store_true")
    p.add_argument("--no-mmproj-auto", action="store_true")
    p.add_argument("--spec-default", action="store_true")
    p.add_argument("--chat-template-kwargs", type=thinking_defaults)
    p.add_argument("--jinja", action="store_true")
    # These are Studio's automatic llama.cpp scheduling hints. Gufo owns them.
    for flags in (("-ngl", "--gpu-layers", "--n-gpu-layers"), ("--fit", "-fit"),
                  ("-b", "--batch-size"), ("-ub", "--ubatch-size"), ("-t", "--threads"),
                  ("-tb", "--threads-batch"), ("--flash-attn", "-fa"),
                  ("--chat-template-file",), ("--cache-type-k", "-ctk"),
                  ("--cache-type-v", "-ctv")):
        p.add_argument(*flags)
    args, unknown = p.parse_known_args(argv)
    if unknown:
        names = [item.partition("=")[0] for item in unknown]
        flags = sorted({n for n in names if re.fullmatch(r"--?[A-Za-z][A-Za-z0-9_-]{0,59}", n)})
        raise ValueError("Unsupported Studio arguments: " + (", ".join(flags[:8]) or "unexpected value")
                         + ". Check adapter compatibility with --help.")
    if args.host not in (HOST, "localhost") or args.parallel != 1:
        raise ValueError("Use loopback and one parallel slot.")
    if args.no_mmproj_auto and not args.mmproj:
        raise ValueError("This profile needs vision. Enable the projector in Studio.")
    if args.gpu_layers is not None and args.gpu_layers not in ("-1", "all", "auto", "999", "9999"):
        raise ValueError("This profile requires full GPU offload. Use Auto or -1.")
    if args.flash_attn in ("off", "0") or any(x not in (None, "auto", "f16")
                                               for x in (args.cache_type_k, args.cache_type_v)):
        raise ValueError("Reset Flash Attention and KV types to Auto. Gufo selects the kernels and cache.")
    if args.chat_template_file:
        # Studio automatically materializes templates, including repaired defaults.
        if not Path(args.chat_template_file).name.startswith("unsloth_chat_template_"):
            raise ValueError("Custom launch templates are unsupported.")
        note("Studio supplied a template file. Gufo uses its own built-in template exclusively.")
    if args.direct:
        if args.chat_template_kwargs:
            raise ValueError("Direct mode requires thinking settings in the HTTP request.")
        if args.api_key_file:
            raise ValueError("Direct mode has no authentication. Use the Studio engine for bearer checks.")
        if args.port is None:
            args.port = 8091
    if args.port is None or not 1 <= args.port <= 65535:
        raise ValueError("A valid local port is required.")
    args.ctx_size = args.ctx_size or 262144
    if not 1 <= args.ctx_size <= 262144:
        raise ValueError("Select a context up to 262144 positions for this profile.")
    return args


def get_key(args):
    if args.api_key_file:
        key = Path(args.api_key_file).read_text(encoding="utf-8-sig").strip()
    else:
        key = os.environ.get("LLAMA_API_KEY", "").strip()
    if not key or not key.isascii() or not key.isprintable():
        raise ValueError("Studio bearer key missing or invalid. Use the standard authenticated Studio launch.")
    return key


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()


def unique(pairs):
    record = dict(pairs)
    if len(record) != len(pairs):
        raise ValueError("Duplicate JSON member")
    return record


def thinking_defaults(raw):
    values = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(values, dict):
        raise ValueError("Expected thinking options")
    for name, value in values.items():
        if name in ("enable_thinking", "preserve_thinking") and type(value) is bool:
            continue
        if name == "reasoning_effort" and value in ("none", "minimal", "low", "medium", "high", "xhigh", "max"):
            continue
        raise ValueError("Unsupported thinking option")
    return values


def translate(path, raw, defaults=None):
    """Keep arguments, tool names, call ids, reasoning, images and sampling intact."""
    if path not in (CHAT, COUNT, "/apply-template"):
        return raw
    payload = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(payload, dict):
        raise ValueError("Chat body must be an object")
    if "repetition_penalty" in payload:
        value = payload.pop("repetition_penalty")
        if "repeat_penalty" in payload and payload["repeat_penalty"] != value:
            raise ValueError("Conflicting repeat penalty")
        payload["repeat_penalty"] = value
    # Studio requests optional llama.cpp diagnostics that Gufo does not emit.
    for field in ("timings_per_token", "verbose"):
        payload.pop(field, None)
    if payload.get("response_fields") == ["id_slot"]:
        del payload["response_fields"]
    if payload.get("logit_bias") or payload.get("continue_final_message") or payload.get("add_generation_prompt") is False:
        raise ValueError("Gufo cannot honor active token bias or partial assistant continuation")
    kw = payload.get("chat_template_kwargs")
    if defaults:
        if "chat_template_kwargs" in payload and not isinstance(kw, dict):
            raise ValueError("Expected chat_template_kwargs object")
        effective = defaults.copy()
        # A request can switch thinking on or off using any of Gufo's controls.
        # An inherited effort must never override the request's choice.
        controls = {"thinking", "thinking_mode", "reasoning_effort", "enable_thinking"}
        if controls.intersection(payload) or controls.intersection(kw or {}):
            effective.pop("enable_thinking", None)
            effective.pop("reasoning_effort", None)
        effective.update(kw or {})
        if effective:
            kw = payload["chat_template_kwargs"] = effective
    if isinstance(kw, dict) and "tools" in kw:
        # Discovered tool names may be known only to Studio's parser. Never expose
        # more tools to the model than the template actually declares.
        visible = kw.pop("tools")
        available = payload.get("tools")
        if not isinstance(visible, list) or not isinstance(available, list) or any(t not in available for t in visible):
            raise ValueError("Mismatched tool catalogues")
        payload["tools"] = visible
    return encode(payload)


def connect(service, timeout):
    if service.proc.poll() is not None:
        raise OSError("Engine exited")
    conn = http.client.HTTPConnection(HOST, service.inner, timeout=timeout)
    conn.connect()
    if not owns_listener(service.proc, service.inner):
        conn.close()
        raise OSError("Unexpected Gufo listener")
    return conn


def cpu_snapshot(process):
    return time.monotonic(), time.process_time(), child_cpu_seconds(process)


def cpu_report(process, phase, start):
    """Two samples per interval. Process totals include concurrent requests."""
    end = cpu_snapshot(process)
    wall = end[0] - start[0]
    if wall <= 0 or start[2] is None or end[2] is None or end[2] < start[2]:
        return
    adapter = end[1] - start[1]
    engine = end[2] - start[2]
    note(f"event=studio_cpu phase={phase} wall_ms={1000*wall:.1f} "
         f"engine_cpu_ms={1000*engine:.1f} engine_cores={engine/wall:.3f} "
         f"adapter_cpu_ms={1000*adapter:.1f} adapter_cores={adapter/wall:.3f}")


class PreparedPrompts:
    """Pair Studio's two requests without retaining prompt text or guessing a BOS."""
    def __init__(self):
        self.lock = threading.Lock()
        self.pending = {}

    def record(self, prompt, ids):
        if (not isinstance(prompt, str) or not isinstance(ids, list)
                or len(ids) > 1048576 or any(type(t) is not int or not 0 <= t < 2**32 for t in ids)):
            raise ValueError("Invalid native prompt response")
        key = hashlib.sha256(prompt.encode()).digest()
        data = encode({"tokens": ids})
        with self.lock:
            now = time.monotonic()
            self.pending = {k: v for k, v in self.pending.items() if v[0] > now}
            previous = self.pending.pop(key, None)
            if previous is not None and previous[1] != data:
                # The same display text may represent different multimodal inputs.
                data = None
            if len(self.pending) >= 4:
                self.pending.pop(next(iter(self.pending)))
            self.pending[key] = (now + 30, data, len(ids))

    def take(self, body):
        if (not isinstance(body, dict) or set(body) != {"content", "add_special"}
                or body["add_special"] is not True or not isinstance(body["content"], str)):
            return None
        key = hashlib.sha256(body["content"].encode()).digest()
        with self.lock:
            entry = self.pending.get(key)
            if not entry or entry[0] <= time.monotonic() or entry[1] is None:
                return None
            self.pending.pop(key)
        note(f"event=studio_tokenize source=prepared count={entry[2]}")
        return json.loads(entry[1])


def request_json(service, path, body=None, timeout=2, limit=1024 * 1024):
    conn = connect(service, timeout)
    try:
        conn.request("GET" if body is None else "POST", path, body,
                     {"Content-Type": "application/json", "Connection": "close"})
        res = conn.getresponse()
        data = res.read(limit + 1)
        if len(data) > limit:
            raise ValueError("Oversized metadata")
        return res.status, json.loads(data)
    finally:
        conn.close()


def ready(service):
    status, state = request_json(service, "/ready")
    if status != 200 or state.get("status") != "ready":
        return False
    status, models = request_json(service, "/v1/models")
    rows = models.get("data") or []
    return status == 200 and any(
        row.get("id") == service.args.alias and row.get("context_length") == service.args.ctx_size
        and {"text", "image"}.issubset(row.get("architecture", {}).get("input_modalities", []))
        for row in rows
    )


def watch_cancel(sock, upstream, done):
    # Release the generation even while the first SSE event is pending.
    try:
        while not done.is_set():
            if select.select([sock], [], [], 0.15)[0]:
                if not sock.recv(1, socket.MSG_PEEK):
                    upstream.shutdown(socket.SHUT_RDWR)
                    break
                done.wait(0.1)
    except OSError:
        pass


class Handler(BaseHTTPRequestHandler):
    server_version = "GufoStudioG64"
    sys_version = ""
    timeout = 60

    def log_message(self, *_):
        pass

    def reply(self, status, data):
        data = encode(data)
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def fail(self, status, code, message):
        self.reply(status, {"error": {"code": code, "type": "invalid_request_error", "message": message}})

    def handle_one(self):
        self.close_connection = True
        url = urlsplit(self.path)
        path = url.path
        if url.scheme or url.netloc or self.headers.get("Origin") or self.headers.get("Transfer-Encoding"):
            return self.fail(400, "bad_transport", "Use the local Studio server with a fixed request length.")
        service = self.server
        if self.command == "GET" and path == "/health":
            ok = service.live.is_set() and service.proc.poll() is None
            return self.reply(200 if ok else 503, {"status": "ok" if ok else "loading"})
        auth = self.headers.get_all("Authorization", [])
        if len(auth) != 1 or not hmac.compare_digest(auth[0].encode(), b"Bearer " + service.key.encode()):
            return self.fail(401, "unauthorized", "Studio bearer key required")
        if path not in (POSTS if self.command == "POST" else GETS):
            return self.fail(404, "unsupported_route", "This route is unavailable in Gufo.")
        if not service.live.is_set():
            return self.fail(503, "not_ready", "Gufo is loading.")
        payload = None
        if self.command == "POST":
            lengths = self.headers.get_all("Content-Length", [])
            if len(lengths) != 1 or not lengths[0].isdecimal():
                return self.fail(411, "invalid_length", "One content length is required.")
            length = int(lengths[0])
            if not 0 < length <= LIMIT:
                return self.fail(413, "request_size", "Invalid request size")
            raw = self.rfile.read(length)
            if len(raw) != length:
                return
            try:
                payload = translate(path, raw, service.args.chat_template_kwargs)
            except (ValueError, TypeError, RecursionError):
                return self.fail(400, "unsupported_request", "Check duplicate fields, tool catalogues, bias or continuation.")
            if path == "/apply-template" and not url.query:
                status, result = request_json(service, path + "?studio_tokens=1", payload, 180, LIMIT)
                if status == 200:
                    try:
                        service.rendered.record(result["prompt"], result.pop("tokens"))
                    except (ValueError, KeyError, TypeError, AttributeError):
                        return self.fail(502, "invalid_template", "Expected OwnGufo G64 prompt and token IDs")
                return self.reply(status, result)
            if path == "/tokenize" and not url.query:
                try:
                    matched = service.rendered.take(json.loads(payload, object_pairs_hook=unique))
                except (ValueError, TypeError, RecursionError):
                    return self.fail(400, "invalid_request", "Invalid tokenizer arguments")
                if matched is not None:
                    return self.reply(200, matched)
                note("event=studio_tokenize source=native")
            if path == CHAT:
                start = time.monotonic()
                status, result = request_json(service, COUNT, payload, 180)
                if status != 200:
                    return self.reply(status, result)
                count = result.get("input_tokens")
                if type(count) is not int or count < 0:
                    return self.fail(502, "invalid_count", "Missing Gufo token count")
                note(f"input_tokens={count} context={service.args.ctx_size} count_ms={(time.monotonic()-start)*1000:.1f}")
                if count >= service.args.ctx_size:
                    return self.fail(400, "context_length_exceeded",
                                     f"Input has {count} positions, context is {service.args.ctx_size}. No output fits.")
                if select.select([self.connection], [], [], 0)[0] and not self.connection.recv(1, socket.MSG_PEEK):
                    return
        cpu = cpu_snapshot(service.proc) if path == CHAT else None
        conn = connect(service, 1200)
        stop = threading.Event()
        try:
            if self.command == "POST":
                threading.Thread(target=watch_cancel, args=(self.connection, conn.sock, stop), daemon=True).start()
            conn.request(self.command, self.path, payload,
                         {"Content-Type": "application/json", "Connection": "close"})
            res = conn.getresponse()
            self.send_response(res.status)
            for name in ("Content-Type", "X-Request-ID", "Retry-After", "Cache-Control", "Content-Length"):
                if res.getheader(name) is not None:
                    self.send_header(name, res.getheader(name))
            self.send_header("Connection", "close")
            self.started = True
            self.end_headers()
            while chunk := res.read1(65536):
                self.wfile.write(chunk)
        finally:
            stop.set()
            conn.close()
            if cpu:
                cpu_report(service.proc, "chat", cpu)

    def do_GET(self):
        self.started = False
        try:
            self.handle_one()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            return
        except (OSError, http.client.HTTPException, ValueError, AttributeError):
            if not self.started:
                self.fail(502, "backend_error", "Gufo connection failed. Check the engine log.")

    do_POST = do_GET


class StudioServer(ThreadingHTTPServer):
    allow_reuse_address = False
    daemon_threads = True

    def server_bind(self):
        if os.name == "nt":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def handle_error(self, *args):
        note("client disconnected or invalid response")

    def __init__(self, args, key):
        self.args = args
        self.key = key
        self.rendered = PreparedPrompts()
        self.live = threading.Event()
        super().__init__((HOST, args.port), Handler)


def run_studio(args, key, build, env, home):
    with StudioServer(args, key) as server:
        with socket.socket() as reserve:
            reserve.bind((HOST, 0))
            server.inner = reserve.getsockname()[1]
        load_start = (time.monotonic(), time.process_time(), 0.0)
        with child(build(server.inner), env, home) as proc:
            server.proc = proc
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                deadline = time.monotonic() + 360
                while proc.poll() is None:
                    try:
                        if ready(server):
                            cpu_report(proc, "load", load_start)
                            server.live.set()
                            note(f"ready context={args.ctx_size} session=1 vision=on draft={args.draft_mode}")
                            return proc.wait()
                    except (OSError, http.client.HTTPException, ValueError, AttributeError):
                        pass
                    if time.monotonic() > deadline:
                        raise ValueError("Gufo readiness failed. Check model, actual context and projector.")
                    time.sleep(.25)
                return proc.returncode or 1
            finally:
                server.live.clear()
                server.shutdown()


def main(argv, home, direct=False):
    if "--version" in argv:
        print(VERSION)
        return 0
    if "--help" in argv or "-h" in argv:
        print(HELP)
        return 0
    if "--list-devices" in argv:
        print("Available devices:")
        for line in device_lines(home):
            print(line)
        return 0
    args = parse(argv + (["--direct"] if direct else []))
    if not args.model:
        raise ValueError("Select the first supported GGUF split.")
    parts = resolve(args.model, args.mtp_model, args.mmproj, args.dflash_model, studio=not args.direct)
    if parts.projector_replaced:
        note("Studio supplied mmproj-F16.gguf. Using the matching local mmproj-BF16.gguf.")
    note(f"projector={parts.mmproj.name} attention=BF16")
    args.alias = args.alias or parts.profile.name
    args.draft_mode = parts.mode
    exe = home / "gufo.exe"
    if not exe.is_file():
        raise ValueError("Missing packaged gufo.exe")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("LLAMA_", "GUFO_"))}
    def build(port):
        return command(exe, parts, port, args.alias, args.ctx_size)
    if args.spec_default:
        note(f"studio_spec=default draft={parts.mode} (native Gufo profile)")
    if args.chat_template_kwargs:
        note("Studio thinking defaults: " + ", ".join(sorted(args.chat_template_kwargs)))
    note(f"Gufo {ENGINE} profile={parts.profile.name} native scheduler/KV/template, "
         f"draft={parts.mode}, vision=on, context={args.ctx_size}")
    if args.direct:
        note(f"Native local provider http://127.0.0.1:{args.port}/v1 (no authentication)")
        with child(build(args.port), env, home) as proc:
            return proc.wait()
    return run_studio(args, get_key(args), build, env, home)


if __name__ == "__main__":
    try:
        root = Path(__file__).resolve().parent.parent
        sys.exit(main(sys.argv[1:], root / "gufo"))
    except (OSError, ValueError) as error:
        note(str(error))
        sys.exit(2)
    except KeyboardInterrupt:
        sys.exit(130)
