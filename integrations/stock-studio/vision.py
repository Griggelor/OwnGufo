"""Peek at a single GGUF attention tensor before starting the expensive loader."""
from pathlib import Path
import struct

BF16 = 30
F16 = 1
PROJECTOR = "mmproj-BF16.gguf"
MAX_HEADER = 16 * 1024 * 1024
WIDTH = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 1, 10: 8, 11: 8, 12: 8}


def attention_type(path: Path, nano: bool) -> int:
    """Bound all reads to the GGUF directory. Gufo still validates all tensors."""
    target = b"v.blk.0.attn_q.weight" if nano else b"v.blk.0.attn_qkv.weight"
    expected = (2048, 2048) if nano else (1152, 3456)
    size = path.stat().st_size
    limit = min(MAX_HEADER, size)
    error = "Invalid GGUF projector header or attention shape in " + path.name
    with path.open("rb") as f:
        def read(n):
            if n > limit - f.tell():
                raise ValueError(error)
            data = f.read(n)
            if len(data) != n:
                raise ValueError(error)
            return data

        def number(n=4):
            return int.from_bytes(read(n), "little")

        def skip(n):
            if n > limit - f.tell():
                raise ValueError(error)
            f.seek(n, 1)

        def skip_values(kind, count):
            if kind in WIDTH:
                skip(count * WIDTH[kind])
            elif kind == 8 and count <= 65536:
                for _ in range(count):
                    skip(number(8))
            else:
                raise ValueError(error)

        if read(4) != b"GGUF" or number() not in (2, 3):
            raise ValueError(error)
        tensors, fields = number(8), number(8)
        if not 1 <= tensors <= 65536 or fields > 65536:
            raise ValueError(error)
        for _ in range(fields):
            skip(number(8))
            kind = number()
            if kind == 9:
                skip_values(number(), number(8))
            else:
                skip_values(kind, 1)
        result = None
        for _ in range(tensors):
            length = number(8)
            if length > 1024:
                raise ValueError(error)
            name = read(length)
            rank = number()
            if not 1 <= rank <= 4:
                raise ValueError(error)
            dims = struct.unpack("<" + "Q" * rank, read(rank * 8))
            dtype, offset = number(), number(8)
            if name == target:
                if result is not None or dims != expected:
                    raise ValueError(error)
                result = dtype, offset
        if result is None or f.tell() + result[1] + expected[0] * expected[1] * 2 > size:
            raise ValueError(error)
        return result[0]


def choose_projector(supplied, dirs, nano, studio):
    def canonical():
        found = {p.resolve(): p for p in (d / PROJECTOR for d in dirs) if p.is_file()}
        if len(found) > 1:
            raise ValueError("Ambiguous vision projector. Keep a single matching " + PROJECTOR + " in this model folder.")
        if not found:
            raise ValueError("Missing vision projector. Place the matching " + PROJECTOR +
                             " beside the model splits or in the model repository root. Renaming F16 cannot convert it.")
        return next(iter(found.values()))

    candidate = supplied if supplied is not None else canonical()
    dtype = attention_type(candidate, nano)
    replaced = False
    # Studio does not tag the origin of --mmproj. Restrict substitution to
    # the standard local F16 sidecar. Respect custom paths and direct mode.
    if (studio and dtype == F16 and candidate.name.casefold() == "mmproj-f16.gguf"
            and candidate.parent in dirs):
        candidate = canonical()
        dtype = attention_type(candidate, nano)
        replaced = True
    if dtype != BF16:
        actual = "F16" if dtype == F16 else f"GGML type {dtype}"
        raise ValueError(f"{candidate.name} has {actual} vision attention. Gufo needs {PROJECTOR} from this model.")
    return candidate, replaced
