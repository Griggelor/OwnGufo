"""Small fixed Nano probes. No external images, user tools or model-selected paths."""
import base64
import json
from pathlib import Path
import re
import secrets
import struct
import tempfile
import time
import zlib

STEPS = ("copy", "vision", "followup", "tool", "receipt", "cancel", "recovery")
TOOL = "write-note"
VALUE = "2+3=5\n7-2=5"


class Stop(Exception):
    """Fixed diagnostic codes only."""


def unique(pairs):
    row = dict(pairs)
    if len(row) != len(pairs):
        raise Stop("duplicate_json")
    return row


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique)


def image_url():
    """Generate an RGB PNG containing two equal solid panels."""
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    header = struct.pack(">IIBBBBB", 384, 256, 8, 2, 0, 0, 0)
    row = b"\0" + b"\xff\0\0" * 192 + b"\0\0\xff" * 192
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) +
           chunk(b"IDAT", zlib.compress(row * 256)) + chunk(b"IEND", b""))
    return "data:image/png;base64," + base64.b64encode(png).decode("ascii")


def user(content):
    return dict(role="user", content=content)


def body(messages, limit=24, **options):
    return json.dumps(dict(model="gufo-nano", messages=messages, temperature=0, max_tokens=limit, reasoning_budget_tokens=0,
                           chat_template_kwargs={"enable_thinking": False}, **options)).encode()


def reply(data, *, tool=False):
    choices = data["choices"]
    if ("error" in data or not isinstance(choices, list) or len(choices) != 1
            or choices[0]["finish_reason"] != ("tool_calls" if tool else "stop")):
        raise Stop("finish")
    msg = choices[0]["message"]
    if (msg.get("role") != "assistant" or msg.get("reasoning_content") or msg.get("reasoning")
            or msg.get("function_call") or (not tool and msg.get("tool_calls"))):
        raise Stop("answer")
    return msg


def text_reply(data, expected):
    value = reply(data)["content"]
    if not isinstance(value, str) or value.strip().casefold() != expected.casefold():
        raise Stop("answer")
    return dict(role="assistant", content=value)


def first_delta(response):
    """Wait for real text, ignoring role-only frames and heartbeat comments."""
    if response.headers.get_content_type() != "text/event-stream":
        raise Stop("cancel_mime")
    remaining = 65536
    while remaining > 0:
        line = response.readline(remaining + 1)
        remaining -= len(line)
        if not line or remaining < 0:
            break
        line = line.strip()
        if not line or line.startswith(b":"):
            continue
        if not line.startswith(b"data:") or line[5:].strip() == b"[DONE]":
            break
        item = decode(line[5:])
        choices = item.get("choices")
        if "error" in item or not isinstance(choices, list) or len(choices) != 1:
            break
        choice = choices[0]
        delta = choice["delta"]
        if (choice.get("finish_reason") is not None or delta.get("tool_calls")
                or delta.get("reasoning_content") or delta.get("role", "assistant") != "assistant"):
            break
        if isinstance(delta.get("content"), str) and delta["content"].strip():
            return
    raise Stop("cancel_no_text")


def tool_call(data):
    msg = reply(data, tool=True)
    calls = msg.get("tool_calls")
    if msg.get("content") not in (None, "") or not isinstance(calls, list) or len(calls) != 1:
        raise Stop("tool_count")
    call = calls[0]
    if (not isinstance(call.get("id"), str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", call["id"])
            or call.get("type") != "function" or call["function"].get("name") != TOOL):
        raise Stop("tool_identity")
    raw = call["function"]["arguments"]
    if not isinstance(raw, str) or decode(raw) != {"note": {"text": VALUE}}:
        raise Stop("tool_arguments")
    # Replay only the validated call, never arbitrary fields from the response.
    return dict(id=call["id"], type="function", function=dict(name=TOOL, arguments=raw))


def check_effect(send, result):
    note = dict(type="object", required=["text"], properties={"text": {"type": "string"}},
                additionalProperties=False)
    params = dict(type="object", required=["note"], properties={"note": note}, additionalProperties=False)
    tools = [dict(type="function", function=dict(name=TOOL, description="Save a test note", parameters=params))]
    history = [user("Call write-note exactly once with the following JSON, then after the tool returns "
                    'reply with only its receipt code.\n{"note":{"text":"2+3=5\\n7-2=5"}}')]
    start = time.monotonic()
    call = tool_call(send("tool", body(history, 128, tools=tools, tool_choice="required",
                                       parallel_tool_calls=False)))
    # An exclusively created file in a fresh directory, closed and reopened before acknowledgement.
    # No path, command, file mode or executable ever comes from the model.
    with tempfile.TemporaryDirectory(prefix="nano-check-") as root:
        path = Path(root) / "note.json"
        receipt = secrets.token_hex(4)
        with path.open("x", encoding="utf-8") as file:
            json.dump(dict(note=decode(call["function"]["arguments"])["note"], receipt=receipt), file)
        expected = {"note": {"text": "2+3=5\n7-2=5"}, "receipt": receipt}
        if decode(path.read_bytes()) != expected:
            raise Stop("tool_readback")
        result["readback_ms"] = round((time.monotonic() - start) * 1000, 1)
        result["readback"] = True
        history += [dict(role="assistant", content=None, tool_calls=[call]),
                    dict(role="tool", tool_call_id=call["id"], content=json.dumps({"receipt": receipt}))]
        text_reply(send("receipt", body(history, tools=tools, tool_choice="none")), receipt)
        if decode(path.read_bytes()) != expected:
            raise Stop("tool_changed")
    result["tool_cleanup"] = True


def exercise(send, result):
    history = [user([dict(type="image_url", image_url=dict(url=image_url())),
                     dict(type="text", text="What color is the left half? One English word only.")])]
    history.append(text_reply(send("vision", body(history)), "red"))
    history.append(user("What color is the right half of that image? One English word only."))
    text_reply(send("followup", body(history)), "blue")
    check_effect(send, result)
    send("cancel", body([user("List the integers from 1 through 200, one per line.")], 256, stream=True))
    text_reply(send("recovery", body([user("What is 23 plus 19? Answer with the number only.")])), "42")
