"""Small fixed-domain histograms for the actual single-session path.

Wall times include submitted GPU work and CPU waits. A wall-time observation
is neither a GPU counter nor a counterfactual estimate of another depth.
"""
import re

import prefix83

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


# G81 stores bounded counts per existing source/width/depth/branch bucket.
# There is no per-token state, token ID, text or logit in this report.
HOST81 = ("probe81", "skip81", "greedy81", "guided81", "possible81")


def _read81(f, counters, source, depth):
    if counters.get("generation") not in (81, 82, 83, 84, 85, 86, 87, 88):
        if any(k in f for k in ("fast81", *HOST81)):
            raise ValueError("wrong engine generation")
        return None
    fast, probe, skip, greedy, guided, possible = (_number(f, k) for k in ("fast81", *HOST81))
    if (fast > 1 or probe > fast or skip > fast or greedy + guided > 1
            or (greedy or guided or skip) and (source != "tree" or depth == 0)
            or possible > greedy * min(2, max(0, depth - 1))
            or counters.get("fast81", fast) != fast):
        raise ValueError("host verification")
    return dict(fast81=fast, probe81=probe, skip81=skip, greedy81=greedy, guided81=guided, possible81=possible)


def handoff81(row):
    """Rebuild counters from measured groups. Missing evidence is never a zero."""
    try:
        return _validated_handoff81(row)
    except (AttributeError, TypeError, ValueError, KeyError, OverflowError):
        return None


def no_drafts81(row, mode):
    """A follow-up can have no proposals. Require explicit HTTP/log zeroes.

    Non-proposing passes may still have cost markers. Validate their structure
    but do not grant them a matched profile without independent coverage.
    """
    try:
        if (type(mode) is not int or mode not in (0, 1)
                or type(row.get("generated_tokens")) is not int or row["generated_tokens"] <= 0
                or any(type(row.get(k)) is not int or row[k] != 0
                       for k in ("draft_rounds", "draft_proposed", "draft_accepted"))
                or "draft_sources" in row):
            return False
        return ("verify_costs" not in row
                or _validated_handoff81(row, empty=True)["mode"] == mode)
    except (AttributeError, TypeError, ValueError, KeyError, OverflowError):
        return False


def run_consistent81(run):
    """Reconstruct the native process histograms, including interrupted work.

    The cancellation may discard HTTP tokens. The markers themselves are
    accumulated in both scopes by record() before the disconnect.
    """
    try:
        if not prefix83.consistent(run):
            return False
        rows, mode = run["requests"], run["fast81"]
        if type(mode) is not int or mode not in (0, 1):
            return False
        # nano_mtp is emitted only on the first dispatch of each path in
        # this process. A repeated marker cannot be another request's first.
        seen = []
        for row in rows:
            if "mtp_first_dispatch" in row:
                first = row["mtp_first_dispatch"]
                if not isinstance(first, list) or not first:
                    return False
                seen.extend(first)
        if (not seen or seen != run["mtp_sources"] or len(set(seen)) != len(seen)
                or not set(seen) <= {"top", "lanes"}):
            return False
        for key in ("generated_tokens", "draft_rounds", "draft_proposed"):
            if (type(run[key]) is not int or any(type(r[key]) is not int or r[key] < 0 for r in rows)
                    or run[key] != sum(r[key] for r in rows)):
                return False
        for name in ("verify_costs", "draft_sources"):
            merged = {}
            for row in rows:
                for shape, cell in row.get(name, {}).items():
                    total = merged.setdefault(shape, {})
                    for key, n in cell.items():
                        if type(n) is not int or not 0 <= n < 2**64:
                            return False
                        if key == "fast81":
                            if mode != n:
                                return False
                            total[key] = mode
                        elif key == "max_round_us":
                            total[key] = max(total.get(key, 0), n)
                        else:
                            total[key] = total.get(key, 0) + n
            if (not merged or merged != run[name] or
                    any(type(n) is not int or not 0 <= n < 2**64
                        for cell in run[name].values() for n in cell.values())):
                return False
        return True
    except (AttributeError, TypeError, KeyError):
        return False


