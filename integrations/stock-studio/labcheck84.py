"""Validate the entire isolated sampled-prefill ABBA transcript before retaining numbers."""
import re

SOURCE = "56aedbb5e376f3a9ae6f046159f2881180f6eda3"
EXE_SHA = "d3978e7e7d1889fc6a646b311a76c4740d4558d54a962aff631c8aa3d24c17fa"
# Endpoint, batch, split capacity, logically reused scores, stored candidates, failed rows.
CASES = ((65536, 512, 4095, 4194304, 4062721, 1),
         (130000, 33, 4095, 253440, 269775, 5),
         (130000, 464, 4518, 3801088, 7687670, 0),
         (130000, 17, 4095, 130560, 285324, 0))
END = "PASS reuse84 mode=gfx1151 rows=1026 failed=6 ids=2088960"


def require(ok):
    if not ok:
        raise ValueError("invalid reuse84 transcript")


def parse(data, host=False):
    require(type(data) is bytes and 0 < len(data) <= 8192)
    lines = data.decode("ascii").replace("\r\n","\n").split("\n")
    if host:
        require(lines == ["REUSE84 READY",""])
        return {}
    require(len(lines) == 18 and lines[-2:] == [END, ""])
    cases=[]
    for i, (end, rows, cap, saved, candidates, failed) in enumerate(CASES):
        a,b=[],[]
        for j, arm in enumerate("ABBA",4*i):
            prefix = (f"CASE end={end} rows={rows} arm={arm} cap={cap} saved={saved if arm=='B' else 0} "
                      f"candidates={candidates} failed={failed} us=")
            require(lines[j].startswith(prefix))
            us = lines[j][len(prefix):]
            require(re.fullmatch(r"(?:0|[1-9][0-9]{0,8})[.][0-9]{3}", us)
                    and 0 < float(us) <= 180_000_000)
            (a if arm == "A" else b).append(float(us))
        cases.append(dict(end=end,rows=rows,cap=cap,logical_scores_reused=saved,
                          stored_candidates=candidates,failed=failed,baseline_us=a,reuse_us=b,
                          change_pct=round(100*(sum(b)/sum(a)-1),3),
                          shorter_in_both_pairs=all(y<x for x,y in zip(a,b))))
    return dict(arch="gfx1151",wave=32,checked_ids=2088960,cases=cases)
