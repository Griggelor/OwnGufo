"""Parse one closed, single-slot G88 MTP event without retaining the source log."""
import re

EVENT = "event=nano_mtp88"
MODES = ("observe", "worth", "next1", "next2", "next3")
HEADER = "limit attempts calls proposed accepted emitted eos observer_ns".split()
FIELDS = ("original choice valid estimate reach target overlap adjusted mass "
          "generated repeated prompt_best changed").split()
MESSAGE = re.compile(
    EVENT + r" mode=(observe|worth|next[123]) stop=(invalid|worth|next|fixed|limit|budget|context|state|abort)"
    + "".join(" " + key + r"=(0|[1-9][0-9]{0,14})" for key in HEADER)
    + r" rows=([-a-z0-9,|]{1,1535})"
)
NUMBER = re.compile("-1|0|[1-9][0-9]{0,6}")


def require(ok):
    if not ok:
        raise ValueError("invalid nano_mtp88 event")


def _row(raw, depth, mode):
    parts = raw.split(",")
    require(len(parts) == len(FIELDS))
    r = dict(zip(FIELDS, parts))
    for k in FIELDS:
        if k not in ("choice", "target"):
            require(NUMBER.fullmatch(r[k]))
            r[k] = int(r[k])
    choice, target = r["choice"], r["target"]
    require(choice in ("draw", "legacy", "retain", "discard", "invalid"))
    require(target in ("unreached", "full", "invalid", "badp", "badq", "base", "paired"))
    require(r["original"] in (0, 1) and r["valid"] in (0, 1))
    require(r["original"] or (mode.startswith("next") and depth > 1))
    require(0 <= r["reach"] <= 1000000 and r["estimate"] <= 1000000)
    require(r["prompt_best"] in (-1, 0, 1))
    if choice == "invalid":
        require(not r["valid"] and r["estimate"] == -1)
    if r["valid"]:
        require(r["estimate"] >= 0)
    else:
        require(r["prompt_best"] == -1 and target in ("unreached", "full", "invalid"))
    if target == "invalid":
        require(not r["valid"])
    if choice == "retain":
        require(depth > 1 and mode == "worth" and r["valid"])
    if choice == "legacy":
        require(depth == 1 and 200000 <= r["estimate"] <= 300000)
    if r["valid"]:
        # Products of two quantities independently rounded to ppm.
        p = r["estimate"] * r["reach"]
        if choice == "draw":
            require(p >= 299998000000)
        elif choice == "retain":
            require(199998000000 <= p <= 300002000000)
        elif choice == "discard":
            require(p <= (200002000000 if mode == "worth" and depth > 1 else 300002000000))
    if target in ("base", "paired", "badq"):
        require(0 <= r["overlap"] <= r["mass"] <= 1000000)
    else:
        require(r["overlap"] == r["mass"] == -1)
    if target == "paired":
        require(0 <= r["adjusted"] <= r["mass"] and r["changed"] in (0, 1))
        require(0 <= r["generated"] <= 32 and 0 <= r["repeated"] < depth)
    else:
        require(r["adjusted"] == r["changed"] == r["generated"] == r["repeated"] == -1)
    r["depth"] = depth
    return r


