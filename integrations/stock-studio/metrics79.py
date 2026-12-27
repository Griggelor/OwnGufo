"""Small fixed-domain histograms for the actual single-session path.

Wall times include submitted GPU work and CPU waits. A wall-time observation
is neither a GPU counter nor a counterfactual estimate of another depth.
"""
import re

# 4da5cd87, nemochonk_coupled.cpp, VerifyPlanner::Choose (single session).
# A branch plan has its own cost. The multi-session batch table is unrelated.
PASS_COST = (1.0, 1.118, 1.235, 1.335, 1.481, 1.568, 1.675, 1.758)
TREE_COST = 1.353

SOURCES = ("tree", "mtp", "guided", "lookup")
FIELDS = ("proposed", "accepted", "rows", "depth", "draft_us", "wait_us", "verify_us",
          "round_us", "mode", "direct", "inline_ids")
TIMES = ("draft_us", "wait_us", "verify_us", "round_us")


def _number(f, key):
    raw = f.get(key, "")
    if not re.fullmatch(r"[0-9]{1,16}", raw):
        raise ValueError(key)
    return int(raw)


def record(event, f, chat, counters, failed):
    if event == "nano_index79":
        try:
            tile, rows = (_number(f, k) for k in ("tile", "rows"))
            mode = f.get("mode")
            key = f"{mode}_{tile}"
            if (mode not in ("dense", "filtered") or f.get("stage") != "submitted" or
                    not 1 <= rows <= 8 or tile != (2 if rows <= 2 else 4 if rows <= 4 else 8)
                    or (mode == "filtered" and rows < 3)
                    or key in counters.get("index_first_dispatch", {})):
                raise ValueError
            for scope in (chat, counters):
                scope.setdefault("index_first_dispatch", {})[key] = rows
        except ValueError:
            failed.add("index_marker")
        return
    try:
        v = {k: _number(f, k) for k in FIELDS}
        source = f.get("source")
        if (source not in SOURCES or not 1 <= v["rows"] <= 8 or v["mode"] > 2
                or v["inline_ids"] > 1 or v["direct"] > v["depth"] or v["depth"] > 7
                or v["accepted"] > v["proposed"] or v["proposed"] > 7
                or v["wait_us"] > v["draft_us"]
                or v["draft_us"] + v["verify_us"] > v["round_us"]
                or v["mode"] and (source != "tree" or v["rows"] != 4 or v["depth"] < 2)
                or source == "tree" and (v["direct"] or
                    v["proposed"] != (2 if v["mode"] else v["rows"] - 1))):
            raise ValueError
        # Depth counts actual head calls. Proposal length can be shortened by
        # the planner and is not a substitute for the target dispatch width.
        key = f"{source}_r{v['rows']}_d{v['depth']}_m{v['mode']}"
        for scope in (chat, counters):
            group = scope.setdefault("verify_costs", {}).setdefault(key, {})
            for field in ("proposed", "accepted", *TIMES, "direct", "inline_ids", "rounds"):
                total = group.get(field, 0) + (1 if field == "rounds" else v[field])
                if total >= 2**64:
                    raise ValueError
                group[field] = total
            if v["proposed"]:
                group["proposing_rounds"] = group.get("proposing_rounds", 0) + 1
                group["proposing_us"] = group.get("proposing_us", 0) + v["round_us"]
            group["max_round_us"] = max(v["round_us"], group.get("max_round_us", 0))
    except ValueError:
        failed.add("verify_cost_marker")


def _coverage(row, costs):
    """Match only proposing passes to the independent HTTP and G73 counters."""
    if not costs:
        return False
    totals = {}
    for key, v in costs.items():
        if not v["proposed"]:
            continue
        source = key.split("_", 1)[0]
        bucket = totals.setdefault(source, {})
        for name, field in (("rounds", "proposing_rounds"), ("us", "proposing_us"),
                            ("accepted", "accepted"), ("proposed", "proposed")):
            bucket[name] = bucket.get(name, 0) + v[field]
    legacy = row.get("draft_sources", {})
    return (bool(totals) and set(totals) == set(legacy)
            and all(legacy[k].get(f) == val for k, v in totals.items() for f, val in v.items())
            and all(row.get("draft_" + k) == sum(v[k] for v in totals.values())
                    for k in ("rounds", "proposed", "accepted")))


def summarize(report):
    """Compare observed shapes per request. No inferred output or GPU times.

    Retain the dimensions even when a run cannot be compared. A reference is
    reported for a matched tree group only. Use measured one-row work from
    this same request as denominator if it exists. Never impute missing widths.
    """
    out = []
    for i, row in enumerate(report["requests"]):
        cells = {}
        costs = row.get("verify_costs", {})
        good = report.get("verdict") == "pass" and row.get("finish") != "cancelled"
        status = ("absent" if not costs else "excluded" if not good else
                  "matched" if _coverage(row, costs) else "partial")
        base = [v for k, v in costs.items() if k.startswith("tree_r1_") and k.endswith("_m0")]
        nbase = sum(v["rounds"] for v in base)
        anchor = sum(v["verify_us"] for v in base) / nbase if nbase else None
        for key, v in costs.items():
            rounds, elapsed = v["rounds"], v["round_us"]
            mean = v["verify_us"] / rounds
            cells[key] = dict(rounds=rounds, verify_mean_us=round(mean, 2),
                              round_mean_us=round(elapsed/rounds, 2),
                              draft_mean_us=round(v["draft_us"]/rounds, 2),
                              wait_pct=round(100*v["wait_us"]/elapsed, 3) if elapsed else None,
                              accepted_per_round=round(v["accepted"]/rounds, 4),
                              inline_rounds=v["inline_ids"], direct_inputs=v["direct"])
            if status == "matched" and key.startswith("tree_"):
                _, rows, _, mode = key.split("_")
                cells[key].update(reference_factor=PASS_COST[int(rows[1:])-1] if mode=="m0" else TREE_COST,
                                  observed_factor=round(mean/anchor, 4) if anchor else None,
                                  reference_rounds=nbase)
        out.append(dict(request=i, prompt=row.get("prompt_tokens"), fresh=row.get("prefill_tokens"),
                        status=status, cells=cells))
    return out
