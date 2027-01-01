"""Gufo for stock Studio's local engine directory. One user, one slot."""
from __future__ import annotations

from collections import Counter
import hashlib
import hmac
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import os
from pathlib import Path
import re
import select
import socket
import sys
import threading
import time
from time import perf_counter_ns
from urllib.parse import urlsplit

import transport80
from gufo_model import command, resolve
from launch_args import parse_launch
from adapter_config import (EFFORTS, engine_home, identity, memory_options,
                            request_settings, safe_build, queue_policy, verify_version, FIXED_LABEL, EngineMismatch)
from memory_watch import monitor
from policy67 import configure
from adapter_config import ADAPTER_REVISION, PINNED, NATIVES, COUNTED, NATIVE70, NATIVE79, NATIVE80, NATIVE81, NATIVE82, NATIVE83, NATIVE84, NATIVE85, NATIVE86, NATIVE87, NATIVE88, CAPACITY
from budget67 import plan67, require67
from win_guard import child, child_cpu_seconds, device_lines, owns_listener

HOST = "127.0.0.1"
CHAT = "/v1/chat/completions"
COUNT = CHAT + "/input_tokens"
LIMIT = 128 * 1024 * 1024
GETS = {"/props", "/slots", "/v1/slots", "/models", "/v1/models", "/ready"}
POSTS = {CHAT, COUNT, "/apply-template", "/tokenize", "/completion",
         "/v1/completions", "/v1/responses", "/v1/responses/input_tokens"}
HELP = f"""Gufo Studio adapter {ADAPTER_REVISION} for Nano, Flash-Next and Qwen4 GGUF (one GPU and one slot)
-m, --model FILE             first split
-c, --ctx-size N             total context (0 selects 262144)
--port PORT                  Studio loopback port
--host HOST                  127.0.0.1 only
--alias NAME                 local served name
--parallel N                 one session
--api-key-file FILE          Studio bearer key
--mmproj FILE                BF16 vision projector
--no-mmproj-auto             Nano Studio text only unless --mmproj is explicit
--mtp-model FILE             Q8_0 MTP head (automatic by default)
--dflash-model FILE          DFlash2 Q4_K_M for supported Qwen profiles
--spec-default               select the native Gufo draft profile
--chat-template-kwargs JSON  Studio thinking defaults for chat
--reasoning on|off|auto      thinking default, request controls take precedence
--reasoning-effort LEVEL     none, minimal, low, medium, high, xhigh or max
--reasoning-budget N         default thinking token budget, -1 unlimited
--gufo-native-loading        explicitly delegate llama.cpp loading policies to Gufo
--nano-trace                 log Nano draft counters in G88 Studio for offline diagnosis
--nano-trial88 MODE          Nano StrictVRAM MTP only. observe, control, mx, values, scales, single,
                             group, pairs, head, lookup, worth, next1, next2, next3
--nano-trial87 MODE          Nano StrictVRAM MTP only. profile, dense, head, mtp, lookup or combined
                             mtp, lookup and combined can change seeded output
--nano-queues auto|inherit|3  default engine policy, 3 only for stock 0.45 Nano MTP diagnosis
--memory-plan                validate local components and print estimates without starting Gufo
--cache-ram-mib N            checkpoint cap in MiB, 0 disables RAM checkpoints
                             pinned G88 Qwen4 always disables optional checkpoints
--cache-reserve-mib N        host reserve in MiB, pair with explicit cap
--cache-ram N                Studio MiB alias, auto uses profile default, 0 disables checkpoints
--expert-mode MODE           auto, resident or stream for supported Nano engines
--strict-vram                require pinned native allocator, Windows preflight and runtime guard
--memory-check               inspect strict profile capacity without launching Gufo
--no-context-shift           accepted, native Gufo owns context handling
--list-devices               query HIP runtime
--direct                     native Gufo control, port 8091 by default
--version                    show adapter version
"""
VERSION = f"version: Gufo Studio {ADAPTER_REVISION}, package G89, MTP, DFlash2 and vision"


def note(message):
    sys.stderr.write("G88 " + message + "\n")
    sys.stderr.flush()


def parse(argv, *, require_model=False):
    return parse_launch(argv, thinking_defaults=thinking_defaults, host=HOST,
                        note=note, require_model=require_model)


def get_key(args):
    if args.api_key_file:
        try:
            key = Path(args.api_key_file).read_text(encoding="utf-8-sig").strip()
        except (OSError, UnicodeError):
            raise ValueError("Cannot read --api-key-file. Check Studio key file and UTF-8 encoding.") from None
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


THINKING_MODES = {"thinking": True, "on": True, "chat": False, "off": False, "none": False, "auto": None}


def thinking_defaults(raw):
    values = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(values, dict):
        raise ValueError("Expected thinking options")
    if "thinking_mode" in values:
        mode = values.pop("thinking_mode")
        if not isinstance(mode, str) or mode not in THINKING_MODES:
            raise ValueError("Invalid thinking mode")
        enabled = THINKING_MODES[mode]
        if enabled is not None and values.setdefault("enable_thinking", enabled) is not enabled:
            raise ValueError("Conflicting thinking defaults")
    for name, value in values.items():
        if name in ("enable_thinking", "preserve_thinking") and type(value) is bool:
            continue
        if name == "reasoning_effort" and value in EFFORTS:
            continue
        raise ValueError("Unsupported thinking option")
    return values


def reasoning_budget(payload, default):
    # Gufo silently takes the first spelling when both are present.
    values = [payload[key] for key in ("reasoning_budget_tokens", "thinking_budget_tokens")
              if payload.get(key) is not None]
    if any(type(n) is not int or not -1 <= n <= 2147483647 or n != values[0] for n in values):
        raise ValueError("Invalid or conflicting reasoning budget")
    if not values and default is not None:
        payload["reasoning_budget_tokens"] = default


def chat_controls(payload):
    # Gufo's Chat parser reads these only in chat_template_kwargs. Move
    # Studio's top-level controls before applying launch defaults.
    kw = payload.get("chat_template_kwargs", {})
    if not isinstance(kw, dict):
        raise ValueError("Expected chat_template_kwargs object")
    kw = kw.copy()  # Keep the original request intact for byte-preserving forwarding.
    for key in ("enable_thinking", "thinking_mode", "preserve_thinking"):
        value = payload.pop(key, None)
        if value is not None:
            if key in kw and (type(value) is not type(kw[key]) or value != kw[key]):
                raise ValueError("Conflicting thinking settings")
            kw[key] = value
        if key in kw:
            valid = (isinstance(kw[key], str) and kw[key] in THINKING_MODES
                     if key == "thinking_mode" else type(kw[key]) is bool)
            if not valid:
                raise ValueError("Invalid thinking setting")
    if kw:
        payload["chat_template_kwargs"] = kw
    return kw


