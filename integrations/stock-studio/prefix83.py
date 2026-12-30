"""Measure accepted speculative prefixes on the existing G81 trace.

A verified prefix is not an output count. Corrections can be deferred, a
grammar can leave a row unresolved, and stop tokens are not HTTP output.
"""
import re

TIMES = ("round_us", "draft_us", "wait_us", "verify_us")
KEY = re.compile(r"((tree|mtp|guided|lookup)_r([1-8])_d([0-7])_m([012]))_"
                 r"(greedy|guided|coupled|none|linear)_p([0-7])_a([0-7])")


def _parse(key):
    """Same physical constraints for native markers and saved histograms."""
    m = KEY.fullmatch(key) if type(key) is str else None
    if not m:
        return None
    shape, source, width, depth, mode, route, p, a = m.groups()
    width, depth, mode, p, a = map(int, (width, depth, mode, p, a))
    # Gufo 4da5cd87 PrepareProposalVerification prepends the current token.
    # Nano single_pass keeps all inputs. Tree modes add an alternate fourth row.
    if (a > p or p != (2 if mode else width - 1)
            or mode and (source != "tree" or width != 4 or depth < 2)
            or (source == "tree") == (route == "linear")):
        return None
    if source == "tree":
        # GuidedForced can supply additional tokens or the whole chain.
        if (route == "none") != (depth == 0) or (route in ("greedy", "coupled") and p > depth):
            return None
    elif source == "mtp":
        if p > depth:
            return None
    elif depth:  # lookup and fully forced linear proposals bypass MTP
        return None
    return shape, route, p, a


def observe(chat, shape, v, host):
    """Fixed axes only. Never retain token IDs, logits, sequence order or strings from the prompt."""
    path = ("linear" if not shape.startswith("tree_") else
            "none" if not v["depth"] else "greedy" if host["greedy81"] else
            "guided" if host["guided81"] else "coupled")
    key = f"{shape}_{path}_p{v['proposed']}_a{v['accepted']}"
    if _parse(key) is None:
        raise ValueError("invalid prefix shape")
    cell = chat.setdefault("prefix83", {}).setdefault(key, {})
    for k in ("rounds", *TIMES):
        cell[k] = cell.get(k, 0) + (1 if k == "rounds" else v[k])
        if cell[k] >= 2**64:
            raise ValueError("prefix overflow")
    cell["max_round_us"] = max(cell.get("max_round_us", 0), v["round_us"])


def rebuild(row):
    """Reconcile every shape and route against the original process observations.

    Keep the raw sums in the request only. Summaries use weighted totals and
    charge even completely rejected rounds. No extrapolation to unseen widths.
    """
    hist = row.get("prefix83")
    if not isinstance(hist, dict) or not hist:
        return None
    costs = row.get("verify_costs")
    if not isinstance(costs, dict):
        return None
    shapes, report = {}, {}
    for key, cell in hist.items():
        match = _parse(key)
        if not match or not isinstance(cell, dict) or set(cell) != {"rounds", *TIMES, "max_round_us"}:
            return None
        shape, route, p, a = match
        if shape not in costs or any(type(n) is not int or not 0 <= n < 2**64 for n in cell.values()):
            return None
        n, us, peak = cell["rounds"], cell["round_us"], cell["max_round_us"]
        if (not n or not peak <= us <= n*peak or cell["wait_us"] > cell["draft_us"]
                or cell["draft_us"] + cell["verify_us"] > us):
            return None
        total = shapes.setdefault(shape, {})
        for k, value in dict(rounds=n, proposed=n*p, accepted=n*a,
                             proposing_rounds=n if p else 0, proposing_us=us if p else 0,
                             greedy81=n if route == "greedy" else 0, guided81=n if route == "guided" else 0,
                             **{k:cell[k] for k in TIMES}).items():
            total[k] = total.get(k, 0) + value
        total["max_round_us"] = max(total.get("max_round_us", 0), peak)
        bucket = report.setdefault(key.rsplit("_a", 1)[0], dict(
            rounds=0, accepted=0, round_us=0, zero_accept_us=0, complete_rounds=0,
            at_least=[0]*p))
        bucket["rounds"] += n
        bucket["round_us"] += us
        bucket["accepted"] += a*n
        if p and not a:
            bucket["zero_accept_us"] += us
        if p and a == p:
            bucket["complete_rounds"] += n
        for i in range(a):
            bucket["at_least"][i] += n
    if shapes.keys() != costs.keys():
        return None
    for key, total in shapes.items():
        recorded = costs[key]
        if not isinstance(recorded, dict):
            return None
        for field, value in total.items():
            actual = recorded.get(field, 0 if field.startswith("proposing_") else None)
            if type(actual) is not int or actual != value or actual >= 2**64:
                return None
    for bucket in report.values():
        a = bucket["accepted"]
        bucket["us_per_accepted_draft"] = round(bucket["round_us"]/a, 3) if a else None
    return report


def required(run):
    return run.get("generation") in (82, 83) or (run.get("generation") == 81
            and run.get("adapter_revision") not in (None, "G81", "G81R1"))


def consistent(run):
    for row in run["requests"]:
        if "prefix83" in row:
            if rebuild(row) is None:
                return False
        elif required(run) and row.get("verify_costs"):
            return False
    return True
