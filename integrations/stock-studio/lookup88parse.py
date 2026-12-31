"""Receive a single, fixed-schema G88 lookup event. Never export log text."""
import re

EVENT = "event=nano_lookup88"
FIELDS = (
    "active searched match available gap region sites groups lead recent branch capped "
    "leader_tested leader_ok trial via_mtp ran_mtp copied proposed accepted emitted stop "
    "first_reject opened bonus overlap tested difference remaining search_ns survey_ns us trained"
).split()
FLAGS = "active searched capped trial via_mtp ran_mtp copied stop overlap trained".split()
ROW = re.compile(EVENT + "".join(" " + key + r"=(0|[1-9][0-9]{0,14})" for key in FIELDS))


def require(valid):
    if not valid:
        raise ValueError("invalid nano_lookup88 event")


def parse(line: str):
    marker = re.search(r"(?<!\S)event=nano_lookup88(?=\s|$)", line)
    if not marker:
        return None
    prefix = line[:marker.start()]
    require("event=" not in prefix and "\n" not in prefix and "\r" not in prefix)
    row = ROW.fullmatch(line[marker.start():].rstrip("\r\n"))
    require(row is not None)
    v = dict(zip(FIELDS, map(int, row.groups())))
    require(all(v[k] <= 1 for k in FLAGS))
    match, avail = v["match"], v["available"]
    accepted, proposed = v["accepted"], v["proposed"]
    require(accepted <= proposed <= 7 and 1 <= v["emitted"] <= 8)
    require(v["searched"] or (v["overlap"] and not match and not v["search_ns"]))
    if match:
        require(8 <= match <= 32 and 1 <= avail <= 15 and
                1 <= v["gap"] <= 4 and 1 <= v["region"] <= 4)
        require(v["gap"] == 1 or avail == 15)
        require(1 <= v["groups"] <= v["sites"] <= 32 and
                1 <= v["recent"] <= v["lead"] <= v["sites"])
        require(v["recent"] + (v["groups"] - 1) * v["lead"] >= v["sites"] >=
                v["lead"] + v["groups"] - 1)
        if v["recent"] < v["lead"]:
            require(v["sites"] >= v["lead"] + v["recent"] + v["groups"] - 2)
        require(not v["capped"] or v["sites"] == 32)
        require(v["branch"] <= 7 and (v["groups"] > 1 or
                (v["recent"] == v["lead"] and not v["branch"])))
        require(v["leader_ok"] <= v["leader_tested"] <= min(7, v["emitted"]) and
                v["leader_tested"] - v["leader_ok"] <= 1)
        require(v["emitted"] == accepted + 1)
    else:
        require(not any(v[k] for k in "available gap region sites groups lead recent branch capped "
                        "leader_tested leader_ok copied trial survey_ns".split()))
    if v["copied"]:
        require(not v["ran_mtp"] and proposed <= avail)
    if v["active"] and match:
        require(bool(v["copied"]) != bool(v["via_mtp"]))
    if v["trial"]:
        require(v["active"] and 12 <= match <= 15 and avail >= 3)
        require(v["via_mtp"] != v["copied"])
    require(v["via_mtp"] <= v["trial"])
    require(v["trained"] == int(bool(v["trial"] and v["us"] and not v["stop"] and
            (v["ran_mtp"] if v["via_mtp"] else proposed == 3))))
    reject = v["copied"] and accepted < proposed and not v["stop"]
    require(v["first_reject"] == (accepted + 1 if reject else 0))
    require(v["bonus"] <= 2 and bool(v["opened"]) == bool(v["bonus"]))
    if v["overlap"]:
        require(not v["opened"] and v["difference"] <= v["tested"] <= v["emitted"])
        require(not v["difference"] or v["difference"] == v["tested"])
        require(v["remaining"] + v["tested"] <= 8)
        if v["remaining"]:
            require(not (v["difference"] or v["stop"]) and v["tested"] == v["emitted"])
    else:
        require(not (v["tested"] or v["difference"]) and v["remaining"] == v["opened"])
        if v["opened"]:
            require(v["copied"] and accepted == 7 and not v["stop"] and
                    v["opened"] == avail - 7)
    return v


def _sum(dest, **values):
    for key, value in values.items():
        dest[key] = dest.get(key, 0) + value


def _count(dest, key, value):
    values = dest.setdefault(key, {})
    name = str(value)
    values[name] = values.get(name, 0) + 1


def add(result: dict, v: dict):
    """Accumulate validated events in stream order, with a separate dict per run."""
    _sum(result, events=1, active=v["active"], searched=v["searched"],
         hits=int(bool(v["match"])), trials=v["trial"], via_mtp=v["via_mtp"],
         dispatched=v["via_mtp"] * v["ran_mtp"],
         trained=v["trained"], ran_mtp=v["ran_mtp"], search_ns=v["search_ns"],
         survey_ns=v["survey_ns"])
    match = v["match"]
    if match:
        name = "08_11" if match < 12 else "12_15" if match < 16 else "16_32"
        band = result.setdefault("bands", {}).setdefault(name, {})
        _sum(band, hits=1, sites=v["sites"], groups=v["groups"], capped=v["capped"],
             competing=int(v["groups"] > 1), leader_differs=int(v["lead"] > v["recent"]),
             leader_tested=v["leader_tested"], leader_ok=v["leader_ok"])
        for field in ("match", "available", "gap", "region", "branch"):
            _count(band, field, v[field])
        arm = "copy" if v["copied"] else "mtp" if v["ran_mtp"] else "fallback"
        stats = band.setdefault("arms", {}).setdefault(arm, {})
        _sum(stats, steps=1, us=v["us"], emitted=v["emitted"], proposed=v["proposed"],
             accepted=v["accepted"], stopped=v["stop"], trained=v["trained"])
        _count(stats, "width", v["proposed"])
        if v["copied"]:
            if v["first_reject"]:
                _count(stats, "first_reject", v["first_reject"])
            for i in range(1, v["proposed"] + 1):
                ok = int(i <= v["accepted"])
                rejected = int(i == v["first_reject"])
                _sum(stats.setdefault("depth", {}).setdefault(str(i), {}),
                     proposed=1, reached=ok + rejected, accepted=ok, rejected=rejected)
    shadow = result.setdefault("shadow", {})
    if not v["overlap"]:
        # An unfinished observation (reset, budget, cancellation) is censored.
        if shadow.pop("pending", 0):
            _sum(shadow, censored=1)
        if v["opened"]:
            _sum(shadow, windows=1, bonus_match=int(v["bonus"] == 1),
                 bonus_diff=int(v["bonus"] == 2))
            _count(shadow, "available", v["opened"])
            shadow["pending"] = v["opened"]
            shadow["next"] = 8
        else:
            shadow.pop("next", None)
        return
    pending = shadow.pop("pending", 0)
    position = shadow.pop("next", 8)
    tested = v["tested"]
    _sum(shadow, follow_steps=1, follow_us=v["us"], tested=tested,
         matched=tested - int(bool(v["difference"])),
         suppressed=int(v["copied"] and v["accepted"] == 7 and v["available"] > 7))
    if not pending or pending < tested or (v["remaining"] and pending != tested + v["remaining"]):
        _sum(shadow, broken=1)
    elif v["difference"]:
        _count(shadow, "first_difference", position + v["difference"] - 1)
    elif v["remaining"]:
        shadow["pending"] = v["remaining"]
        shadow["next"] = position + tested
    elif tested == pending:
        _sum(shadow, complete=1)
    else:
        _sum(shadow, censored=1, stop=v["stop"])