def finite_number(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("Non-finite JSON number")
    return number


def tool_subset(available, visible):
    # JSON booleans and numbers must stay distinct even inside nested schemas.
    # Compare independently of object key order, consume each declaration once.
    if not isinstance(available, list) or not isinstance(visible, list) or len(visible) > len(available):
        return False

    def signature(tool):
        return json.dumps(tool, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))

    remaining = Counter(map(signature, visible))
    if not remaining:
        return True
    for key in map(signature, available):
        if key in remaining:
            remaining[key] -= 1
            if not remaining[key]:
                del remaining[key]
                if not remaining:
                    return True
    return False


class VisionDisabled(ValueError):
    pass


def has_image(items):
    # Inspect only content parts, never tool schemas, arguments or literal text.
    if not isinstance(items, list):
        return False
    for item in items:
        if not isinstance(item, dict):
            continue
        if item.get("type") in ("image_url", "input_image", "image"):
            return True
        content = item.get("content")
        if isinstance(content, list) and has_image(content):
            return True
    return False


def translate(path, raw, defaults=None, budget=None, report=None, *, _wire=False, vision=True, survey88=False):
    """Keep arguments, tool names, call ids, reasoning, images and sampling intact."""
    responses = path in ("/v1/responses", "/v1/responses/input_tokens")
    if not responses and path not in (CHAT, COUNT, "/apply-template"):
        return raw
    # Avoid serializing a second copy of an unchanged UTF-8 image/history.
    # Keep the previous transcoding and surrogate checks for other encodings
    # and Unicode escapes. Reject non-finite numbers even without re-encoding.
    utf8 = (isinstance(raw, bytes) and raw.startswith((b"{", b" ", b"\t", b"\n", b"\r"))
            and b"\x00" not in raw[:4])
    media = None
    wire = None
    if utf8 and len(raw) >= 1 << 20:
        literals = {}
        wire = transport80.WireInfo() if _wire else None
        media = transport80.read_media(raw, unique, finite_number, literals=literals, wire=wire)
    if media is not None:
        original, images, covered = media
    else:
        original = json.loads(raw.decode("utf-8") if utf8 else raw, object_pairs_hook=unique,
                              parse_float=finite_number, parse_constant=finite_number)
    if not isinstance(original, dict):
        raise ValueError("Request body must be an object")
    if not vision and has_image(original.get("input" if responses else "messages")):
        raise VisionDisabled
    if survey88 and path == CHAT and vision:
        import media88
        if summary := media88.survey(original):
            note(summary)
    payload = original.copy()

    def translated():
        def traced(data, mode):
            if report:
                note(f"event=media_json80 mode={mode} input_bytes={len(raw)} output_bytes={len(data)}")
            return data

        large = utf8 and len(raw) >= 1 << 20
        if report and wire is not None and getattr(wire, "detail85", None):
            note(f"event=media_detail85 reason={wire.detail85}")
        if report and wire is not None and getattr(wire, "skip84", None) and b";base64," in raw:
            note(f"event=media_skip84 reason={wire.skip84}")
        if report and media is not None:
            note(f"event=media_read80 images={images} uri_bytes={covered} input_bytes={len(raw)}")
            if wire is not None:
                scan = "sse2" if wire.simd84 else "python"
                note(f"event=media_scan84 path={scan} images={images} uri_bytes={covered}")
        borrowed = wire is not None and wire.active
        if utf8 and payload == original and (not wire.escaped if borrowed else b"\\u" not in raw):
            if report and large and (borrowed or b";base64," in raw):
                return traced(raw, "unchanged")
            return raw
        if borrowed:
            body = transport80.WireBody(payload, images, covered, history=wire.history86)
            if report and wire.history86:
                writer = "scaffold" if body.scaffold else "structural"
                note(f"event=media_history86 path={writer} images={images} uri_bytes={covered}")
            return traced(body, "segments")
        # A single emoji otherwise widens the entire serialized base64 history
        # to four bytes per character before the final UTF-8 conversion.
        if large and b";base64," in raw:
            return transport80.encode_large(payload, raw, traced if report else None,
                                            literals=literals if media is not None else None)
        return encode(payload)

    if responses:
        reasoning = payload.get("reasoning")
        if reasoning is None:
            reasoning = {}
        if not isinstance(reasoning, dict):
            raise ValueError("Invalid Responses reasoning")
        kw = defaults or {}
        if reasoning.get("effort") is None:
            effort = "none" if kw.get("enable_thinking") is False else kw.get("reasoning_effort")
            if effort is not None:
                payload["reasoning"] = dict(reasoning, effort=effort)
        reasoning_budget(payload, budget)
        return translated()
    # Chat ignores reasoning.effort on older Gufo. Responses uses its own schema.
    nested = payload.get("reasoning")
    if isinstance(nested, dict) and nested.get("effort") is not None:
        effort = nested["effort"]
        if effort not in EFFORTS or payload.get("reasoning_effort") not in (None, effort):
            raise ValueError("Conflicting or unsupported reasoning effort")
        payload["reasoning_effort"] = effort
        nested = nested.copy()
        del nested["effort"]
        if nested:
            payload["reasoning"] = nested
        else:
            del payload["reasoning"]
    reasoning_budget(payload, budget)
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
    kw = chat_controls(payload)
    if defaults:
        effective = defaults.copy()
        # A request can switch thinking on or off using any of Gufo's controls.
        # An inherited effort must never override the request's choice.
        controls = {"thinking", "thinking_mode", "reasoning_effort", "enable_thinking"}
        if any(payload.get(k) is not None for k in controls) or controls.intersection(kw):
            effective.pop("enable_thinking", None)
            effective.pop("reasoning_effort", None)
        effective.update(kw)
        if effective:
            kw = payload["chat_template_kwargs"] = effective
    if "tools" in kw:
        # Discovered tool names may be known only to Studio's parser. Never expose
        # more tools to the model than the template actually declares.
        visible = kw.pop("tools")
        available = payload.get("tools")
        if not tool_subset(available, visible):
            raise ValueError("Mismatched tool catalogues")
        payload["tools"] = visible
    if report:
        report(payload)
    return translated()


class GufoResponse(http.client.HTTPResponse):
    """Require the complete HTTP chunk terminator on the local Gufo link.

    CPython accepts EOF after the zero size, even before its line ending.
    That would let a truncated reply release a buffered terminal SSE event.
    Preserve the standard read/read1 logic and check only chunk boundaries.
    """
    def _line_crlf(self):
        line = self.fp.readline(65537)
        if len(line) > 65536 or not line.endswith(b"\r\n"):
            raise http.client.IncompleteRead(b"")
        return line[:-2]

    def _get_chunk_left(self):
        if self.chunk_left:
            return self.chunk_left
        if self.chunk_left is not None and self._safe_read(2) != b"\r\n":
            raise http.client.IncompleteRead(b"")
        line = self._line_crlf()
        if not re.fullmatch(rb"[0-9a-fA-F]+(?:[ \t]*;[^\r\n]+)?", line):
            raise http.client.IncompleteRead(b"")
        size = int(line.partition(b";")[0], 16)
        if size:
            self.chunk_left = size
            return size
        # A zero-size line must be followed by the empty line closing the
        # optional trailers. Do not retain trailer values in diagnostics.
        for _ in range(101):
            trailer = self._line_crlf()
            if not trailer:
                self._close_conn()
                self.chunk_left = None
                return None
            if b":" not in trailer or b"\r" in trailer:
                break
        raise http.client.IncompleteRead(b"")

