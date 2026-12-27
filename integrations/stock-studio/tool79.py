"""Validate a buffered Chat tool result before the lab fixture authorizes it.

The transport owns the complete body and duplicate-aware envelope decoder.
The fixture still owns the permitted function, argument schema and effects.
No streaming, retries, content inspection, logging or execution here.
"""
import json
import math
import re


class Invalid(ValueError):
    """Fixed codes only. Do not copy model-provided details into diagnostics."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise Invalid("duplicate_json")
    return obj


def _finite(text):
    number = float(text)
    if not math.isfinite(number):
        raise Invalid("tool_arguments")
    return number


def _exact_loop(exc):
    # Only classify an already rejected document. Never search valid JSON
    # for repeated substrings, repeated elements or common string suffixes.
    raw = exc.doc
    if exc.msg == "Extra data":
        # At least two complete, byte-identical object spellings. Only JSON
        # whitespace may separate them. Do not treat different calls as a loop.
        first = raw[:exc.pos].strip(" \t\r\n")
        if not first.startswith("{"):
            return False
        pos = exc.pos
        while pos < len(raw):
            if not raw.startswith(first, pos):
                return False
            pos += len(first)
            while pos < len(raw) and raw[pos] in " \t\r\n":
                pos += 1
        return True
    if exc.msg == "Unterminated string starting at":
        # Require the entire unclosed string to consist of at least three
        # equal periods. Its shortest period is its first nonzero rotation.
        text = raw[exc.pos + 1:]
        if text:
            period = (text + text).find(text, 1)
            return 3 * period <= len(text) and len(text) % period == 0
    return False


def _arguments(raw, limit):
    if not isinstance(raw, str) or len(raw) > limit:
        raise Invalid("tool_arguments")
    try:
        if len(raw.encode("utf-8")) > limit:
            raise Invalid("tool_arguments")
        obj = json.loads(raw, object_pairs_hook=_unique, parse_constant=_finite, parse_float=_finite)
        if not isinstance(obj, dict):
            raise Invalid("tool_arguments")
        # A JSON escape can introduce an unpaired surrogate even when
        # the wire bytes were valid UTF-8. Include keys and nested arrays.
        pending = [obj]
        while pending:
            value = pending.pop()
            if isinstance(value, dict):
                pending.extend(value)
                pending.extend(value.values())
            elif isinstance(value, list):
                pending.extend(value)
            elif isinstance(value, str):
                value.encode("utf-8")
        return obj
    except Invalid:
        raise
    except json.JSONDecodeError as exc:
        raise Invalid("tool_loop" if _exact_loop(exc) else "tool_arguments") from None
    except (ValueError, RecursionError, OverflowError):
        raise Invalid("tool_arguments") from None


def check(data, *, stream, max_bytes=65536):
    """Return all argument objects in order, or reject the whole reply.

    Call only on a complete, non-streaming tool response. The default byte
    budget matches probe70's body cap. The fixed long agent uses 256 bytes.
    A successful result grants no permission to invoke a tool.
    """
    if (stream is not False or not isinstance(data, dict) or "error" in data
            or data.get("object") == "chat.completion.chunk"):
        raise Invalid("finish")
    choices = data.get("choices")
    if (not isinstance(choices, list) or len(choices) != 1
            or not isinstance(choices[0], dict) or "delta" in choices[0]
            or choices[0].get("finish_reason") != "tool_calls"):
        raise Invalid("finish")
    message = choices[0].get("message")
    if (not isinstance(message, dict) or message.get("role") != "assistant"
            or message.get("function_call") is not None or message.get("refusal")):
        raise Invalid("answer")
    calls = message.get("tool_calls")
    if not isinstance(calls, list) or not calls:
        raise Invalid("tool_count")
    identities = set()
    arguments = []
    for call in calls:
        if not isinstance(call, dict) or call.get("type") != "function":
            raise Invalid("tool_identity")
        key = call.get("id")
        fn = call.get("function")
        if (not isinstance(key, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", key)
                or not isinstance(fn, dict) or not isinstance(fn.get("name"), str)
                or not fn["name"].strip()):
            raise Invalid("tool_identity")
        if key in identities:
            raise Invalid("tool_count")
        identities.add(key)
        arguments.append(_arguments(fn.get("arguments"), max_bytes))
    return tuple(arguments)
