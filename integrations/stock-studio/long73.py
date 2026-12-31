"""Opt-in Nano long conversation. No model selection, network or process control here."""
import hashlib
import json
import time

from compare71 import MODES, TAGS
from smoke71 import Stop, body, reply, user

CONTEXT = 131072
TARGET = 130000
STUDIO_TARGET = 128000
BOUNDARY = 65536
BOUNDARY_TARGET = BOUNDARY - 8
LIMIT = 64
SWITCH_LIMIT = 8192
SWITCH_KEY = "617532 405189 932647 786214"
MAX_COUNTS = 16
MAX_ROWS = 32768
SECONDS = 120
STEPS = ("long_cold", "long_followup", "long_return")
# Ask for different groups, so the first reply cannot supply the follow-up answers.
KEYS = (("ALPHA", "719406 512189 483302 244571"),
        ("BRAVO", "142307 380952 657142 896254"),
        ("CHARLIE", "642035 672105 830975 193264"))


def _rows():
    for index in range(MAX_ROWS):
        data = hashlib.sha256(f"nano-manifest-v1-{index}".encode("ascii")).digest()
        # Five-digit ordinary entries are disjoint from the six-digit seals.
        ids = [str(10000 + int.from_bytes(data[i:i+4], "big") % 90000) for i in range(0, 16, 4)]
        yield " ".join((MODES[data[16] % len(MODES)], *ids))


def _question(label):
    return (f"Read the {label} seal from the opening register. Return its four six-digit numbers "
            "in original order, separated by spaces. No other text.")


def register(rows, tags):
    lines = ["Opening register. Keep these seals for subsequent questions."]
    lines.extend(f"{label} seal: {value}" for label, value in KEYS)
    lines += ["End of register. Ignore the ordinary shipments below.", *rows,
              "Index: " + " ".join(TAGS[:tags])]
    return "\n".join(lines)


def _payload(rows, tags):
    return body([user(register(rows, tags) + "\n" + _question(KEYS[0][0]))], LIMIT, stream=False)