def connect(service, timeout):
    if service.proc.poll() is not None:
        raise OSError("Engine exited")
    conn = http.client.HTTPConnection(HOST, service.inner, timeout=timeout)
    conn.response_class = GufoResponse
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


class ClearanceLost(Exception):
    """The monitor withdrew admission while opening the backend connection."""


def check_post(service):
    if not service.watch.admits():
        raise ClearanceLost


def send_native(conn, method, path, body):
    headers = {"Content-Type": "application/json", "Connection": "close"}
    segmented = isinstance(body, transport80.WireBody)
    if segmented:
        # http.client would otherwise chunk an iterable. The native server
        # requires a fixed length for both preflight and generation.
        headers["Content-Length"] = str(len(body))
    conn.request(method, path, body, headers)
    if segmented:
        route = {CHAT: "chat", COUNT: "count", "/apply-template": "template",
                 "/v1/responses": "responses", "/v1/responses/input_tokens": "response_count"}
        label = route.get(path.partition("?")[0], "other")
        note(f"event=media_wire81 route={label} images={body.images} uri_bytes={body.covered} output_bytes={len(body)}")


def request_json(service, path, body=None, timeout=2, limit=1024 * 1024, *, client=None):
    conn = connect(service, timeout)
    watch = CancelWatch()
    res = None
    try:
        if client is not None:
            watch.start(client, conn.sock)
        if body is not None:
            check_post(service)
        send_native(conn, "GET" if body is None else "POST", path, body)
        res = conn.getresponse()
        data = res.read(limit + 1)
        if len(data) > limit:
            raise ValueError("Oversized metadata")
        # A bounded read accepts premature EOF even if the remaining JSON parses.
        if res.length:
            raise http.client.IncompleteRead(b"", res.length)
        return res.status, json.loads(data, object_pairs_hook=unique)
    finally:
        watch.close(conn, res, "metadata")


def template_result(service, payload, defer=None, **connection):
    """G64 returns prepared IDs. Stock Gufo exposes the position count separately."""
    route = "/apply-template" + ("?studio_tokens=1" if service.args.prepared_ids else "")
    status, result = request_json(service, route, payload, 180, LIMIT, **connection)
    if status != 200:
        return status, result
    prompt = result["prompt"]
    if "tokens" in result or service.args.prepared_ids:
        service.rendered.record(prompt, result.pop("tokens"))
    elif not isinstance(prompt, str):
        raise ValueError("Invalid rendered prompt")
    elif defer is not None:
        defer(prompt, payload)
    return 200, result


def ready(service):
    status, state = request_json(service, "/ready")
    if status != 200 or state.get("status") != "ready":
        return False
    pinned71 = getattr(service.args, "engine_label", None) in CAPACITY
    if pinned71 and state.get("model") != service.args.alias:
        raise EngineMismatch("Unexpected model at /ready. Check the engine and --alias.")
    status, models = request_json(service, "/v1/models")
    if status != 200:
        return False
    rows = models.get("data") if isinstance(models, dict) else None

    vision = getattr(service.args, "vision", True)

    def matches(row):
        arch = row.get("architecture") if isinstance(row, dict) else None
        inputs = arch.get("input_modalities") if isinstance(arch, dict) else None
        return (isinstance(inputs, list) and "text" in inputs and ("image" in inputs) == vision
                and row.get("id") == service.args.alias and row.get("context_length") == service.args.ctx_size)

    if not isinstance(rows, list) or not any(map(matches, rows)):
        if pinned71:
            raise EngineMismatch("Unexpected /v1/models. Check alias, context and image support.")
        return False
    status, props = request_json(service, "/props")
    if status != 200:
        return False
    settings = props.get("default_generation_settings") if isinstance(props, dict) else None
    if not (isinstance(settings, dict) and settings.get("n_ctx") == service.args.ctx_size
            and type(props.get("total_slots")) is int and props["total_slots"] == 1
            and props.get("model_alias", None if pinned71 else service.args.alias) == service.args.alias
            and isinstance(props.get("modalities"), dict) and props["modalities"].get("vision") is vision):
        if pinned71:
            raise EngineMismatch("Unexpected /props. Check alias, context, single session and projector.")
        return False
    if pinned71:
        status, slots = request_json(service, "/slots")
        if status != 200:
            return False
        slot = slots[0] if isinstance(slots, list) and len(slots) == 1 else None
        if not (isinstance(slot, dict) and type(slot.get("id")) is int and slot["id"] == 0
                and slot.get("model") == service.args.alias
                and slot.get("n_ctx") == service.args.ctx_size and slot.get("speculative") is True):
            raise EngineMismatch("Unexpected /slots. Check alias, context, single session and draft model.")
        # Scheduler capability only. Actual work still needs per-request draft counters.
        note("event=slot_contract speculative=1")
    sampling = settings.get("params")
    service.sampling = sampling if isinstance(sampling, dict) else {}
    version = safe_build(props)
    match = verify_version(getattr(service.args, "engine_label", "external"), version)
    note(f"event=engine_contract version={version} slots=1 context={service.args.ctx_size} vision={int(vision)} release_match={match}")
    return True


class ClientDisconnected(Exception):
    """The client has already gone away. Do not send a second response."""


class CancelWatch:
    def __init__(self):
        self.done = threading.Event()
        self.worker = None
        self.phase = "sending"
        self.cancelled = None
        self.shutdown = False

    def start(self, client, upstream):
        worker = threading.Thread(target=watch_cancel, args=(client, upstream, self.done, self), daemon=True)
        worker.start()
        self.worker = worker

    def close(self, conn, response, phase=None):
        self.done.set()
        if self.worker is not None:
            self.worker.join()
        # With Connection: close the response owns the socket after getresponse().
        try:
            if response is not None:
                response.close()
        finally:
            conn.close()
        if self.cancelled is not None:
            note(f"event=adapter_cancel phase={phase or self.cancelled} shutdown={int(self.shutdown)}")
            raise ClientDisconnected from None


def watch_cancel(sock, upstream, done, watch=None):
    # No other reader until this watcher has joined. Wait on the stop event,
    # not in select, so a normal response incurs no polling interval on teardown.
    try:
        while not done.is_set():
            if select.select([sock], [], [], 0)[0] and not sock.recv(1, socket.MSG_PEEK):
                break
            done.wait(0.05)
    except (OSError, ValueError):
        pass  # A reset can raise instead of returning EOF, including during prefill.
    if not done.is_set():
        if watch is not None:
            watch.cancelled = watch.phase
        try:
            upstream.shutdown(socket.SHUT_RDWR)
            if watch is not None:
                watch.shutdown = True
        except OSError:
            pass


