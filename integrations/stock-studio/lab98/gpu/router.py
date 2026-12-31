"""K09 independent CPU reference for a 12-bit BF16 router experiment.

Each wire group holds eight 12-bit fields in exactly 12 bytes. The escape marker
has a 4-bit exponent delta of 15, with the original 16-bit word in a separate
slot table. Weights enter as raw binary32 words to retain signed zero. This is
a feasibility and rejection oracle only. It never writes model buffers.
"""
from pathlib import Path
import struct
import subprocess


def pack(words):
    if len(words) != 3072 or any(w & 65535 or not 0 <= w < 1 << 32 for w in words):
        return None
    top = max(w >> 23 & 255 for w in words)
    if top >= 254:
        return None
    body = bytearray()
    far = {}
    for i, original in enumerate(words):
        if i % 8 == 0:
            group = 0
        delta = top - (original >> 23 & 255)
        if delta >= 15:
            if len(far) == 128:
                return None
            far[i] = original >> 16
            value = 15 << 8
        else:
            value = (original >> 16 & 127) | (original >> 31 << 7) | delta << 8
        group |= value << (12 * (i % 8))
        if i % 8 == 7:
            body.extend(group.to_bytes(12, "little"))
    return top, bytes(body), far


def unpack(payload):
    top, body, far = payload
    if len(body) != 4608 or not 0 <= top < 254 or len(far) > 128:
        raise ValueError("invalid router header")
    out = []
    remaining = dict(far)
    for i in range(0, len(body), 12):
        group = int.from_bytes(body[i:i+12], "little")
        for j in range(8):
            field = group >> (12*j) & 4095
            delta = field >> 8
            if delta == 15:
                original = remaining.pop(len(out), None)
                if (field & 255 or original is None or not 0 <= original < 65536
                        or top - (original >> 7 & 255) < 15):
                    raise ValueError("invalid router escape")
                out.append(original << 16)
            elif delta <= top:
                out.append((field & 128) << 24 | (top - delta) << 23 | (field & 127) << 16)
            else:
                raise ValueError("invalid router exponent")
    if remaining or max(w >> 23 & 255 for w in out) != top:
        raise ValueError("inconsistent router payload")
    return out


def validate(root: Path):
    # Recompile the actual G83 LoadOnce type gate including its ordinary fallback.
    header = root / "src/models/nemochonk_nano/hip/nemochonk_load_once.hpp"
    code = header.read_text(encoding="utf-8").replace("#pragma once", "").replace(
        "#include <hip/hip_runtime.h>", "#define __device__\n#define __forceinline__ inline")
    check = "sizeof(T) == 4 || sizeof(T) == 8 || sizeof(T) == 16"
    assert code.count(check) == 1
    code = code.replace(check, check + ', "K09 LoadOnce width rejected"')
    for n in (1, 2, 3, 4):
        probe = code + "\nstruct V { unsigned words[" + str(n) + "]; };\n" + (
            "V test(V v) { return gufo::models::nemochonk::hipk::LoadOnce(&v); }\n")
        result = subprocess.run(["g++", "-std=c++20", "-x", "c++", "-fsyntax-only", "-"],
                                input=probe, text=True, capture_output=True, timeout=30)
        assert bool(result.returncode) == (n == 3), result.stderr
        if n == 3:
            assert "K09 LoadOnce width rejected" in result.stderr, result.stderr

    # The scale made from exponent 254-top vanishes at top=254.
    def scale(top):
        return struct.unpack("<f", struct.pack("<I", (254-top) << 23))[0]
    assert scale(254) == 0 and scale(253) > 0
    for top in (253, 254, 255):
        words = [top << 23] * 3071 + [127 << 23]
        encoded = pack(words)
        if top >= 254:
            assert encoded is None
        else:
            assert unpack(encoded) == words
    for n in (127, 128, 129):
        words = [135 << 23] * (3072-n) + [100 << 23] * n
        encoded = pack(words)
        if n == 129:
            assert encoded is None
        else:
            assert len(encoded[2]) == n and unpack(encoded) == words
    # Cover every finite BF16 bit pattern with a supported top exponent,
    # including both signs of zero and subnormals, with no lossy conversion.
    for first in range(0, 254, 12):
        words = [((s << 15) | (min(exponent, 253) << 7) | m) << 16
                 for exponent in range(first, first+12) for s in (0, 1) for m in range(128)]
        assert unpack(pack(words)) == words
    assert pack([0] * 3071 + [0x3f800001]) is None
    words = [127 << 23] * 3071 + [0]
    top, body, far = pack(words)
    for bad in ((top, body[:-1], far), (top, body, {}), (top, body, {0: 0}), (254, body, far)):
        try:
            unpack(bad)
        except ValueError:
            continue
        raise AssertionError("corrupt router payload accepted")
    print("K09 host: 65024 BF16 bit patterns, 127/128/129 escapes, 12-byte LoadOnce rejected")


if __name__ == "__main__":
    import sys
    validate(Path(sys.argv[1]))