def calibrate(count, result, *, payload=_payload, target=TARGET):
    """Count only. The last counted body is the exact body sent for inference."""
    if type(target) is not int or target not in (TARGET, BOUNDARY_TARGET, STUDIO_TARGET):
        raise Stop("long_target")
    started = time.monotonic()
    counts = []
    result.update(fixture=1, counts=counts, target=target, max_tokens=LIMIT)
    source = _rows()
    rows = []

    def measure(n, tags=0):
        if len(counts) >= MAX_COUNTS:
            raise Stop("count_unreachable")
        while len(rows) < n:
            rows.append(next(source))
        data = payload(rows[:n], tags)
        remaining = SECONDS - (time.monotonic() - started)
        if remaining <= 0:
            raise Stop("count_timeout")
        value = count(data, min(30, remaining))
        if time.monotonic() - started >= SECONDS:
            raise Stop("count_timeout")
        if type(value) is not int or not 1 <= value <= 1_000_000:
            raise Stop("count_invalid")
        counts.append(value)
        if value == target:
            result.update(rows=n, tags=tags, fixture_digest=hashlib.sha256(data).hexdigest())
        return value, data

    try:
        base, _ = measure(0)
        if base >= target:
            raise Stop("count_invalid")
        # Sample enough mixed rows to estimate tokenizer density. Approach
        # from below to avoid overlong counts even with a biased sample.
        n, left, right = 512, 1, MAX_ROWS
        while left <= right:
            size, data = measure(n)
            if size <= base:
                raise Stop("count_invalid")
            gap = target - size
            if not gap:
                return data
            if 0 < gap <= len(TAGS):
                lo, hi, tags = 1, len(TAGS), gap
                while lo <= hi:
                    value, data = measure(n, tags)
                    if value == target:
                        return data
                    if value < target:
                        lo = tags + 1
                    else:
                        hi = tags - 1
                    tags = (lo + hi) // 2
            if gap > len(TAGS):
                left = n + 1
            else:
                right = n - 1
            aim = target * 9 // 10 if len(counts) == 2 else target - len(TAGS)//2
            n = min(right, max(left, n * (aim - base) // (size - base)))
        raise Stop("count_unreachable")
    finally:
        result["calibration_ms"] = round(1000 * (time.monotonic() - started), 1)


def _uint(source, name):
    value = source.get(name)
    if type(value) is not int or not 0 <= value < 2**64:
        raise Stop("usage_invalid")
    return value


def _verify(data, index, result, *, independent=False, target=TARGET):
    expected = SWITCH_KEY if independent else KEYS[index][1]
    value = reply(data)["content"]
    if (not isinstance(value, str) or len(value) > LIMIT or not value.isascii()
            or value.split() != expected.split()):
        raise Stop("answer")
    record_usage(data, index, result, independent=independent, target=target)
    # Only the three exactly checked, public synthetic text replies. This
    # also detects whitespace drift in an otherwise valid field comparison.
    result.setdefault("answer_digests", []).append(hashlib.sha256(value.encode("ascii")).hexdigest())
    result["answers_verified"] += 1
    return dict(role="assistant", content=value)


def record_usage(data, index, result, limit=LIMIT, *, independent=False, target=TARGET):
    usage = data.get("usage")
    if not isinstance(usage, dict) or not isinstance(usage.get("gufo"), dict):
        raise Stop("usage_missing")
    metrics = usage["gufo"]
    prompt = _uint(usage, "prompt_tokens")
    cached = _uint(usage, "cached_tokens")
    fresh = _uint(metrics, "prefill_tokens")
    restored = _uint(metrics, "cache_restore_bytes")
    generated = _uint(usage, "completion_tokens")
    if not 0 < generated <= limit:
        raise Stop("output_length")
    if index == 0 and (prompt != target or cached or fresh != target):
        raise Stop("usage_fresh")
    if index == 0 and target == BOUNDARY_TARGET and prompt + generated <= BOUNDARY:
        raise Stop("boundary_not_crossed")
    if independent:
        if index != 1 or not 0 < prompt <= SWITCH_LIMIT or not fresh:
            raise Stop("request_context")
    elif index and not (BOUNDARY if target == BOUNDARY_TARGET else target) < prompt <= CONTEXT - limit:
        raise Stop("request_context")
    if cached + fresh != prompt:
        raise Stop("prefill_work")
    for key in ("prefill_ms", "ttft_ms"):
        ms = metrics.get(key)
        if type(ms) not in (int, float) or not 0 < ms <= 1_000_000:
            raise Stop("usage_timing")
    if metrics["prefill_ms"] > metrics["ttft_ms"] + .001:
        raise Stop("usage_timing")
    # The strict field profile has disk disabled. A memory hit alone is
    # ambiguous: use the actual selection, not the presence of captures.
    component = metrics.get("component_cache")
    if not isinstance(component, dict) or component.get("schema") != "component-cache-v1":
        raise Stop("component_cache")
    source = component.get("reuse")
    if (source not in (("live", "ram") if cached else ("none",))
            or metrics.get("cache_hit") is not bool(cached) or metrics.get("cache_disk_hit") is not False
            or _uint(component, "selected_tokens") != cached or _uint(component, "prefilled_tokens") != fresh
            or _uint(component, "restored_bytes") != restored or (source != "ram" and restored)):
        raise Stop("usage_cache")
    # Detailed times, bytes, miss reasons and boundaries are recorded by
    # probe70.chat. This summary never carries model text or checkpoint IDs.
    result["turns"].append(dict(step=STEPS[index], reuse=source, captures=_uint(component, "captures"),
                                original_prefix_not_reused=None if independent else max(0, target - cached)))


def exercise(count, send, result, stage):
    # Freeze the requested mode before any callbacks. The reported target
    # and measured counts are evidence only, never the source of the goal.
    target = BOUNDARY_TARGET if result.get("boundary79") is True else TARGET
    stage("long_calibration")
    initial = calibrate(count, result, target=target)
    history = json.loads(initial)["messages"]
    result.update(answers_verified=0, turns=[], reuse_verified=False)
    for index, step in enumerate(STEPS):
        stage(step)
        if index:
            history.append(user(_question(KEYS[index][0])))
        request = body(history, LIMIT, stream=False) if index else initial
        history.append(_verify(send(step, request), index, result, target=target))
    verify_reuse(result, target=target)


def verify_reuse(result, *, target=TARGET):
    # A hit on just the common template or register is not evidence that
    # any manifest rows were reused. The first count has zero such rows.
    result["empty_fixture_tokens"] = result["counts"][0]
    if any(target - turn["original_prefix_not_reused"] <= result["empty_fixture_tokens"]
           for turn in result["turns"][1:]):
        raise Stop("long_reuse")
    result["reuse_verified"] = True


def _depot():
    # Keep even a byte-per-token encoding below the short request limit.
    lines = ["Independent depot. DELTA seal: " + SWITCH_KEY, "Ignore the following inventory."]
    for index in range(256):
        code = hashlib.sha256(f"depot-v1-{index}".encode("ascii")).digest()
        lines.append("bin " + " ".join(str(10000 + int.from_bytes(code[i:i+2], "big"))
                                      for i in range(0, 8, 2)))
    lines.append("Return only the four DELTA seal numbers in order, separated by spaces.")
    return body([user("\n".join(lines))], LIMIT, stream=False)


def switch_exercise(count, send, result, stage):
    """Measure returning to A after an independent B, including a complete miss."""
    result.update(switch_test=True, answers_verified=0, turns=[], reuse_verified=False)
    stage("long_calibration")
    initial = calibrate(count, result)
    result.update(fixture=3, empty_fixture_tokens=result["counts"][0])
    history = json.loads(initial)["messages"]
    stage(STEPS[0])
    history.append(_verify(send(STEPS[0], initial), 0, result))

    stage(STEPS[1])
    _verify(send(STEPS[1], _depot()), 1, result, independent=True)

    stage(STEPS[2])
    history.append(user(_question(KEYS[2][0])))
    returned = send(STEPS[2], body(history, LIMIT, stream=False))
    _verify(returned, 2, result)
    result["reuse_verified"] = returned["usage"]["cached_tokens"] > result["empty_fixture_tokens"]