CHAT_ENDINGS = tuple(b"data:" + space + b"[DONE]" + first + second
                     for space in (b" ", b"")
                     for first in (b"\n", b"\r\n") for second in (b"\n", b"\r\n"))


# Only match.end() matters. Start on LF so the regex can skip directly
# to newlines, including the first LF of CRLF-separated events.
SSE_BOUNDARY = re.compile(rb"\n\r?\n")
RESPONSE_END = re.compile(rb"event: (response\.(?:completed|incomplete|failed))\r?\n")


def response_end(event):
    match = RESPONSE_END.match(event)
    if not match:
        return False
    # Gufo emits one compact JSON data line. Never expose a malformed or
    # contradictory terminal before the client can see the transport error.
    try:
        if not event.startswith(b"data: ", match.end()):
            raise ValueError
        line = event[match.end() + 6:].rstrip(b"\r\n")
        if b"\n" in line or b"\r" in line:
            raise ValueError
        data = json.loads(line.decode("utf-8"), object_pairs_hook=unique,
                          parse_constant=finite_number, parse_float=finite_number)
        if not isinstance(data, dict) or data.get("type") != match[1].decode("ascii"):
            raise ValueError
        if "response" in data:
            response = data["response"]
            if not isinstance(response, dict) or ("status" in response and
                    response["status"] != data["type"].split(".", 1)[1]):
                raise ValueError
    except (ValueError, RecursionError):
        raise http.client.IncompleteRead(b"") from None
    return True


def _event_bytes(data, start, end):
    # A full bytes slice reuses the read buffer. Copy fragmented events
    # directly from the mutable buffer without an intermediate bytearray.
    if isinstance(data, bytes):
        return data[start:end]
    return bytes(memoryview(data)[start:end])


def relay_chunks(res, chat_stream, responses=False, *, batch=False):
    # The HTTP writer can send a whole validated prefix from one read1.
    # Other callers still get individual events. Never read ahead to batch.
    pending = bytearray()
    terminal = None
    while chunk := res.read1(65536):
        if not (chat_stream or responses):
            yield chunk
            continue
        if pending:
            scan = max(0, len(pending) - 3)
            pending.extend(chunk)
            data = pending
        else:
            scan = 0
            data = chunk
        start = sent = 0
        for match in SSE_BOUNDARY.finditer(data, scan):
            end = match.end()
            if end - start > LIMIT:
                if sent < start:
                    yield _event_bytes(data, 0, start)
                raise http.client.IncompleteRead(b"")
            if terminal is not None:
                # The HTTP writer can still queue a heartbeat after [DONE].
                if data[start:end].rstrip(b"\r\n") != b": ping":
                    raise http.client.IncompleteRead(b"")
                sent = end
            elif ((chat_stream and data.startswith(CHAT_ENDINGS, start, end))
                  or (responses and RESPONSE_END.match(data, start, end))):
                # Forward preceding valid events even if terminal validation fails.
                if sent < start:
                    yield _event_bytes(data, 0, start)
                terminal = _event_bytes(data, start, end)
                if responses:
                    response_end(terminal)
                sent = end
            elif not batch:
                yield _event_bytes(data, start, end)
                sent = end
            start = end
        if sent < start:
            yield _event_bytes(data, 0, start)
        if data is pending:
            if start:
                del pending[:start]
        elif start < len(data):
            pending.extend(data[start:])
        if len(pending) > LIMIT:
            raise http.client.IncompleteRead(b"")
    if res.length or pending or ((chat_stream or responses) and terminal is None):
        raise http.client.IncompleteRead(b"", res.length)
    if terminal is not None:
        yield terminal


class StudioCount:
    """Only for the private paired length request. Never stand in for native token IDs."""
    block = b"null," * 12288  # 60 KiB, immutable and shared across connections
    head = b'{"tokens":['

    def __init__(self, count):
        if type(count) is not int or not 1 <= count <= 1048576:
            raise ValueError("Invalid prepared count")
        self.tail = b'null],"input_tokens":' + str(count).encode("ascii") + b',"studio_count_only":true}'
        self.blocks, self.rest = divmod(5 * (count - 1), len(self.block))

    def __len__(self):
        return len(self.head) + self.blocks * len(self.block) + self.rest + len(self.tail)

    def send(self, write):
        # Keep small replies a single write. Large ones reuse the same block,
        # without an O(context) Python list, JSON string or encoded copy.
        if self.blocks == 0:
            write(b"".join((self.head, memoryview(self.block)[:self.rest], self.tail)))
            return
        write(self.head)
        for _ in range(self.blocks):
            write(self.block)
        if self.rest:
            write(memoryview(self.block)[:self.rest])
        write(self.tail)


# Unsloth 2a8a0417 probes delimited control tokens before its full
# length request. Accept exactly the shape from _control_tokens.
_CONTROL85 = re.compile(r"(?:a \n(?:<[^\s<>]{1,60}>|\[[^\s\[\]]{1,40}\]))+")


def control_probe85(body):
    return (isinstance(body, dict)
            and set(body) == {"content", "add_special", "parse_special", "with_pieces"}
            and body["add_special"] is False and body["parse_special"] is False
            and body["with_pieces"] is True and isinstance(body["content"], str)
            and len(body["content"]) <= 65536
            and _CONTROL85.fullmatch(body["content"]) is not None)


def static_probe84(result):
    # Only the two exact, content-independent backend error envelopes qualify.
    error = dict(code="invalid_request", type="invalid_request_error",
                 message="'parse_special' is supported only as true")
    return result == {"error": error} or result == {"error": dict(error, param=None)}


def bind85(pair, response):
    # The caller encoded a dict with a single string field. Hash the entire
    # expected HTTPX request, including both quotes, without copying the JSON.
    head, tail = b'{"content":', b',"add_special":true}'
    prefix = b'{"prompt":'
    if not response.startswith(prefix + b'"') or not response.endswith(b'"}'):
        return pair
    value = memoryview(response)[len(prefix):-1]
    expected = hashlib.sha256(head)
    expected.update(value)
    expected.update(tail)
    return (*pair, len(head) + len(value) + len(tail), expected.digest())


def exact85(pair, payload):
    return (pair is not None and len(pair) == 5 and len(payload) == pair[3]
            and hmac.compare_digest(hashlib.sha256(payload).digest(), pair[4])
            and time.monotonic() < pair[2])


def native_count85(server, original, client):
    status, counted = request_json(server, COUNT, original, 180, client=client)
    if status != 200:
        return status, counted
    count = counted.get("input_tokens") if isinstance(counted, dict) else None
    if type(count) is not int or not 0 < count <= 1048576:
        raise ValueError("Invalid prepared count")
    # This private Studio call reads only len(tokens). Nulls explicitly carry
    # no token identity. Ordinary /tokenize requests go to Gufo unchanged.
    note(f"event=studio_tokenize source=studio_count_only count={count}")
    return 200, StudioCount(count)


