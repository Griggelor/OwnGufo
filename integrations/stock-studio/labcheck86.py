"""Accept only a complete Nano ABCCBA operator run on gfx1151."""
import re

SOURCE = "318eceeae92f4c088dacd44ab75cbd87f75d36bd"
EXE_SHA = "e9623ef810c4a61b5da6cf3b5b84099ea75cd66b34e17b0b036c6a5e9ffd9df3"
# Each layout misses once by construction. The dense query defeats all three.
CASES = ((1031,(1000,1031,1031)), (8064,(8064,4096,8064)),
         (12255,(12255,12255,8256)), (12255,(215596,215596,215596)))
END = "PASS short86 mode=gfx1151 vocab=262144 dim=3072 reference_ids=24576"


def require(ok):
    if not ok:
        raise ValueError("invalid short86 transcript")


def parse(data, host=False):
    require(type(data) is bytes and 0 < len(data) <= 8192)
    lines = data.decode("ascii").replace("\r\n", "\n").split("\n")
    if host:
        require(lines == ["SHORT86 READY", ""])
        return {}
    require(len(lines) == 26 and lines[-2:] == [END, ""])
    cases = []
    for i, (full, picks) in enumerate(CASES):
        times = {arm: [] for arm in "ABC"}
        for j, arm in enumerate("ABCCBA", 6*i):
            prefix = f"CASE p={i} arm={arm} full={full} draft={picks[ord(arm)-65]} us="
            require(lines[j].startswith(prefix))
            us = lines[j][len(prefix):]
            require(re.fullmatch(r"(?:0|[1-9][0-9]{0,8})[.][0-9]{3}", us)
                    and 0 < float(us) <= 180_000_000)
            times[arm].append(float(us))
        a,b,c = times.values()
        cases.append(dict(query=i, full=full, picks=dict(zip("ABC",picks)),
                          ordered_us=a, interleaved_us=b, skew_us=c,
                          interleaved_vs_ordered_pct=round(100*(sum(b)/sum(a)-1),3),
                          skew_vs_ordered_pct=round(100*(sum(c)/sum(a)-1),3),
                          skew_vs_interleaved_pct=round(100*(sum(c)/sum(b)-1),3),
                          interleaved_shorter_in_both_pairs=all(y<x for x,y in zip(a,b)),
                          skew_shorter_in_both_pairs=all(z<min(x,y) for x,y,z in zip(a,b,c))))
    return dict(arch="gfx1151", wave=32, reference_ids=24576, checked_ids=73728,
                timed_ids=49152, cases=cases)
