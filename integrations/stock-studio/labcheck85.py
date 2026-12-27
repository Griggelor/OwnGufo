"""Accept only a complete dense ABCCBA operator run on gfx1151."""
import re

SOURCE = "7df00525779db597bf345d562f7ac79e4c6b6e42"
EXE_SHA = "d150ccff1ca43dd385fef5de591132af74af802b543aca6e279ae64073158880"
CASES = ((49152, 1, 6091), (129967, 33, 542168), (129536, 64, 1025133))
END = "PASS held85 mode=gfx1151 rows=98 ids=200704"


def require(ok):
    if not ok:
        raise ValueError("invalid held85 transcript")


def parse(data, host=False):
    require(type(data) is bytes and 0 < len(data) <= 8192)
    lines = data.decode("ascii").replace("\r\n", "\n").split("\n")
    if host:
        require(lines == ["HELD85 READY", ""])
        return {}
    require(len(lines) == 20 and lines[-2:] == [END, ""])
    cases = []
    for i, (pos, rows, candidates) in enumerate(CASES):
        times = {arm: [] for arm in "ABC"}
        for j, arm in enumerate("ABCCBA", 6*i):
            prefix = f"CASE pos={pos} rows={rows} arm={arm} candidates={candidates} us="
            require(lines[j].startswith(prefix))
            us = lines[j][len(prefix):]
            require(re.fullmatch(r"(?:0|[1-9][0-9]{0,8})[.][0-9]{3}", us)
                    and 0 < float(us) <= 180_000_000)
            times[arm].append(float(us))
        held = times["C"]
        cases.append(dict(pos=pos, rows=rows, candidates=candidates, baseline_us=times["A"],
                          reuse_us=times["B"], held_us=held,
                          change_vs_baseline_pct=round(100*(sum(held)/sum(times["A"])-1), 3),
                          change_vs_reuse_pct=round(100*(sum(held)/sum(times["B"])-1), 3),
                          shorter_in_both_pairs=all(c < min(a,b) for a,b,c in zip(*times.values()))))
    return dict(arch="gfx1151", wave=32, checked_ids_per_arm=200704, cases=cases)