class Handler(BaseHTTPRequestHandler):
    server_version = "GufoStudioG88"
    protocol_version = "HTTP/1.1"
    pair = None
    probed = False

    def finish(self):
        try:
            self.release_pair()
        finally:
            super().finish()

    def release_pair(self):
        if self.pair is not None:
            self.pair = None
            self.server.pair_gate.release()

    def can_pair(self):
        return self.request_version == "HTTP/1.1" and not any(
            flag.strip().lower() == "close" for field in self.headers.get_all("Connection", [])
            for flag in field.split(","))

    def control_probe(self, body, payload):
        pair = self.previous
        if (pair is None or self.probed or not self.can_pair() or
                time.monotonic() >= pair[2] or not control_probe85(body)):
            return None
        self.probed = True
        # Only the holder of pair_gate can reach this point. Cache one
        # digest and one fixed backend error for this server lifetime.
        digest = hashlib.sha256(payload).digest()
        cached = self.server.probe84
        hit = cached is not None and hmac.compare_digest(cached[0], digest)
        if hit:
            check_post(self.server)
            status, result = 400, cached[1]
            note("event=studio_probe84 source=cached")
        else:
            status, result = request_json(self.server, "/tokenize", payload, 180, client=self.connection)
            note("event=studio_probe84 source=native")
        error = result.get("error") if isinstance(result, dict) else None
        left = pair[2] - time.monotonic()
        if (status == 400 and isinstance(error, dict) and error.get("code") == "invalid_request"
                and error.get("type") == "invalid_request_error"
                and error.get("message") == "'parse_special' is supported only as true" and left > 0):
            if not hit and static_probe84(result):
                self.server.probe84 = digest, result
            # Keep the SAME gate, socket, payload, prompt digest and deadline.
            self.close_connection = False
            self.connection.settimeout(left)
            note("event=studio_control85 status=400 paired=1")
        return status, result

    def defer(self, prompt, payload):
        # Studio may insert one control-token probe between the two calls.
        # Keep at most one original body, only for this authenticated connection.
        if not self.can_pair():
            return
        digest = hashlib.sha256(prompt.encode()).digest()
        if self.server.pair_gate.acquire(blocking=False):
            self.probed = False
            self.pair = (digest, payload, time.monotonic() + 5)
            self.close_connection = False
            self.connection.settimeout(5)

    def paired_count(self, pair, body, *, client=None):
        if (pair is None or time.monotonic() >= pair[2] or not isinstance(body, dict)
                or set(body) != {"content", "add_special"} or body["add_special"] is not True
                or not isinstance(body["content"], str)
                or hashlib.sha256(body["content"].encode()).digest() != pair[0]):
            return None
        return native_count85(self.server, pair[1], client)

    sys_version = ""
    timeout = 60

    def log_message(self, *_):
        pass

    def reply(self, status, data):
        if not isinstance(data, StudioCount):
            bind = (status == 200 and self.pair is not None and len(self.pair) == 3
                    and type(data) is dict and set(data) == {"prompt"} and type(data["prompt"]) is str)
            data = encode(data)
            if bind:
                self.pair = bind85(self.pair, data)
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Connection", "close" if self.close_connection else "keep-alive")
        self.started = True
        self.end_headers()
        if isinstance(data, StudioCount):
            data.send(self.wfile.write)
        else:
            self.wfile.write(data)

    def fail(self, status, code, message):
        self.reply(status, {"error": {"code": code, "type": "invalid_request_error", "message": message}})

    def handle_one(self):
        self.close_connection = True
        self.connection.settimeout(self.timeout)
        self.previous = self.pair
        url = urlsplit(self.path)
        path = url.path
        if url.scheme or url.netloc or self.headers.get("Origin") or self.headers.get("Transfer-Encoding"):
            return self.fail(400, "bad_transport", "Use the local Studio server with a fixed request length.")
        service = self.server
        if self.command == "GET" and path == "/health":
            ok = service.live.is_set() and service.proc.poll() is None and service.watch.admits()
            return self.reply(200 if ok else 503, {"status": "ok" if ok else "loading"})
        auth = self.headers.get_all("Authorization", [])
        if len(auth) != 1 or not hmac.compare_digest(auth[0].encode(), b"Bearer " + service.key.encode()):
            return self.fail(401, "unauthorized", "Studio bearer key required")
        if path not in (POSTS if self.command == "POST" else GETS):
            return self.fail(404, "unsupported_route", "This route is unavailable in Gufo.")
        if not service.live.is_set():
            return self.fail(503, "not_ready", "Gufo is loading.")
        if self.command == "POST":
            if not service.watch.admits():
                return self.fail(503, "memory_guard", "No current memory clearance.")
            if not service.busy.acquire(timeout=0.25):
                return self.fail(503, "busy", "One Studio request is already in progress.")
            try:
                if self.previous is not None and (path != "/tokenize" or url.query):
                    self.release_pair()
                    self.previous = None
                service.watch.phase("chat" if path in (CHAT, "/v1/responses", "/completion", "/v1/completions") else "prepare")
                return self.forward(service, url, path)
            except (OSError, http.client.HTTPException):
                # Before headers we can still report a confirmed guard stop to
                # Studio, while drain_post is waiting on this request. Never
                # append JSON or a success marker to an interrupted SSE stream.
                error = guard_stop82(service.watch)
                if self.started or error is None:
                    raise
                return self.fail(503, "memory_guard", str(error))
            finally:
                self.previous = None
                service.watch.phase("idle")
                service.busy.release()
        return self.forward(service, url, path)

    def forward(self, service, url, path):
        token_kind = None
        payload = None
        if self.command == "POST":
            lengths = self.headers.get_all("Content-Length", [])
            if len(lengths) != 1 or not lengths[0].isdecimal():
                return self.fail(411, "invalid_length", "One content length is required.")
            length = int(lengths[0])
            if not 0 < length <= LIMIT:
                return self.fail(413, "request_size", "Invalid request size")
            route_name = path.strip("/").replace("/", "_")
            note(f"event=adapter_input unix_ms={time.time_ns()//1000000} route={route_name} bytes={length}")
            # A normal tokenizer request can outlive the pairing window.
            # Expire the association, not the underlying HTTP request.
            raw = self.rfile.read(length)
            if path == "/tokenize" and self.previous is not None and time.monotonic() >= self.previous[2]:
                self.release_pair()
                self.previous = None
            if len(raw) != length:
                return
            try:
                payload = translate(path, raw, service.args.chat_template_kwargs,
                                    service.args.reasoning_budget,
                                    (lambda body: note(request_settings(body, service.sampling))) if path == CHAT else None,
                                    _wire=True, vision=getattr(service.args, "vision", True),
                                    survey88=getattr(service.args,"image_survey88",False))
            except VisionDisabled:
                return self.fail(400, "vision_disabled", "Nano is in text-only mode. Enable vision to send images.")
            except (ValueError, TypeError, RecursionError):
                return self.fail(400, "unsupported_request", "Check reasoning, duplicate fields, tool catalogues, bias or continuation.")
            del raw
            if not service.watch.admits():
                return self.fail(503, "memory_guard", "Memory clearance expired while preparing input.")
            if path == "/apply-template" and not url.query:
                try:
                    status, result = template_result(service, payload, self.defer, client=self.connection)
                except (ValueError, KeyError, TypeError, AttributeError):
                    return self.fail(502, "invalid_template", "Invalid Gufo template or count")
                return self.reply(status, result)
            if path == "/tokenize" and not url.query:
                if exact85(self.previous, payload):
                    self.release_pair()
                    note("event=studio_pair85 match=wire")
                    return self.reply(*native_count85(service, self.previous[1], self.connection))
                try:
                    body = json.loads(payload, object_pairs_hook=unique)
                except (ValueError, TypeError, RecursionError):
                    return self.fail(400, "invalid_request", "Invalid tokenizer arguments")
                probe = self.control_probe(body, payload)
                if probe is not None:
                    return self.reply(*probe)
                self.release_pair()
                counted = self.paired_count(self.previous, body, client=self.connection)
                if counted is not None:
                    note("event=studio_pair85 match=parsed")
                    return self.reply(*counted)
                matched = service.rendered.take(body)
                if matched is not None:
                    return self.reply(200, matched)
                token_kind = ("control" if control_probe85(body) else "add_special"
                              if isinstance(body, dict) and set(body) == {"content", "add_special"}
                              and body["add_special"] is True else "other")
                del body
                note("event=studio_tokenize source=native")
            if path == CHAT:
                start = perf_counter_ns()
                status, result = request_json(service, COUNT, payload, 180, client=self.connection)
                if status != 200:
                    return self.reply(status, result)
                count = result.get("input_tokens")
                if type(count) is not int or count <= 0:
                    return self.fail(502, "invalid_count", "Missing Gufo token count")
                note(f"input_tokens={count} context={service.args.ctx_size} count_ms={(perf_counter_ns()-start)/1_000_000:.3f}")
                if count >= service.args.ctx_size:
                    return self.fail(400, "context_length_exceeded",
                                     f"Input has {count} positions, context is {service.args.ctx_size}. No output fits.")
                if select.select([self.connection], [], [], 0)[0] and not self.connection.recv(1, socket.MSG_PEEK):
                    return
        if self.command == "POST" and not service.watch.admits():
            return self.fail(503, "memory_guard", "Memory clearance expired before forwarding.")
        cpu = cpu_snapshot(service.proc) if path == CHAT else None
        if cpu:
            note(f"event=chat_forward unix_ms={time.time_ns()//1000000}")
        conn = connect(service, 1200)
        watch = CancelWatch()
        res = None
        try:
            if self.command == "POST":
                watch.start(self.connection, conn.sock)
                check_post(service)
            send_native(conn, self.command, self.path, payload)
            del payload  # The synchronous send has completed. Do not retain images during decode.
            watch.phase = "before_headers"
            res = conn.getresponse()
            if token_kind:
                outcome = res.status if res.status in (200, 400) else "other"
                note(f"event=studio_token84 kind={token_kind} result={outcome}")
            watch.phase = "body"
            mime = res.getheader("Content-Type", "").partition(";")[0].strip().lower()
            # Gufo chat streams end with a complete SSE event. Keep HTTP framing
            # open until both that event and the upstream transfer are complete.
            sse = res.status == 200 and mime == "text/event-stream"
            chat_stream = sse and path in (CHAT, "/v1/completions")
            responses = sse and path == "/v1/responses"
            chunked = chat_stream or responses or res.chunked
            self.send_response(res.status)
            for name in ("Content-Type", "X-Request-ID", "Retry-After", "Cache-Control"):
                if res.getheader(name) is not None:
                    self.send_header(name, res.getheader(name))
            if chunked:
                self.send_header("Transfer-Encoding", "chunked")
            elif res.length is not None:
                self.send_header("Content-Length", str(res.length))
            self.send_header("Connection", "close")
            self.started = True
            self.end_headers()
            for chunk in relay_chunks(res, chat_stream, responses, batch=True):
                if chunked:
                    self.wfile.write(b"%x\r\n" % len(chunk) + chunk + b"\r\n")
                else:
                    self.wfile.write(chunk)
            if chunked:
                self.wfile.write(b"0\r\n\r\n")
        except http.client.IncompleteRead:
            note("event=adapter_incomplete")
            raise
        finally:
            try:
                watch.close(conn, res)
            finally:
                if cpu:
                    note(f"event=chat_end unix_ms={time.time_ns()//1000000}")
                    cpu_report(service.proc, "chat", cpu)

    def do_GET(self):
        self.started = False
        try:
            self.handle_one()
        except ClearanceLost:
            self.close_connection = True
            if not self.started:
                self.fail(503, "memory_guard", "Memory clearance expired while connecting.")
        except ClientDisconnected:
            self.close_connection = True
        except (OSError, http.client.HTTPException, ValueError, AttributeError):
            if not self.started:
                self.fail(502, "backend_error", "Gufo connection failed. Check the engine log.")

    do_POST = do_GET


