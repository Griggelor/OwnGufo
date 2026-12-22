"""Sparse synthetic GGUF used only by tests. No weights."""
from struct import pack


def write_projector(path, nano=True, dtype=30, shape=None):
    def string(data):
        return pack("<Q", len(data)) + data

    tensor = b"v.blk.0.attn_q.weight" if nano else b"v.blk.0.attn_qkv.weight"
    shape = shape or ((2048, 2048) if nano else (1152, 3456))
    with path.open("wb") as f:
        f.write(b"GGUF" + pack("<IQQ", 3, 1, 3))
        f.write(string(b"general.architecture") + pack("<I", 8) + string(b"clip"))
        f.write(string(b"labels") + pack("<IIQ", 9, 8, 2) + string(b"a") + string(b"b"))
        f.write(string(b"layers") + pack("<IIQII", 9, 4, 2, 0, 1))
        f.write(string(tensor) + pack("<IQQIQ", 2, *shape, dtype, 0))
        f.truncate(((f.tell() + 31) // 32) * 32 + shape[0] * shape[1] * 2)
