"""CPU-only sensitivity probe. No model, indexer, device, timing or acceptance simulation."""
import math
import random
import struct

BLOCK = 128
SIGNS = random.Random(8300).choices((-1, 1), k=BLOCK)
HALF = struct.Struct("<e")


def half(value):
    return HALF.unpack(HALF.pack(value))[0]


def check(condition, name):
    if not condition:
        raise AssertionError(name)


def hadamard(values, signed=False, inverse=False):
    """Orthogonal 128-point blocks. Inverse of H D is D H."""
    check(len(values) in (128, 256), "head width")
    out = []
    for pos in range(0, len(values), BLOCK):
        a = list(values[pos:pos + BLOCK])
        if signed and not inverse:
            a = [v * s for v, s in zip(a, SIGNS, strict=True)]
        step = 1
        while step < BLOCK:
            for i in range(0, BLOCK, 2 * step):
                for j in range(i, i + step):
                    a[j], a[j + step] = a[j] + a[j + step], a[j] - a[j + step]
            step *= 2
        if signed and inverse:
            a = [v * s for v, s in zip(a, SIGNS, strict=True)]
        out.extend(v / math.sqrt(BLOCK) for v in a)
    return out


def requantize(values, affine=False):
    """Simulated storage round-trip with FP16 metadata and wide decoding arithmetic."""
    check(len(values) in (128, 256) and all(map(math.isfinite, values)), "invalid row")
    out = []
    size = 64 if affine else BLOCK
    lo, hi = (0, 255) if affine else (-127, 127)
    for i in range(0, len(values), size):
        a = values[i:i + size]
        bias = half(min(a)) if affine else 0
        span = max(a) - min(a) if affine else max(map(abs, a))
        scale = half(span / hi)
        check(scale > 0 or span == 0, "scale underflow")
        for v in a:
            code = max(lo, min(hi, round((v - bias) / scale))) if scale else 0
            out.append(code * scale + bias)
    return out


def attend(query, keys, values):
    scores = [math.fsum(a * b for a, b in zip(query, k, strict=True)) /
              math.sqrt(len(query)) for k in keys]
    peak = max(scores)
    weights = [math.exp(s - peak) for s in scores]
    total = math.fsum(weights)
    return [math.fsum(w * v for w, v in zip(weights, column, strict=True)) / total
            for column in zip(*values, strict=True)]


def squared(row):
    return math.fsum(v * v for v in row)


def error(a, b):
    return squared([x - y for x, y in zip(a, b, strict=True)])


def probe(shape):
    rng = random.Random(8317)

    def row():
        a = [half(rng.uniform(-1, 1)) for _ in range(256)]
        if shape == "outlier":
            a[0], a[128] = rng.choice((-12, 12)), rng.choice((-12, 12))
        if shape == "offset":
            a = [half(v * 0.125 + 2.0) for v in a]
        return a

    # Same 32 keys, values and 16 queries across treatments. No causal prefix simulation.
    keys, values = [row() for _ in range(32)], [row() for _ in range(32)]
    queries = [row() for _ in range(16)]
    baseline = [attend(q, keys, values) for q in queries]
    for mode in ("affine64", "H128", "signed-H128", "H128-Q8"):
        affine, signed = mode == "affine64", mode == "signed-H128"

        def rotate(x, inverse=False):
            return x if affine else hadamard(x, signed, inverse)

        k = [requantize(rotate(x), affine) for x in keys]
        v = [requantize(rotate(x), affine) for x in values]
        results = []
        for q in queries:
            rq = rotate(q)
            if mode == "H128-Q8":
                rq = requantize(rq)
            results.append(rotate(attend(rq, k, v), inverse=True))
        delta = math.fsum(error(a, b) for a, b in zip(baseline, results, strict=True))
        relative = math.sqrt(delta / math.fsum(map(squared, baseline)))
        check(math.isfinite(relative) and relative > 0, "missing distortion")
        print(f"{shape:9} {mode:12} relative_attention_L2={relative:.8f}")


def main():
    # Raw K and V only. Each 256-wide head has two separately scaled subblocks.
    for name, layers, heads, saved in (("nano+mtp", 9, 1, 567),
                                       ("qwen4-trunk", 10, 2, 1260),
                                       ("qwen4+mtp", 11, 2, 1386)):
        blocks = layers * heads * 2 * (256 // BLOCK)
        sizes = [blocks * b * 131072 // (1 << 20) for b in (256, 136, 130)]
        check(sizes[0] - sizes[2] == saved, "KV geometry")
        print(name, "MiB FP16/affine64/H128", *sizes)
    for signed in (False, True):
        x = [half(math.sin(i)) for i in range(256)]
        r = hadamard(x, signed)
        check(error(x, hadamard(r, signed, inverse=True)) < 1e-24, "inverse")
        check(abs(squared(r) - squared(x)) < 1e-12, "energy")
        # Independent Sylvester matrix for one block, no butterfly operations.
        ref = [math.fsum((-v if (i & j).bit_count() % 2 else v) *
                         (SIGNS[j] if signed else 1) for j, v in enumerate(x[:BLOCK])) /
               math.sqrt(BLOCK) for i in range(BLOCK)]
        check(error(ref, r[:BLOCK]) < 1e-24, "matrix reference")
        y = x[::-1]
        z = attend(x, [x, y], [y, x])
        rotated = attend(r, [r, hadamard(y, signed)], [hadamard(y, signed), r])
        check(error(z, hadamard(rotated, signed, inverse=True)) < 1e-24, "attention")
        if signed:
            check(error(x, hadamard(r, signed)) > 1, "wrong sign order undetected")
    for affine in (False, True):
        check(requantize([0.] * 128, affine) == [0.] * 128, "zero")
        for bad in ([math.nan] * 128, [math.inf] * 128, [1.] * 129, [0., 2**-24] * 64):
            try:
                requantize(bad, affine)
            except AssertionError:
                continue
            raise AssertionError("invalid input or zero scale accepted")
    # Two distinct keys are indistinguishable after H128 quantization.
    a = [1.] + [0.] * 255
    b = a.copy()
    b[1] = 2 ** -13
    check(half(b[1]) > a[1] and requantize(hadamard(a)) == requantize(hadamard(b)),
          "strict score order collapse")
    print("PASS matrix, inverse, energy, attention, sign order, zero, invalid inputs, score tie")
    for shape in ("uniform", "outlier", "offset"):
        probe(shape)


if __name__ == "__main__":
    main()
