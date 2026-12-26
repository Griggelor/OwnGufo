"""One fixed dispatch extraction with a bounded, count-only length calibration."""
import hashlib
import json
import time

from smoke71 import Stop, reply

TARGET = 6001
LIMIT = 320
MAX_COUNTS = 16
MAX_ROWS = 1024
SECONDS = 30
# Four distinct six-digit fields in each marked record. The answer reverses
# the field order, so copying a contiguous span cannot satisfy the task.
RUSH = (
    "719406 512189 483302 244571",
    "142307 380952 657142 896254",
    "642035 672105 830975 193264",
    "523971 195823 304627 458261",
    "880315 541287 354977 617439",
    "397021 221560 436517 803612",
    "506848 633723 971652 190745",
    "473618 527451 937402 182935",
)
TAGS = ("air bag book box bus car cat city cloud coat cup day desk dog door east field fire fish food "
        "game gold green hand head hill home house ice lake land light line map moon name night north "
        "paper park pen phone rain red river road rock room sand sea ship shop sky snow south star "
        "stone sun town train tree water west wind wood world").split()
MODES = "local rail truck sea cargo air bike van ferry depot mail regular".split()


def records():
    # Digest-derived synthetic IDs keep the same input across Python releases.
    rows = []
    for index in range(MAX_ROWS):
        data = hashlib.sha256(f"dispatch-v1-{index}".encode("ascii")).digest()
        values = [str(100000 + int.from_bytes(data[i:i+4], "big") % 900000) for i in range(0, 16, 4)]
        rows.append(" ".join([MODES[data[16] % len(MODES)], *values]))
    return rows


def payload(rows, tags):
    lines = [
        "Extract the eight RUSH shipments from this manifest. Ignore every other shipment.",
        "Columns are service, order, lot, route, crate. Keep the RUSH rows in their original order.",
        "For each output row reverse the order of the four fields to crate route lot order.",
        "Keep the digits inside each number unchanged. Return numbers only, no headings.",
    ]
    for i, marked in enumerate(RUSH):
        if i:
            lines.extend(rows[len(rows)*(i-1)//7:len(rows)*i//7])
        lines.append("RUSH " + marked)
    lines += ["Index tags: " + " ".join(TAGS[:tags]),
              "Report the eight RUSH rows only. Each line: crate route lot order. Spaces between numbers."]
    return json.dumps(dict(model="gufo-nano", stream=False, max_tokens=LIMIT, temperature=0, reasoning_budget_tokens=0,
                           messages=[dict(role="user", content="\n".join(lines))],
                           chat_template_kwargs={"enable_thinking": False})).encode()


def calibrate(count, state):
    """Estimate whole rows, then fine-tune with distinct index terms. Never guess a fit."""
    rows = records()
    start = time.monotonic()
    attempts = []
    state.update(fixture=1, counts=attempts, target=TARGET, max_tokens=LIMIT)
    tried = set()

    def measure(n, tags=0):
        if len(attempts) >= MAX_COUNTS or (n, tags) in tried:
            raise Stop("count_unreachable")
        tried.add((n, tags))
        data = payload(rows[:n], tags)
        remaining = SECONDS - (time.monotonic() - start)
        if remaining <= 0:
            raise Stop("count_timeout")
        value = count(data, remaining)
        if time.monotonic()-start >= SECONDS:
            raise Stop("count_timeout")
        if type(value) is not int or not 1 <= value <= 1_000_000:
            raise Stop("count_invalid")
        attempts.append(value)
        if value == TARGET:
            # This digest covers the fixed synthetic HTTP body only. Do not
            # fingerprint user prompts or data returned by the model.
            state.update(rows=n, tags=tags, fixture_digest=hashlib.sha256(data).hexdigest())
        return value, data

    try:
        base, _ = measure(0)
        if base >= TARGET:
            raise Stop("count_invalid")
        n = 96
        low, high = 1, MAX_ROWS
        while low <= high:
            tokens, data = measure(n)
            if tokens == TARGET:
                return data
            if tokens <= base:
                raise Stop("count_invalid")
            gap = TARGET - tokens
            if 0 < gap <= len(TAGS):
                left, right, tags = 1, len(TAGS), gap
                while left <= right:
                    size, data = measure(n, tags)
                    if size == TARGET:
                        return data
                    if size < TARGET:
                        left = tags + 1
                    else:
                        right = tags - 1
                    tags = (left + right) // 2
            if gap > len(TAGS):
                low = n + 1
            else:
                high = n - 1
            estimate = n * (TARGET - base - len(TAGS)//2) // (tokens - base)
            n = min(high, max(low, estimate))
        raise Stop("count_unreachable")
    finally:
        state["calibration_ms"] = round(1000 * (time.monotonic()-start), 1)


def verify(data):
    content = reply(data)["content"]
    expected = [marked.split()[::-1] for marked in RUSH]
    if not isinstance(content, str) or [line.split() for line in content.strip().splitlines()] != expected:
        raise Stop("answer")
    usage = data.get("usage")
    if not isinstance(usage, dict) or not isinstance(usage.get("gufo"), dict):
        raise Stop("usage_missing")
    gufo = usage["gufo"]
    actual = usage.get("completion_tokens")
    if type(actual) is not int or not 64 < actual <= LIMIT:
        raise Stop("output_length")
    for item, name, value in ((usage, "prompt_tokens", TARGET), (usage, "cached_tokens", 0),
                              (gufo, "prefill_tokens", TARGET)):
        if type(item.get(name)) is not int or item[name] != value:
            raise Stop("usage_fresh")
    if (gufo.get("cache_hit") is not False or gufo.get("cache_disk_hit") is not False
            or type(gufo.get("cache_restore_bytes")) is not int or gufo["cache_restore_bytes"] != 0
            or type(gufo.get("cache_restore_ms")) not in (int, float) or gufo["cache_restore_ms"] != 0):
        raise Stop("usage_fresh")
    for name in ("decode_ms", "prefill_ms", "ttft_ms"):
        if type(gufo.get(name)) not in (int, float) or not 0 < gufo[name] <= 1_000_000:
            raise Stop("usage_timing")
    if gufo["prefill_ms"] > gufo["ttft_ms"] + .001:
        raise Stop("usage_timing")
