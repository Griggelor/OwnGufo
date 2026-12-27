"""One opt-in Nano transport experiment, in its own guarded field process."""
import http.client
import re
import select
import socket
import time

import compare71
import smoke71
from smoke71 import Stop
from win_guard import owns_listener

SUBMIT_SECONDS = 30
CANCEL_SECONDS = 15
DECODE_EVENTS = {"nano_mtp", "nano_lookup", "nano_drafts", "nano_cost79"}
GUARD_EVENTS = {"memory_stop", "device_lost", "device_lost_shutdown", "gpu_wait_gave_up",
                "adapter_drain_timeout", "load_failed"}


def _events(proc, lines, start, deadline):
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise Stop("cancel_process_exit")
        if start == len(lines):
            time.sleep(.005)
            continue
        line = lines[start]
        start += 1
        if "event=" not in line:
            continue
        pairs = re.findall(r"(?:^|\s)(\w+)=(\S*)", line)
        fields = dict(pairs)
        if len(pairs) != len(fields):
            raise Stop("cancel_duplicate_field")
        event = fields.get("event", "").rstrip(":")
        if event in GUARD_EVENTS:
            raise Stop("cancel_guard")
        yield start, event, fields


def _abort(proc, port, key, lines, result, host, path):
    # A non-streaming request keeps response headers pending even on servers
    # that send SSE headers before scheduling the first model operation.
    body = compare71.payload(compare71.records()[:200], 0)
    index = len(lines)
    conn = http.client.HTTPConnection(host, port, timeout=5)
    try:
        conn.connect()
        if not owns_listener(proc, port):
            raise Stop("listener_owner")
        conn.auto_open = False
        conn.request("POST", path, body, {"Content-Type": "application/json", "Authorization": "Bearer " + key})
        forwarded = False
        for index, event, fields in _events(proc, lines, index, time.monotonic() + SUBMIT_SECONDS):
            if event == "chat_forward":
                if forwarded:
                    raise Stop("cancel_order")
                forwarded = True
            elif event == "nano_prefill":
                rows = fields.get("rows", "")
                if not forwarded or fields.get("stage") != "submitted" or not (
                        re.fullmatch("[1-9][0-9]{0,3}", rows) and int(rows) < 8192):
                    raise Stop("cancel_prefill_marker")
                result["prefill_submitted_rows"] = int(rows)
                break
            elif event in DECODE_EVENTS or event in ("nano_wait", "chat_end", "adapter_cancel") or (
                    event == "completed" and fields.get("path") == path):
                raise Stop("cancel_window_missed")
        else:
            raise Stop("cancel_no_prefill")
        if select.select([conn.sock], [], [], 0)[0]:
            raise Stop("cancel_window_missed")
        start = time.monotonic()
        # The pump can already have received the end of the pass in the
        # very same read burst. Preserve this boundary before closing the
        # socket, but never delay shutdown to parse the backlog.
        buffered = len(lines)
        conn.sock.shutdown(socket.SHUT_RDWR)
        return index, buffered, start
    finally:
        conn.close()


def _confirm(proc, lines, index, buffered, start, result, path):
    ended = False
    for cursor, event, fields in _events(proc, lines, index, start + CANCEL_SECONDS):
        # A later nano_wait may be normal cleanup of an already submitted
        # pass. Decode activity on either side invalidates a prefill sample.
        if event in DECODE_EVENTS or (cursor <= buffered and (
                event in ("nano_wait", "chat_end", "adapter_cancel") or
                (event == "completed" and fields.get("path") == path))):
            raise Stop("cancel_window_missed")
        elapsed = round(1000 * (time.monotonic() - start), 2)
        if event == "adapter_cancel":
            if result["before_headers"] or fields.get("phase") != "before_headers" or fields.get("shutdown") != "1":
                raise Stop("cancel_shutdown_unconfirmed")
            result.update(before_headers=True, shutdown_observed_ms=elapsed)
        elif event == "chat_end":
            if ended or not result["before_headers"]:
                raise Stop("cancel_order")
            ended = True
        elif event == "completed" and fields.get("path") == path:
            if (result["native_cancelled"] or fields.get("method") != "POST" or "error_code" in fields
                    or fields.get("status") not in ("200", "499")
                    or fields.get("outcome") != "disconnected" or fields.get("finish") != "cancelled"):
                raise Stop("cancel_unconfirmed")
            # Gufo result.rs emits generated_tokens even for a cancelled
            # buffered reply. No absent or malformed count proves zero.
            work = [fields.get("generated_tokens", "")]
            work.extend(fields[k] for k in ("draft_rounds", "draft_accepted", "draft_proposed") if k in fields)
            if any(not re.fullmatch(r"0|[1-9][0-9]*", value) for value in work):
                raise Stop("cancel_unconfirmed")
            if any(value != "0" for value in work):
                raise Stop("cancel_window_missed")
            result.update(native_cancelled=True, native_cancel_observed_ms=elapsed, generated_tokens=0)
        elif event == "chat_forward":
            raise Stop("cancel_order")
        if ended and result["native_cancelled"]:
            return
    raise Stop("cancel_timeout")


def probe(proc, port, key, lines):
    """Call after readiness with the field log pump active. Never execute tools.

    Times include log delivery and polling. Neither prefill submission nor the
    native request outcome is a GPU completion fence.
    """
    from probe70 import CHAT, HOST, request

    result = dict(verdict="fail", reasons=[], prefill_submitted_rows=None, before_headers=False,
                  native_cancelled=False, recovery_ok=False, gpu_stop_ms=None)
    try:
        index, buffered, start = _abort(proc, port, key, lines, result, HOST, CHAT)
        _confirm(proc, lines, index, buffered, start, result, CHAT)
        recovery = smoke71.body([smoke71.user("What is 23 plus 19? Answer with the number only.")])
        sent = time.monotonic()
        data = request(proc, port, key, body=recovery)
        smoke71.text_reply(data, "42")
        result.update(recovery_ok=True, recovery_ms=round(1000 * (time.monotonic() - sent), 2),
                      verdict="pass")
    except Stop as exc:
        if str(exc) == "cancel_window_missed":
            result["verdict"] = "incomplete"
        result["reasons"].append(str(exc))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError, RecursionError,
            http.client.HTTPException):
        result["reasons"].append("cancel_transport")
    return result
