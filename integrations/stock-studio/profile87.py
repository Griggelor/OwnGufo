"""Aggregate fixed native counters only. Device and host intervals overlap."""
import re

MODES = ("profile", "dense", "head", "mtp", "lookup", "combined")
STEP = ("proposals accepted calls rows p_milli offered kept candidates winner compact full "
        "round_us draft_us target_us trunk_us head_us picker_us list_us draw_us wait_saved").split()
LOOKUP = "match available requested ran_mtp proposed accepted emitted us trained".split()
EVENTS = {"nano_step87", "nano_lookup87", "nano_head87", "nano_direct87"}


def flags(mode, *, profile):
    if mode not in MODES:
        raise ValueError("Invalid G87 mode")
    env = {"OWNGUFO_PROFILE87": "1", "OWNGUFO_TRACE73": "1"} if profile else {}
    if mode != "profile":
        for key in (("head", "mtp", "lookup") if mode == "combined" else (mode,)):
            env[f"OWNGUFO_{key.upper()}87"] = "1"
    return env


def add(row, **values):
    for k, v in values.items():
        row[k] = row.get(k, 0) + v


def require(ok):
    if not ok:
        raise ValueError("marker")


def numbers(pairs, names):
    require([k for k, _ in pairs] == names)
    require(all(re.fullmatch(r"-1|[0-9]{1,12}", v) for _, v in pairs))
    result = {k:int(v) for k, v in pairs}
    require(all(v >= 0 or k in ("p_milli", "trunk_us", "head_us", "target_us") for k, v in result.items()))
    return result