class StudioServer(ThreadingHTTPServer):
    allow_reuse_address = False
    daemon_threads = True

    def drain_post(self, timeout=2):
        # Daemon handlers would otherwise die with the adapter even when
        # the engine already delivered the complete final POST.
        if self.busy.acquire(timeout=timeout):
            self.busy.release()
        else:
            note("event=adapter_drain_timeout")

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
        self.sampling = {}
        self.busy = threading.BoundedSemaphore(1)
        self.pair_gate = threading.BoundedSemaphore(1)
        self.probe84 = None
        self.live = threading.Event()
        super().__init__((HOST, args.port), Handler)


def guard_error82(watch, fallback):
    # Keep a child that exited on its own distinct from a requested stop.
    # Never include arbitrary exception text, process names or paths.
    message = {"ram": "Free RAM dropped below 8192 MiB. Free host memory before reloading.",
               "commit": "Available commit dropped below 8192 MiB. Free host memory before reloading.",
               "shared": "Gufo shared GPU memory reached the 4096 MiB stop threshold."}
    reason = getattr(watch, "stop_reason", None)
    if isinstance(reason, str) and reason in message:
        return EngineMismatch("Windows memory guard stopped this engine. " + message[reason])
    return EngineMismatch(fallback)


def guard_stop82(watch):
    if (getattr(watch, "stop_action", None) in ("requested", "job_cleanup")
            and getattr(watch, "stop_reason", None) in ("ram", "commit", "shared")):
        return guard_error82(watch, "Windows memory guard stopped this engine.")
    return None


