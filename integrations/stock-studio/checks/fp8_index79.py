"""Offline Nano index-key experiment. Run with Python 3.10+ and no weights.

The FP16 reference and E4M3FN candidate use the same synthetic queries,
weights and CPU score reduction. This is a ranking counterexample, not an
emulation of GPU rounding, a model-quality estimate or a speed benchmark.
"""
from bisect import bisect_left
import json
import math
from random import Random
from struct import Struct


D, HEADS, K = 128, 4, 2048
F16, F32 = Struct("<e"), Struct("<f")


def f16(x):
    return F16.unpack(F16.pack(x))[0]


def f32(x):
    return F32.unpack(F32.pack(x))[0]


def decode(code):
    """E4M3FN has finite exponent-15 values through 0x7e and signed zeros."""
    mag = code & 127
    if mag == 127:
        return math.nan
    exponent, fraction = divmod(mag, 8)
    value = fraction / 512 if exponent == 0 else (8 + fraction) * 2.0 ** (exponent - 10)
    return -value if code & 128 else value


VALUES = tuple(decode(i) for i in range(127))


def encode(value):
    """Round finite FP32 inputs to nearest even, saturating at ±448."""
    if not math.isfinite(value):
        raise ValueError("nonfinite index value")
    x = abs(value)
    hi = min(126, bisect_left(VALUES, x))
    if hi:
        midpoint = (VALUES[hi] + VALUES[hi - 1]) / 2
        if x < midpoint or (x == midpoint and hi & 1):
            hi -= 1
    return hi | (128 if math.copysign(1, value) < 0 else 0)


def pack_row(key):
    peak = max(map(abs, key))
    scale = f32(peak / 448) if peak else 1.0
    return bytes(encode(f32(x / scale)) for x in key), F32.pack(scale)


def restore(packed):
    data, scalar = packed
    scale = F32.unpack(scalar)[0]
    # Return to the original FP16 key operand format before the dot product.
    return tuple(f16(f32(decode(code) * scale)) for code in data)


def score(query, weights, key):
    # Scalar FP32 surrogate for eight 16-coordinate steps per head.
    total = 0.0
    for head, w in zip(query, weights, strict=True):
        dot = 0.0
        for start in range(0, D, 16):
            dot = f32(dot + sum(head[j] * key[j] for j in range(start, start + 16)))
        total = f32(total + max(dot, 0.0) * w)
    return total


def top(scores):
    ranked = sorted(range(len(scores)), key=lambda i: (-scores[i], i))
    cutoff = scores[ranked[K-1]]
    # Match the returned order, including selection of low ids at ties.
    return sorted(ranked[:K]), scores.count(cutoff), cutoff - scores[ranked[K]]


def run(case):
    rng = Random(79)
    if case == "mixed":
        query = [[f16(rng.uniform(-1, 1)) for _ in range(D)] for _ in range(HEADS)]
    else:
        query = [[float(i == h) for i in range(D)] for h in range(HEADS)]
    gain = f32(1 / math.sqrt(HEADS * D))
    weights = [f32(w * gain) for w in (1, -0.5, 0.25, 0.125)]
    before, after = [], []
    for i in range(2*K):
        if case == "mixed":
            key = [f16(rng.uniform(-1, 1)) for _ in range(D)]
        else:
            # Head 0 distinguishes close scores. A large feature invisible
            # to all heads controls the row's scale. Other heads stay fixed.
            key = [1., 1., 1., 1.] + [0.] * (D-5) + [1.75]
            if case == "near_cutoff":
                key[0] += (20 * (i // K) + i % 16) / 1024
            elif case == "tied_different_scales":
                key[-1] += (i // K) / 64
        before.append(score(query, weights, key))
        after.append(score(query, weights, restore(pack_row(key))))
    ref, ties, gap = top(before)
    candidate, ties8, gap8 = top(after)
    overlap = len(set(ref).intersection(candidate))
    if case == "tied":
        assert candidate == ref == list(range(K)) and ties == ties8 == 2*K
    if case == "near_cutoff":
        assert ref == list(range(K, 2*K)) and gap > 0
        assert candidate == list(range(K)) and ties8 == 2*K
    if case == "tied_different_scales":
        assert ref == list(range(K)) and candidate == list(range(K, 2*K))
    if case == "mixed":
        assert 0 < overlap < K
    return dict(case=case, retained=overlap, overlap=overlap/K,
                fp16_cutoff_ties=ties, fp8_cutoff_ties=ties8,
                fp16_gap=gap, fp8_gap=gap8,
                max_score_change=max(abs(a-b) for a,b in zip(before, after)))


def check():
    if not __debug__:
        raise RuntimeError("run without -O to retain assertions")
    assert [decode(c) for c in (0, 1, 8, 56, 120, 126)] == [0, 2**-9, 2**-6, 1, 256, 448]
    assert all(encode(decode(c)) == c for c in range(256) if c & 127 != 127)
    assert math.isnan(decode(127)) and math.isnan(decode(255))
    assert [encode(x) for x in (2**-10, 3*2**-10, 1.0625, 1.1875, -449)] == [0, 2, 56, 58, 254]
    zero = pack_row([0.]*D)
    assert zero == (bytes(D), F32.pack(1.0)) and not any(restore(zero))
    assert top([0.]*4096)[0] == list(range(K))
    for x in (math.inf, -math.inf, math.nan):
        try:
            encode(x)
        except ValueError:
            continue
        raise AssertionError("nonfinite value accepted")


if __name__ == "__main__":
    check()
    results = [run(c) for c in ("mixed", "tied", "near_cutoff", "tied_different_scales")]
    print(json.dumps(dict(synthetic=True, keys=2*K, top=K, results=results), indent=2))
