"""G82R2 single-session lab. No model or HIP required."""
from pathlib import Path
import hashlib
import re
import subprocess
import tempfile
import sys

HERE = Path(__file__).resolve().parent
raw = (HERE / "gufo.inc").read_text()
if hashlib.sha256(raw.encode()).hexdigest() != "1564fa6c786ee4addb81a956edd6662a9dc82b38d7aeabc6ccf86acb82152913":
    raise ValueError("Gufo excerpt drift")
code = (HERE / "harness.cpp.in").read_text()
for key, snippet in re.findall(r"// BEGIN (\w+)\n(.*?)// END \1", raw, re.S):
    code = code.replace("INSERT_" + key, snippet)
flags = []
if len(sys.argv)>2:
    raise SystemExit("check.py [Crucible checkout]")
if len(sys.argv)==2:
    folder = Path(sys.argv[1]).resolve() / "engine/model/muse_glimmer"
    for filename, digest in {
        "geometry.h": "3c04592bbfacc16592420c1e0370dbe53f5f1b02eaf194fadbd145e0b8f21a45",
        "verify_plan.h": "ae647ff77246ae9a899885c633382da1b0f9f185674c1c8fb3f3a4858e01ccce",
    }.items():
        source = (folder / filename).read_text().rstrip() + "\n"
        if hashlib.sha256(source.encode()).hexdigest() != digest:
            raise ValueError(f"{filename} drift")
    flags = ["-DCRUCIBLE_CASE", "-I", str(folder)]
else:
    print("Crucible C++ comparison NOT_RUN (supply optional checkout)")
with tempfile.TemporaryDirectory(dir=HERE) as tmp:
    path = Path(tmp) / "probe"
    subprocess.run(["g++", *flags, "-x", "c++", "-std=c++20", "-fsanitize=undefined",
                    "-fno-sanitize-recover=all", "-", "-o", str(path)],
                   input=code, text=True, check=True, timeout=30)
    rows = subprocess.check_output([str(path)], timeout=15, text=True).splitlines()
print("Gufo decisions:", len(rows))

def oracle(sampled, ctx, mask, n):
    # All gains in integer units. Compare total prefix survival with
    # (verify[1+j]-verify[1])/(18.9/2), using 204800 ticks per ms.
    priors = (140, 490, 995) if sampled else (100, 530, 995)
    delta_tenths = (0, 19, 37, 54, 73, 91, 106, 127)
    unit = 1000**7
    survive, total, best, chosen = unit, 0, 0, 0
    for j in range(1, n+1):
        mask, digit = divmod(mask, 3)
        survive = survive * priors[digit] // 1000
        total += survive
        cost = delta_tenths[j] * 20480 + j * min(262144, ctx)
        score = total * 1935360 - cost * unit
        if score > best:
            best, chosen = score, j
        elif sampled:
            break
    return chosen


seen = set()
hist = {}
changes = {}
for row in rows:
    sampled, ctx, mask, width, early = map(int, row.split())
    key = sampled, ctx, mask
    if key in seen or not 0 <= mask < 2187 or width != oracle(*key, 7) or early != oracle(*key, 3):
        raise ValueError(f"Unmatched {row} vs {oracle(*key,7)}, {oracle(*key,3)}")
    seen.add(key)
    hist.setdefault((sampled, ctx), [0]*8)[width] += 1
    if early != min(width, 3):
        changes.setdefault((sampled, ctx), []).append((mask,width,early))
contexts = (0,8192,123644,262144,262145)
if len(seen)!=21870 or set(hist)!={(s,c) for s in (0,1) for c in contexts}:
    raise ValueError("coverage")
for key, counts in hist.items():
    if sum(counts)!=2187 or not all(counts) or changes.get(key):
        raise ValueError(f"unexpected grid {key}")
    print("sampled=%d context=%d" % key, "widths=0..7", counts, "over3=", sum(counts[4:]))