def _validated_handoff81(row, *, empty=False):
    costs = row.get("verify_costs")
    if not isinstance(costs, dict) or not costs or (not empty and not _coverage(row, costs)):
        return None
    if any(type(row.get("draft_" + k)) is not int for k in ("rounds", "proposed", "accepted")):
        return None
    if any(type(d.get(k)) is not int for d in row.get("draft_sources", {}).values()
           for k in ("rounds", "proposed", "accepted", "us")):
        return None
    for source, d in row.get("draft_sources", {}).items():
        if (type(d.get("expanded")) is not int
                or not 0 <= d["expanded"] <= (d["rounds"] if source == "lookup" else 0)):
            return None
    out = dict(rounds=0, head_calls=0, greedy_rounds=0, greedy_calls=0,
               guided_rounds=0, guided_calls=0, coupled_rounds=0, coupled_calls=0,
               skipped_syncs=0, probes=0, eligible_handoffs=0)
    for key, v in costs.items():
        match = re.fullmatch(r"(tree|mtp|guided|lookup)_r([1-8])_d([0-7])_m([0-2])", key)
        if not match or not isinstance(v, dict):
            return None
        source, width, depth, branch = match.groups()
        depth = int(depth)
        fields = [v.get(k) for k in ("rounds", "fast81", *HOST81)]
        if any(type(n) is not int or not 0 <= n < 2**64 for n in fields):
            return None
        rounds, mode, probe, skip, greedy, guided, possible = fields
        for name in ("accepted", "proposed", "direct", "inline_ids", "max_round_us", *TIMES,
                     "proposing_rounds", "proposing_us"):
            val = v.get(name, 0) if name.startswith("proposing_") else v.get(name)
            if type(val) is not int or not 0 <= val < 2**64:
                return None
        proposing = v.get("proposing_rounds", 0)
        if (not rounds or mode > 1 or proposing > rounds or (empty and proposing)
                or not v["max_round_us"] <= v["round_us"] <= rounds * v["max_round_us"]
                or (proposing == rounds and v.get("proposing_us") != v["round_us"])
                or (not proposing and v.get("proposing_us", 0) != 0)
                or not proposing <= v["proposed"] <= 7 * proposing or v["accepted"] > v["proposed"]
                or v.get("proposing_us", 0) > v["round_us"]
                or v["wait_us"] > v["draft_us"] or v["draft_us"] + v["verify_us"] > v["round_us"]
                or v["inline_ids"] > rounds or v["direct"] > depth * rounds
                or source == "tree" and (v["direct"] or v["proposed"] != rounds * (2 if int(branch) else int(width)-1))
                or mode != out.setdefault("mode", mode)
                or probe > rounds*mode or skip > rounds*mode or greedy + guided > rounds
                or (greedy or guided or skip) and (source != "tree" or not depth)
                or possible > greedy * min(2, max(0, depth-1))
                or branch != "0" and (source != "tree" or width != "4" or depth < 2)):
            return None
        out["rounds"] += rounds
        out["head_calls"] += depth * rounds
        out["greedy_rounds"] += greedy
        out["greedy_calls"] += depth * greedy
        out["guided_rounds"] += guided
        out["guided_calls"] += depth * guided
        if source == "tree" and depth:
            out["coupled_rounds"] += rounds-greedy-guided
            out["coupled_calls"] += depth*(rounds-greedy-guided)
        out["skipped_syncs"] += skip
        out["probes"] += probe
        out["eligible_handoffs"] += possible
    if any(n >= 2**64 for n in out.values()):
        return None
    out["eligible_pct_of_greedy_calls"] = (
        round(out["eligible_handoffs"] * 100 / out["greedy_calls"], 3) if out["greedy_calls"] else None)
    return out


