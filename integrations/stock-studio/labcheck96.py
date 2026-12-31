"""One complete Q8 projection comparison, never a model throughput estimate."""
import json
import math
from statistics import median

SOURCE = "8641519927431ff9b8fb4bfceed3f4ff855105be"
EXE_SHA = "3482efc190dba2b4d9094914df8f4b0078fda40e53a1d0ad33f292e27b34227f"
FIELDS = dict(marker="OWNGUFO_HEAD96_GFX1151_ABBA_V1", arch="gfx1151",
              vocab=262144, k=3072, rows=3, block=256, rounds=5, warmup=4,
              checked=786432, mismatches=0, mutation=True)


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("duplicate key")
    return dict(pairs)


def parse(data, host=False):
    if type(data) is not bytes or not 1 <= len(data) <= 2048:
        raise ValueError("invalid input")
    data = data.replace(b"\r\n", b"\n")
    if host and data == b"HEAD96 READY\n":
        return {}
    if host or not data.endswith(b"}\n") or not data.startswith(b"{") or data.count(b"\n") != 1:
        raise ValueError("invalid frame")
    obj = json.loads(data.decode("ascii"), object_pairs_hook=unique)
    if set(obj) != {*FIELDS, "a_ms", "b_ms"} or any(
            type(obj[k]) is not type(v) or obj[k] != v for k,v in FIELDS.items()):
        raise ValueError("invalid evidence")
    a,b = obj["a_ms"], obj["b_ms"]
    if any(type(xs) is not list or len(xs) != 10 or
           not all(type(v) in (int,float) and 0 < v < 10000 and math.isfinite(v) for v in xs)
           for xs in (a,b)):
        raise ValueError("invalid timings")
    return dict(obj, scope="synthetic_q8_head", padded_ms=median(a), three_ms=median(b),
                shorter_pairs=sum(three < padded for padded,three in zip(a,b)))