def observe(pairs, result):
    if not any(k == "event" and v in EVENTS for k, v in pairs):
        return False
    try:
        # Some server logs have a timestamp or pid before the event.
        pos = next(i for i, (k, _) in enumerate(pairs) if k == "event")
        fields = pairs[pos:]
        name = fields[0][1]
        if name == "nano_direct87":
            reason = fields[1][1]
            require(len(fields) == 2 and fields[1][0] == "reason" and
                    reason in ("disabled", "budget", "guided", "context"))
            add(result.setdefault("direct", {}), **{reason:1})
        elif name == "nano_head87":
            require("head_submission" not in result)
            require(fields[1:] in ([("rows","3"), ("tokens","3"), ("exact","1"), ("stage","submitted")],
                                   [("rows","3"), ("tokens","4"), ("exact","0"), ("stage","submitted")]))
            result["head_submission"] = int(fields[2][1])
        elif name == "nano_lookup87":
            require(fields[1] in (("active","0"), ("active","1")) and fields[2][0] == "action")
            active, action = int(fields[1][1]), fields[2][1]
            require(action in ("base", "copy", "mtp"))
            v = numbers(fields[3:], LOOKUP)
            require(8 <= v["match"] <= 32 and v["ran_mtp"] <= 1 and v["trained"] <= 1 and v["accepted"] <= v["proposed"] <= 7
                    and v["emitted"] <= 8 and 0 <= v["requested"] <= v["available"] <= 7)
            eligible = active and 8 <= v["match"] < 16 and v["available"] >= 3
            require(bool(eligible) == (action != "base") and (not v["trained"] or
                    (eligible and v["us"] and v["emitted"] and v["ran_mtp"] == int(action == "mtp")
                     and (action == "mtp" or 0 < v["proposed"] <= v["requested"]))))
            require(action == "base" or (action == "mtp") == (v["requested"] == 0))
            require(result.setdefault("lookup_active", active) == active)
            band = "08_11" if v["match"] < 12 else "12_15" if v["match"] < 16 else "16_32"
            key = f'{band}_{action}_{v["requested"]}'
            add(result.setdefault("lookup", {}).setdefault(key, {}), rounds=1,
                **{k:v[k] for k in LOOKUP[3:]})
        elif name == "nano_step87":
            source, cause = fields[1][1], fields[2][1]
            require(fields[1][0] == "source" and source in ("lookup","mtp","guided","tree","direct"))
            require(fields[2][0] == "cause" and cause in ("none","planner","budget","invalid","state","worth","draft"))
            v = numbers(fields[3:], STEP)
            n, rows = v["proposals"], v["rows"]
            require(v["accepted"] <= n <= 7 and rows <= 8 and v["calls"] <= 7 and v["p_milli"] <= 1000)
            require(v["kept"] <= v["offered"] <= 1 and v["wait_saved"] <= 1 and
                    v["compact"] <= v["winner"] <= 1 and v["compact"] + v["full"] <= 1)
            require(not v["offered"] or (v["calls"] > 0 and cause == "worth"))
            require(not v["kept"] or (n and 200 <= v["p_milli"] <= 300))
            require(not v["winner"] or (not n and rows == 1 and v["candidates"]))
            require(not v["wait_saved"] or v["calls"] > 0)
            require((v["trunk_us"] >= 0) == (v["head_us"] >= 0))
            require((v["target_us"] >= 0) == bool(rows))
            values = {k:w for k, w in v.items() if w >= 0 and k != "p_milli"}
            values.update(steps=1, rounds=int(n > 0), timed=int(v["head_us"] >= 0), targets=int(rows > 0))
            add(result.setdefault("total", {}), **values)
            add(result.setdefault("by_rows", {}).setdefault(f"{source}_{rows}", {}), **values)
            if not n:
                add(result.setdefault("no_proposal", {}).setdefault(cause, {}), **values)
            if not n and v["calls"]:
                add(result.setdefault("paid_without_proposal", {}), **values)
            if v["offered"] and cause != "invalid" and v["p_milli"] >= 0:
                band = str(v["p_milli"] // 50 * 50)
                add(result.setdefault("offered_per_mille", {}).setdefault(band, {}), steps=1,
                    kept=v["kept"], accepted=v["accepted"], round_us=v["round_us"])
        else:
            raise ValueError("event")
    except (ValueError, IndexError, StopIteration):
        result["invalid"] = True
    return True


def activity(paths):
    t = paths["total"]
    return dict(compact=t["compact"], full=t["full"], wait_saved=t["wait_saved"],
                three_row_submitted=paths.get("head_submission"), mtp_kept=t["kept"],
                lookup_trained=sum(a["trained"] for a in paths.get("lookup", {}).values()),
                timed=t["timed"], targets=t["targets"])


def check(report, mode):
    errors = set()
    paths = report.get("native87", {})
    t = paths.get("total")
    if mode not in MODES or paths.get("invalid") or not t or len(report.get("requests", ())) != 1:
        return {"profile87_missing"}
    row = report["requests"][0]
    if (t["rounds"], t["proposals"], t["accepted"]) != tuple(
            row.get("draft_" + k, 0) for k in ("rounds", "proposed", "accepted")):
        errors.add("profile87_counts")
    if not t["timed"] or t["timed"] != t["targets"] or t["targets"] != t["steps"]:
        errors.add("profile87_timing")
    if (("head_submission" in paths and paths["head_submission"] != (3 if mode in ("head", "combined") else 4))
            or (mode not in ("mtp", "combined") and t["kept"])
            or ("lookup_active" in paths and paths["lookup_active"] != int(mode in ("lookup", "combined")))
            or (mode == "dense" and t["winner"])):
        errors.add("profile87_mode")
    return errors


def insights(paths, row):
    """Report observed costs. No subtraction across overlapping host and GPU intervals."""
    t = paths["total"]
    out = activity(paths)
    zero = paths.get("paid_without_proposal", {})
    out.update(steps=t["steps"], proposals=t["proposals"], accepted=t["accepted"],
               no_proposal=t["steps"]-t["rounds"], paid_zero=zero.get("steps",0),
               paid_zero_draft_us=zero.get("draft_us",0), paid_zero_round_us=zero.get("round_us",0),
               mtp_calls=t["calls"], generated=row.get("generated_tokens"),
               decode_tps=row.get("decode_tps"), decode_ms=row.get("decode_ms"),
               direct=sum(paths.get("direct",{}).values()))
    out["mean_device_us"] = {
        name:dict(samples=v["timed"], trunk=round(v["trunk_us"]/v["timed"],2),
                  head=round(v["head_us"]/v["timed"],2))
        for name,v in paths["by_rows"].items() if v["timed"]}
    out["lookup_us_per_emitted"] = {
        name:round(v["us"]/v["emitted"],2)
        for name,v in paths.get("lookup",{}).items() if v["emitted"] and v["us"]}
    return out


def same_work(reference, current):
    """Compare measured shapes alone, without claiming hidden-token parity."""
    keys = ("prompt_tokens","prefill_tokens","cached_tokens","generated_tokens","draft_accepted",
            "draft_proposed","draft_rounds","finish","cache")
    def fingerprint(report):
        row, = report["requests"]
        paths = report["native87"]
        totals = tuple(row.get(k) for k in keys)
        groups = {name:tuple(v[k] for k in ("steps","rounds","calls","proposals","accepted"))
                  for name, v in paths["by_rows"].items()}
        return totals, groups, paths.get("direct", {})
    a,b = fingerprint(reference),fingerprint(current)
    return None if None in (*a[0],*b[0]) else a == b