def time_budget81(row, http, mode):
    """Same-work break-even on the verified cold image request only.

    Tree waits include GPU execution. Summing them gives a deliberately
    optimistic comparison, never a forecast of the price of synchronization.
    """
    import agent73
    import long73
    obs = handoff81(row)
    if (obs is None or obs["mode"] != mode or type(mode) is not int or mode != 1
            or not isinstance(http, dict) or row.get("prefill_tokens") != long73.TARGET
            or type(row.get("generated_tokens")) is not int or not 64 < row["generated_tokens"] <= agent73.LIMITS[0]):
        return None
    for phase, tokens in (("prefill", "prefill_tokens"), ("decode", "generated_tokens")):
        ms, tps = http.get(phase + "_ms"), http.get(phase + "_tps")
        if (any(type(x) not in (float, int) or not 0 < x <= 1e15 for x in (ms, tps))
                or type(row.get(tokens)) is not int or type(http.get(tokens)) is not int or http[tokens] != row[tokens]
                or abs(ms - row[tokens]*1000/tps) > .000501):
            return None
    waits = sum(g["wait_us"] for k, g in row["verify_costs"].items() if k.startswith("tree_"))
    # Cost79::Us truncates once per round, not once per histogram.
    # HTTP milliseconds are rounded to the closest microsecond.
    tree_rounds = sum(g["rounds"] for k, g in row["verify_costs"].items() if k.startswith("tree_"))
    n = obs["eligible_handoffs"]
    # Count only adjacent heads, never a transition across two verification
    # rounds. This includes constrained or data-dependent positions. It is
    # a structural ceiling, not evidence that a device may skip the host.
    inner = {route: obs[route+"_calls"] - obs[route+"_rounds"]
             for route in ("guided", "coupled", "greedy")}
    result = dict(inner_transitions_upper_bound=inner,
                  eligible_handoffs=n, handoff_scope="greedy_only" if obs["greedy_calls"] else "no_greedy_calls",
                  greedy_calls=obs["greedy_calls"],
                  guided_calls=obs["guided_calls"], coupled_calls=obs["coupled_calls"],
                  skipped_syncs=obs["skipped_syncs"], tree_wait_including_gpu_us=waits,
                  prefill_ms=http["prefill_ms"], decode_ms=http["decode_ms"], targets={})
    for pp, tg in ((2500, 100), (3000, 130)):
        need = max(0., http["decode_ms"] - 1000*row["generated_tokens"]/tg)
        result["targets"][f"{pp}_{tg}"] = dict(
            prefill_ms_to_save=round(max(0., http["prefill_ms"] - 1000*row["prefill_tokens"]/pp), 3),
            decode_ms_to_save=round(need, 3),
            required_us_per_handoff_if_only_change=round(1000*need/n, 2) if n else None,
            required_us_if_every_guided_transition_saved=(
                round(1000*need/inner["guided"], 2) if inner["guided"] else None),
            exceeds_all_recorded_tree_wait=need*1000 > waits + tree_rounds + .501)
    return result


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
        host = _read81(f, counters, source, v["depth"])
        # Depth counts actual head calls. Proposal length can be shortened by
        # the planner and is not a substitute for the target dispatch width.
        key = f"{source}_r{v['rows']}_d{v['depth']}_m{v['mode']}"
        if host is not None:
            prefix83.observe(chat, key, v, host)
        for scope in (chat, counters):
            group = scope.setdefault("verify_costs", {}).setdefault(key, {})
            if host is not None:
                scope["fast81"] = group["fast81"] = host["fast81"]
                for field in HOST81:
                    group[field] = group.get(field, 0) + host[field]
                    if group[field] >= 2**64:
                        raise ValueError
            for field in ("proposed", "accepted", *TIMES, "direct", "inline_ids", "rounds"):
                total = group.get(field, 0) + (1 if field == "rounds" else v[field])
                if total >= 2**64:
                    raise ValueError
                group[field] = total
            if v["proposed"]:
                group["proposing_rounds"] = group.get("proposing_rounds", 0) + 1
                group["proposing_us"] = group.get("proposing_us", 0) + v["round_us"]
            group["max_round_us"] = max(v["round_us"], group.get("max_round_us", 0))
        if host is not None and v["proposed"]:
            return source, v["proposed"], v["accepted"], v["round_us"]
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


def _planner(costs, nbase, anchor):
    """Match VerifyPlanner's axes for this request, without retuning it.

    A row is not a draft call. The planner can stop early, truncate a
    chain, or retain an alternative as its fourth row. A host wait is
    already included in draft_us. These are observed single-pass costs,
    not GPU idle times or predictions of other policies.
    """
    sources, verify = {}, {}
    total = {field: 0 for field in TIMES}
    calls = 0
    for key, cell in costs.items():
        source, rows, depth, mode = key.split("_")
        bucket = sources.setdefault(source, {})
        for field in ("rounds", "proposed", "accepted", *TIMES):
            bucket[field] = bucket.get(field, 0) + cell[field]
        for field in TIMES:
            total[field] += cell[field]
        if source != "tree":
            continue
        width = int(rows[1:])
        calls += int(depth[1:]) * cell["rounds"]
        name = f"linear_{width}" if mode == "m0" else "branch_" + mode[1:]
        shape = verify.setdefault(name, dict(rounds=0, verify_us=0,
            reference_factor=PASS_COST[width-1] if mode == "m0" else TREE_COST))
        shape["rounds"] += cell["rounds"]
        shape["verify_us"] += cell["verify_us"]
    for shape in verify.values():
        mean = shape["verify_us"] / shape["rounds"]
        shape.update(mean_us=round(mean, 3), observed_factor=round(mean/anchor, 6) if anchor else None)
    tree = sources.get("tree", {})
    draft = tree["draft_us"]/calls if calls else None
    return dict(scope="matched_single_pass_host", by_source=sources, verify=verify,
                reference_rounds=nbase, reference_mean_us=round(anchor, 3) if nbase else None,
                tree_draft_calls=calls, tree_wait_us=tree.get("wait_us"),
                tree_draft_mean_us=round(draft, 3) if calls else None, reference_draft_factor=.04,
                tree_draft_factor=round(draft/anchor, 6) if calls and anchor else None,
                other_us=total["round_us"]-total["draft_us"]-total["verify_us"],
                **{"total_"+field: value for field, value in total.items()})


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
        prefixes = None
        if (status == "matched" and report.get("generation") in (81, 82, 83, 84, 85, 86, 87, 88)
                and ("prefix83" in row or prefix83.required(report))):
            prefixes = prefix83.rebuild(row)
            if prefixes is None:
                status = "partial"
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
        if status == "matched" and report.get("generation") in (80, 81, 82, 83, 84, 85, 86, 87, 88):
            out[-1]["planner80"] = _planner(costs, nbase, anchor)
            if report.get("generation") in (81, 82, 83, 84, 85, 86, 87, 88):
                out[-1]["host81"] = handoff81(row)
                if prefixes is not None and out[-1]["host81"] is not None:
                    out[-1]["prefix83"] = prefixes
    return out