def wait_guarded(proc, watch, *, field=False):
    stopping = threading.Event()
    requested = False
    if field:
        def control():
            nonlocal requested
            try:
                requested = sys.stdin.buffer.readline(32) == b"field-stop\n"
            finally:
                stopping.set()
        threading.Thread(target=control, daemon=True).start()
    # Exit the Job context even if the sampler's first termination request failed.
    while proc.poll() is None:
        if watch.unhealthy():
            raise guard_error82(watch, "Windows memory guard unavailable or tripped. Closing child job.")
        if stopping.is_set():
            if not requested or proc.poll() is not None:
                return 1
            note("event=field_stopped")
            return 0
        watch.failed.wait(0.25)
    # poll() can observe the exit before unhealthy() sees the stop.
    if error := guard_stop82(watch):
        raise error
    return proc.returncode or (1 if watch.failed.is_set() else 0)


def check_loaded_hip(proc, home, *, field):
    """Retry a transient snapshot before publishing a single readiness result."""
    from hip79 import loaded
    for attempt in range(3):
        module = loaded(proc, home)
        if (not field or module["status"] not in ("missing", "unavailable")
                or proc.poll() is not None or attempt == 2):
            break
        time.sleep(.05)
    note(f"event=hip_module status={module['status']} sha256={module['sha256']}")
    if module["status"] in ("mismatch", "multiple"):
        raise EngineMismatch("Unexpected HIP runtime loaded. Restore the complete G88 package.")
    if field and (module["status"] != "verified" or not module["match"]):
        raise EngineMismatch("Unable to confirm the loaded HIP runtime before the field test.")


def run_studio(args, key, build, env, home):
    with StudioServer(args, key) as server:
        with socket.socket() as reserve:
            reserve.bind((HOST, 0))
            server.inner = reserve.getsockname()[1]
        load_start = (time.monotonic(), time.process_time(), 0.0)
        with child(build(server.inner), env, home) as proc, monitor(proc, note, strict=args.strict_vram, guard=args.memory_guard) as watch:
            server.watch = watch
            server.proc = proc
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                deadline = time.monotonic() + 360
                while proc.poll() is None:
                    if watch.unhealthy():
                        raise guard_error82(watch, "Windows memory guard failed while loading.")
                    try:
                        if ready(server):
                            if args.strict_vram and not watch.verified.wait(timeout=4):
                                raise EngineMismatch("Missing live Windows memory counters at readiness.")
                            if not watch.admits():
                                raise guard_error82(watch, "Windows memory guard stopped this engine.")
                            cpu_report(proc, "load", load_start)
                            if args.engine_label in (NATIVE79, NATIVE80, NATIVE81, NATIVE82, NATIVE83, NATIVE84, NATIVE85, NATIVE86, NATIVE87, NATIVE88) and os.name == "nt":
                                check_loaded_hip(proc, home, field=os.environ.get("OWNGUFO_FIELD_TEST") == "1")
                            watch.phase("ready")
                            server.live.set()
                            note(f"ready context={args.ctx_size} session=1 "
                                 f"vision={'on' if getattr(args, 'vision', True) else 'off'} draft={args.draft_mode}")
                            result = wait_guarded(proc, watch, field=os.environ.get("OWNGUFO_FIELD_TEST") == "1")
                            break
                    except (OSError, http.client.HTTPException, ValueError, AttributeError):
                        pass
                    if time.monotonic() > deadline:
                        raise ValueError("Gufo readiness failed. Check model, actual context and projector.")
                    time.sleep(.25)
                else:
                    if error := guard_stop82(watch):
                        raise error
                    return proc.returncode or 1
            finally:
                server.live.clear()
                server.shutdown()
                if proc.poll() is not None:
                    server.drain_post()
        return result or int(watch.failed.is_set())