def parse(line: str):
    marker = re.search(r"(?<!\S)event=nano_mtp88(?=\s|$)", line)
    if not marker:
        return None
    prefix = line[:marker.start()]
    require("event=" not in prefix and "\r" not in prefix and "\n" not in prefix)
    match = MESSAGE.fullmatch(line[marker.start():].rstrip("\r\n"))
    require(match)
    mode, stop, *values, encoded = match.groups()
    v = dict(zip(HEADER, map(int, values)), mode=mode, stop=stop)
    n, limit, proposed, accepted = (v[k] for k in ("calls", "limit", "proposed", "accepted"))
    require(accepted <= proposed <= n <= limit <= 7 and v["eos"] <= 1)
    parts = [] if encoded == "-" else encoded.split("|")
    require(len(parts) == n)
    rows = v["rows"] = [_row(part, i+1, mode) for i, part in enumerate(parts)]
    aborted = stop == "abort"
    if mode.startswith("next"):
        require(n <= int(mode[-1]))
    if aborted:
        require(not (proposed or accepted or v["emitted"] or v["eos"]))
        require(n <= v["attempts"] <= n+1)
    else:
        extra = stop in ("worth", "invalid")
        require(n == proposed + int(extra) and v["emitted"] == accepted+1)
        require(v["attempts"] == proposed+1 and (not limit) == (stop == "state"))
        if extra:
            require(rows[-1]["choice"] == ("discard" if stop == "worth" else "invalid"))
        elif stop == "next":
            require(0 < n < limit and not mode.startswith("next"))
        elif stop == "fixed":
            require(mode.startswith("next") and n == int(mode[-1]) < limit)
        else:
            require(n == limit and (stop == "limit") == (limit == 7))
    reach = 1000000
    for i, r in enumerate(rows):
        require(abs(r["reach"] - reach) <= 2)
        reach = r["reach"] * r["estimate"] / 1000000
        drawn = r["choice"] in ("draw", "retain", "legacy")
        reached = r["target"] != "unreached"
        if not aborted:
            require(drawn == (i < proposed) and reached == (i <= accepted))
        r["drawn"] = int(drawn)
        r["reached"] = int(reached)
        r["verified"] = int(reached and drawn)
        r["accepted"] = int(i < accepted)
        r["usable"] = int(not aborted and r["overlap"] >= 0 and
                          not (v["eos"] and i == accepted))
    return v


def add(stats, event):
    """Update a JSON-ready aggregate, once per parsed event. No raw row history."""
    def inc(dst, **values):
        for key, value in values.items():
            dst[key] = dst.get(key, 0) + int(value)

    mode = event["mode"]
    require(stats.setdefault("mode", mode) == mode)
    stop = event["stop"]
    inc(stats.setdefault("stops", {}), **{stop: 1})
    if stop == "abort":
        inc(stats, aborted_calls=event["calls"])
        return
    inc(stats, steps=1, **{k: event[k] for k in HEADER if k != "limit"})

    def tally(dest, row):
        usable = row["usable"]
        paired = usable and row["target"] == "paired"
        tested = row["verified"] and not (event["eos"] and row["depth"] == event["accepted"]+1)
        inc(dest, calls=1, **{k: row[k] for k in ("original", "valid", "drawn", "reached",
                                                "verified", "accepted", "usable")},
            tested=tested, paired=paired)
        inc(dest.setdefault("choice", {}), **{row["choice"]: 1})
        inc(dest.setdefault("target", {}), **{row["target"]: 1})
        if tested:
            inc(dest, estimated_ppm=row["estimate"])
        if usable:
            inc(dest, overlap_ppm=row["overlap"], mass_ppm=row["mass"])
        if paired:
            inc(dest, before_ppm=row["overlap"], adjusted_ppm=row["adjusted"],
                changed=row["changed"], generated=row["generated"], repeated=row["repeated"])
            if row["prompt_best"] >= 0:
                inc(dest, prompt_known=1, prompt_best=row["prompt_best"])

    for r in event["rows"]:
        depth = str(r["depth"])
        tally(stats.setdefault("depth", {}).setdefault(depth, {}), r)
        if r["choice"] == "discard":
            key = "first" if depth == "1" else "later"
            tally(stats.setdefault("discarded", {}).setdefault(key, {}), r)
            if mode == "observe" and key == "later" and r["valid"]:
                # Reach and estimate are independently rounded to ppm. Keep
                # a two-ppm ambiguity band including the original float product.
                product = r["reach"]*r["estimate"]
                case = ("above" if product > 200002000000 else
                        "below" if r["estimate"] < 200000 or product < 199998000000 else "boundary")
                band = stats.setdefault("worth89",{}).setdefault(case,{})
                inc(band, calls=1, reached=r["reached"], usable=r["usable"],
                    overlap_ppm=r["overlap"] if r["usable"] else 0)
        if r["valid"]:
            bucket = min(9, r["estimate"] // 100000)
            group = f"d{depth}_p{bucket}"
            tally(stats.setdefault("calibration", {}).setdefault(group, {}), r)
