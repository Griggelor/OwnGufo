"""Model-free A/B. Parse only the complete fixed transcript."""
import re
from statistics import median

SOURCE = "73738165bc9c685e74a066c1a92c5092c374c7bd"
EXE_SHA = "b8fb358fd13518dcc5e18e9ed99cc2207f418e6cd8e5b1576ab8a001173013e2"
CASES = ((2048, 12288, 1), (2048, 11264, 4), (2048, 9216, 8),
         (4096, 2048, 1), (4096, 2048, 2), (4096, 2048, 3))
ORDER = "ABBABAAB"
END = b"END qwen92 gfx1151 wave=32 order=ABBABAAB repeats=32"


def parse(data, host=False):
    if type(data) is not bytes or len(data) > 2048:
        raise ValueError("invalid qwen92 data")
    data = data.replace(b"\r\n", b"\n")
    if host and data == b"QWEN92 READY\n":
        return {}
    lines = data.split(b"\n")
    if host or len(lines) != 8 or lines[-2:] != [END, b""]:
        raise ValueError("invalid qwen92 transcript")
    cases = []
    total = 0
    for (k, rows, t), line in zip(CASES, lines):
        header = f"Q92 k={k} rows={rows} tokens={t} verified=16 ns".encode()
        if not line.startswith(header) or not re.fullmatch(rb"( [1-9][0-9]{0,9}){8}", line[len(header):]):
            raise ValueError("invalid qwen92 shape")
        times = list(map(int, line[len(header):].split()))
        total += sum(times)
        if total > 180_000_000_000:
            raise ValueError("invalid qwen92 duration")
        a, b = ([n for n, mode in zip(times, ORDER) if mode == arm] for arm in "AB")
        cases.append(dict(k=k, rows=rows, tokens=t, verified=16, group_ns=times,
                          register_us=round(median(a)/32000, 4), shared_us=round(median(b)/32000, 4),
                          shared_faster_pairs=sum(y < x for x, y in zip(a, b))))
    return dict(arch="gfx1151", wave=32, cases=cases, order=ORDER, repeats=32, scope="synthetic_q8")