def main(argv, home, direct=False):
    if "--version" in argv:
        if home is None:
            print(VERSION)
            return 0
        label, digest = identity(home)
        print(f"{VERSION} / {label} sha256={digest[:16]}")
        return 0
    if "--help" in argv or "-h" in argv:
        print(HELP)
        return 0
    if "--list-devices" in argv and not {"--memory-plan", "--memory-check"}.intersection(argv):
        label, _ = identity(home)
        print("Available devices:")
        for line in device_lines(home, pinned71=label in CAPACITY):
            print(line)
        return 0
    args = parse(argv + (["--direct"] if direct else []), require_model=True)
    if not args.model:
        raise ValueError("Select the first supported GGUF split.")
    parts = resolve(args.model, args.mtp_model, args.mmproj, args.dflash_model,
                    studio=not args.direct, no_mmproj_auto=args.no_mmproj_auto)
    args.vision = parts.mmproj is not None
    if parts.projector_replaced:
        note("Studio supplied mmproj-F16.gguf. Using the matching local mmproj-BF16.gguf.")
    if args.memory_plan:
        configure(args, parts, None, note)
        note(plan67(args, parts))
        return 0
    if parts.profile.name == "gufo-flash-next":
        raise ValueError("Flash Next paused after G64 Windows system freeze. Use --memory-plan without GPU.")
    note("projector=local attention=BF16" if args.vision else "projector=off attention=BF16")
    args.alias = args.alias or parts.profile.name
    args.draft_mode = parts.mode
    exe = home / "gufo.exe"
    if not exe.is_file():
        raise ValueError("Missing packaged gufo.exe")
    label, digest = identity(home)
    args.engine_label = label
    args.memory_guard = label in PINNED
    note(f"event=engine_capabilities strict_allocator={int(label in NATIVES)} "
         f"nano_wait_check={int(label in COUNTED)} qwen_need={int(label in COUNTED)} "
         f"attention_update={int(label in PINNED)} joint_nano_plan={int(label in (NATIVE70, *CAPACITY))} "
         f"capacity_check={int(label in CAPACITY)} hip_runtime_verified={int(label in CAPACITY)}")
    if args.memory_guard:
        note("event=memory_guard ram_floor_mib=8192 commit_floor_mib=8192 shared_stop_mib=4096")
    args.prepared_ids = label == "OwnGufo-G64"
    extra = configure(args, parts, label, note)
    trial87 = args.nano_trial87
    field87 = os.environ.get("OWNGUFO_FIELD_TEST") == "1"
    if field87 and os.environ.get("OWNGUFO_TRIAL87"):
        if trial87 or any(os.environ.get(k) for k in ("OWNGUFO_CONTROL86", "OWNGUFO_FILTER_CONTROL80",
                                                       "OWNGUFO_HOST_CONTROL81", "OWNGUFO_Q8_CONTROL80")):
            raise ValueError("Isolate the G88 Nano trial")
        trial87 = os.environ["OWNGUFO_TRIAL87"]
    trial88 = args.nano_trial88
    if field87 and os.environ.get("OWNGUFO_TRIAL88"):
        if trial88:
            raise ValueError("Duplicate G88 trial")
        trial88 = os.environ["OWNGUFO_TRIAL88"]
    if trial88:
        import profile88
        if (trial88 not in profile88.MODES or trial87 or args.nano_trace
                or label != NATIVE88 or parts.profile.name != "gufo-nano" or parts.mode != "mtp"
                or not args.strict_vram or args.direct or args.memory_check or args.memory_plan
                or field87 and any(os.environ.get(k) for k in (
                    "OWNGUFO_CONTROL86", "OWNGUFO_FILTER_CONTROL80",
                    "OWNGUFO_HOST_CONTROL81", "OWNGUFO_Q8_CONTROL80"))):
            raise ValueError("G88 requires one isolated StrictVRAM Studio Nano MTP trial")
    if trial87 and (label not in (NATIVE87, NATIVE88) or parts.profile.name != "gufo-nano" or parts.mode != "mtp"
                    or not args.strict_vram or args.direct or args.memory_check or args.memory_plan):
        raise ValueError("--nano-trial87 requires G88 Studio Nano MTP with StrictVRAM")
    if args.nano_trace and (label not in (NATIVE81, NATIVE82, NATIVE83, NATIVE84, NATIVE85, NATIVE86, NATIVE87, NATIVE88) or parts.profile.name != "gufo-nano" or
                            parts.mode != "mtp" or not args.strict_vram):
        raise ValueError("--nano-trace requires G88 Studio Nano MTP with StrictVRAM")
    if label in (NATIVE82, NATIVE83, NATIVE84, NATIVE85, NATIVE86, NATIVE87, NATIVE88) and args.strict_vram and parts.profile.name == "gufo-nano":
        # A blocked preflight must still print the effective plan for Studio
        # and --memory-check. Keep the historical event order elsewhere.
        try:
            require67(args, parts, note)
        finally:
            note(plan67(args, parts))
    else:
        note(plan67(args, parts))
        require67(args, parts, note)
    extra += memory_options(args, parts)
    if args.memory_check:
        return 0
    if args.direct:
        if args.reasoning in ("off","on") or args.reasoning_effort == "none":
            extra += ["--think", args.reasoning if args.reasoning in ("on","off") else "off"]
        if args.reasoning_effort not in (None, "none"):
            extra += ["--reasoning-effort", args.reasoning_effort]
        if args.reasoning_budget is not None:
            extra += ["--reasoning-budget", str(args.reasoning_budget)]
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("LLAMA_", "GUFO_", "OWNGUFO_"))}
    if args.strict_vram:
        env["OWNGUFO_STRICT_VRAM"] = "1"
        if label in (NATIVE82, NATIVE83, NATIVE84, NATIVE85, NATIVE86, NATIVE87, NATIVE88) and parts.profile.name == "gufo-nano":
            env["OWNGUFO_NANO_CACHE82"] = str(args.cache_ram_mib)
        if args.nano_trace:
            env["OWNGUFO_TRACE73"] = "1"
            note("event=nano_trace81 scope=log counters=1")
        elif label in (NATIVE80, NATIVE81, NATIVE82, NATIVE83, NATIVE84, NATIVE85, NATIVE86, NATIVE87, NATIVE88) and not args.direct and os.environ.get("OWNGUFO_FIELD_TEST") == "1":
            env["OWNGUFO_TRACE73"] = "1"
            # The field launcher sanitizes the environment. The normal
            # Studio path never inherits a reference mode from the shell.
            host_base = label in (NATIVE81, NATIVE82, NATIVE83, NATIVE84, NATIVE85, NATIVE86, NATIVE87, NATIVE88) and os.environ.get("OWNGUFO_HOST_CONTROL81") == "original"
            if label in (NATIVE86, NATIVE87, NATIVE88) and parts.profile.name == "gufo-nano" and os.environ.get("OWNGUFO_CONTROL86") == "original":
                if host_base or os.environ.get("OWNGUFO_FILTER_CONTROL80") == "single" or os.environ.get("OWNGUFO_Q8_CONTROL80") == "original":
                    raise ValueError("Isolate the Nano verification trial")
                env["OWNGUFO_ARGMAX86"] = "1"
            if host_base and (os.environ.get("OWNGUFO_FILTER_CONTROL80") == "single" or
                              os.environ.get("OWNGUFO_Q8_CONTROL80") == "original"):
                raise ValueError("Host trial cannot change the filter or Q8 path")
            if host_base:
                env["OWNGUFO_BASE81"] = "1"
            elif os.environ.get("OWNGUFO_FILTER_CONTROL80") == "single":
                env["OWNGUFO_PREFILL80"] = "0"
            elif os.environ.get("OWNGUFO_Q8_CONTROL80") == "original":
                env["OWNGUFO_Q8_BASE80"] = "1"
    if trial88:
        if trial88 in profile88.PLAIN:
            env.pop("OWNGUFO_TRACE73", None)
        env.update(profile88.flags(trial88))
        note(profile88.marker(trial88))
    if label in (NATIVE87, NATIVE88) and (trial87 or args.nano_trace):
        import profile87
        env.update(profile87.flags(trial87 or "profile", profile=field87 or args.nano_trace or trial87 == "profile"))
        note(f"event=trial87 mode={trial87 or 'profile'} profile={int('OWNGUFO_PROFILE87' in env)}")
    note(queue_policy(label, parts.profile.name, parts.mode, args.nano_queues, env))
    if label == "Gufo-v0.45.0" and parts.profile.name == "gufo-nano" and args.nano_queues == "auto":
        note("Stock 0.45.0 has a known Nano MTP queue collision. Use the fixed G66 or G88 engine or 0.44.0.")
    def build(port):
        cmd = command(exe, parts, port, args.alias, args.ctx_size)
        if label in ("Gufo-v0.45.0", FIXED_LABEL, *PINNED):
            cmd.insert(2, "--no-download")
        return cmd + extra
    if args.spec_default:
        note(f"studio_spec=default draft={parts.mode} (native Gufo profile)")
    if args.chat_template_kwargs:
        note("Studio thinking defaults: " + ", ".join(sorted(args.chat_template_kwargs)))
    note(f"event=adapter_capabilities count={'prepared' if args.prepared_ids else 'stock'} "
         f"native_g64={int(args.prepared_ids)} memory_watch={int(os.name=='nt')}")
    note(f"engine={label} sha256={digest[:16]} profile={parts.profile.name} native scheduler/KV/template, "
         f"draft={parts.mode}, vision={'on' if args.vision else 'off'}, context={args.ctx_size}")
    if args.direct:
        note(f"Native local provider http://127.0.0.1:{args.port}/v1 (no authentication)")
        with child(build(args.port), env, home) as proc, monitor(proc, note, strict=args.strict_vram, guard=args.memory_guard) as watch:
            watch.phase("direct")
            result = wait_guarded(proc, watch)
        return result or int(watch.failed.is_set())
    return run_studio(args, get_key(args), build, env, home)


if __name__ == "__main__":
    try:
        root = Path(__file__).resolve().parent.parent
        argv = sys.argv[1:]
        info_only = any(x in argv for x in ("--help", "-h", "--memory-plan"))
        sys.exit(main(argv, None if info_only else engine_home(root)))
    except EngineMismatch as error:
        note(str(error))
        sys.exit(2)
    except (OSError, ValueError) as error:
        note(str(error) if isinstance(error, ValueError) else f"OS failure errno={error.errno} winerror={getattr(error, 'winerror', None)}")
        sys.exit(2)
    except KeyboardInterrupt:
        sys.exit(130)
