"""Read-only cache evidence from the three serial G73–G88 long-test requests.

The 130k prefix is a positional reference, not a byte-equality claim about
re-rendered templates. A candidate boundary need not be decodable.
Neither fixture measures retention history or eviction cost.
"""
from long73 import CONTEXT, LIMIT, STEPS, TARGET, BOUNDARY_TARGET


def _count(n):
    return type(n) is int and 0 <= n < 2**64


def budget_key82(run):
    """Match the selected tier to the CLI, host admission and actual backing limit."""
    plan = run.get("cache_budget82")
    capacity = run.get("capacity_plan")
    if not isinstance(plan, dict) or not isinstance(capacity, dict):
        return None
    mib = 1 << 20
    keys = ("requested_mib", "selected_mib", "floor_mib", "startup_mib", "working_mib",
            "plan_bytes", "checkpoint_bytes", "admission_bytes", "host_bytes",
            "capacity_bytes", "disk_capacity_bytes", "disk_backing_bytes")
    if not all(_count(plan.get(k)) for k in keys) or not _count(capacity.get("host_bytes")):
        return None
    requested, selected = plan["requested_mib"], plan["selected_mib"]
    cap = selected * mib
    too_small = 0 < requested < 44
    reason = "too_small" if too_small else "pressure" if selected < requested else "requested"
    wide = (requested == 4096 and type(run.get("generation")) is int and run["generation"] == 88
            and run.get("profile") == "gufo-nano" and run.get("draft") == "mtp")
    tiers = (0, 512, 1024, 2048, 4096) if wide else (0, 512, 1024, 2048)
    if ((requested > 2048 and not wide) or (too_small and selected != 0)
            or selected not in {min(requested, tier) for tier in tiers}
            or plan["floor_mib"] < 8192 or plan["startup_mib"] != 512 or plan["working_mib"] != 3072
            or plan.get("reason") != reason or plan["disk_capacity_bytes"] or plan["disk_backing_bytes"]
            or plan.get("ram_cache") != ("on" if cap else "off")
            or plan["plan_bytes"] != cap or plan["checkpoint_bytes"] != cap
            or plan["admission_bytes"] != max(1024 * mib, cap)
            or plan["host_bytes"] != capacity["host_bytes"] + plan["admission_bytes"]):
        return None
    # Disabled checkpoints need no backing allocation.
    actual = plan.get("budget_bytes")
    if not cap:
        if "budget_bytes" in plan or "margin_mib" in plan:
            return None
        actual = 0
    elif (not _count(actual) or not 0 < actual <= cap or not _count(plan.get("margin_mib"))
          or plan["margin_mib"] != 512):
        return None
    if plan["capacity_bytes"] != actual:
        return None
    return requested, plan["floor_mib"], cap, actual


def restoration_key(run):
    """After work_observed, compare every turn, including equivalent totals in a different order."""
    return tuple((r["cache_reuse"], r["cached_tokens"], r["prefill_tokens"], r["cache_restore_bytes"],
                  r["generated_tokens"]) for r in run["requests"])


def _time(n):
    return type(n) in (int, float) and 0 <= n <= 1_000_000


def _turn(step, row, turn, limit, empty, *, independent=False, target=TARGET):
    result = dict(step=step, status="incomplete")
    if not isinstance(row, dict) or not isinstance(turn, dict):
        return result
    required = ("step", "cache", "cache_reuse", "cached_tokens", "prefill_tokens", "prompt_tokens")
    if any(key not in row for key in (*required, "generated_tokens")) or any(
            key not in turn for key in ("step", "reuse", "original_prefix_not_reused")):
        return result
    source = row["cache_reuse"]
    cached, fresh, prompt = row["cached_tokens"], row["prefill_tokens"], row["prompt_tokens"]
    cold = step == STEPS[0]
    gap = turn["original_prefix_not_reused"]
    if (row["step"] != step or turn["step"] != step or turn["reuse"] != source
            or not all(_count(n) for n in (cached, fresh, prompt))
            or cached + fresh != prompt
            or (cold and (prompt != target or cached))
            or (independent and (gap is not None or not 0 < prompt <= 8192 or not fresh))
            or (not independent and (not _count(gap) or gap != max(0, target - cached)))
            or (not cold and not independent and not target < prompt <= CONTEXT - limit)
            or not _count(row["generated_tokens"]) or not 0 < row["generated_tokens"] <= limit
            or source not in (("live", "ram") if cached else ("none",))
            or row["cache"] != ("memory" if cached else "miss")
            or row.get("prefill_passes_mismatch") or row.get("usage_mismatch")):
        return dict(step=step, status="inconsistent")
    missing = []
    for key, expected in (("component_selected_tokens", cached), ("component_prefilled_tokens", fresh),
                          ("component_restored_bytes", row.get("cache_restore_bytes")),
                          ("cache_captures", turn.get("captures"))):
        if key == "cache_captures" and "captures" not in turn:
            missing.append("captures")
            continue
        if key == "component_restored_bytes" and "cache_restore_bytes" not in row:
            continue
        if key in row and (not _count(row[key]) or not _count(expected) or row[key] != expected):
            return dict(step=step, status="inconsistent")

    result.update(reuse=source, cached_tokens=cached, prefill_tokens=fresh)
    if not cold and not independent:
        used = min(cached, target)
        result.update(prefix_reused_tokens=used, prefix_reused_pct=round(100*used/target, 5),
                      prefix_prefilled_tokens=target-used, beyond_prefix_cached_tokens=cached-used,
                      beyond_prefix_prefilled_tokens=fresh-(target-used),
                      exceeds_empty_fixture=used > empty if empty is not None else None)

    for key in ("cache_restore_bytes", "cache_restore_ms", "prefill_ms", "ttft_ms"):
        valid = _count if key.endswith("_bytes") else _time
        if key not in row:
            missing.append(key)
        elif not valid(row[key]):
            return dict(step=step, status="inconsistent")
        else:
            result[key] = row[key]
    if (source != "ram" and result.get("cache_restore_bytes")) or (
            not cached and result.get("cache_restore_ms")):
        return dict(step=step, status="inconsistent")
    # Timers may have different scopes and rounding. Do not subtract from
    # TTFT, sum them as disjoint phases or project avoided prefill time.
    restore, prefill = result.get("cache_restore_ms"), result.get("prefill_ms")
    if prefill is not None and 0 < prefill < .001:
        return dict(step=step, status="inconsistent")
    if source == "ram" and restore is not None and prefill:
        result["restore_to_prefill_ratio"] = round(restore / prefill, 5)

    # Gufo component_text_cache.cpp: nearest is the deepest candidate on a
    # miss. Common prefix and nearest are independent observations.
    if not cached:
        reason = row.get("cache_miss_reason")
        if "cache_miss_reason" not in row:
            missing.append("cache_miss_reason")
        elif reason not in ("no_checkpoint", "disabled", "no_compatible_boundary"):
            return dict(step=step, status="inconsistent")
        else:
            result["miss_reason"] = reason
        for key in ("common_prefix_tokens", "nearest_checkpoint_tokens"):
            if key not in row:
                missing.append(key)
            elif not _count(row[key]) or row[key] > prompt:
                return dict(step=step, status="inconsistent")
            else:
                result[key] = row[key]
        if "common_prefix_tokens" in result and "nearest_checkpoint_tokens" in result:
            common, nearest = result["common_prefix_tokens"], result["nearest_checkpoint_tokens"]
            if ((reason == "no_checkpoint" and (common or nearest))
                    or (reason == "no_compatible_boundary" and not (common or nearest))):
                return dict(step=step, status="inconsistent")
            if reason == "no_compatible_boundary":
                result["common_beyond_candidate_tokens"] = max(0, common-nearest)
    elif any(k in row for k in ("cache_miss_reason", "common_prefix_tokens", "nearest_checkpoint_tokens")):
        return dict(step=step, status="inconsistent")
    # These are lookup candidates, not promises of successful restoration.
    depths = {}
    for kind in ("live", "ram"):
        key = f"component_deepest_{kind}_tokens"
        if key in row:
            if not _count(row[key]) or row[key] > prompt:
                return dict(step=step, status="inconsistent")
            depths[kind] = row[key]
    if depths:
        result["candidate_tokens"] = depths
        if max(depths.values()) > cached:
            result["candidate_beyond_selection_tokens"] = max(depths.values()) - cached
    if missing:
        result["missing"] = missing
    else:
        result["status"] = "observed"
    return result


def summarize(report):
    """No mutation or pass/fail decision. Keep complete misses, even on long_reuse failure."""
    out = dict(status="incomplete", eviction_evidence="not_measured", turns=[], followups=None)
    if not isinstance(report, dict) or not isinstance(report.get("long_test"), dict):
        return out
    test = report["long_test"]
    if test.get("boundary79") is True:
        if report.get("generation") not in (79, 80, 81, 82, 83, 84, 85, 86, 87, 88) or test.get("multimodal") or test.get("switch_test"):
            return out
        target = BOUNDARY_TARGET
    else:
        target = TARGET
    rows, turns = report.get("requests"), test.get("turns")
    if not all(isinstance(items, list) and len(items) == len(STEPS) for items in (rows, turns)):
        return out
    if (type(report.get("generation")) is not int or report["generation"] not in (73, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88)
            or test.get("target") != target
            or test.get("answers_verified") != 3):
        return out
    empty = test.get("empty_fixture_tokens")
    if not _count(empty) or not 0 < empty < target:
        empty = None
    limits = (LIMIT,) * len(STEPS)
    if test.get("multimodal") is True:
        import agent73
        limits = agent73.LIMITS
    out["multimodal"] = test.get("multimodal") is True
    data = [_turn(*args, empty, target=target) for args in zip(STEPS, rows, turns, limits)]
    out.update(turns=data, prefix_tokens=target)
    if any(t["status"] == "inconsistent" for t in data):
        out["status"] = "inconsistent"
    elif all(t["status"] == "observed" for t in data) and empty is not None:
        out["status"] = "observed"
    if all("reuse" in t for t in data):
        if empty is not None and "reuse_verified" in test and test["reuse_verified"] is not all(
                t["exceeds_empty_fixture"] for t in data[1:]):
            out["status"] = "inconsistent"
            return out
        # Denominator counts two uses of the same reference positions.
        follow = data[1:]
        reused = sum(t["prefix_reused_tokens"] for t in follow)
        out["followups"] = dict(
            turns_by_source={s: sum(t["reuse"] == s for t in follow) for s in ("live","ram","none")},
            prefix_positions=2*target, prefix_reused_tokens=reused,
            prefix_prefilled_tokens=2*target-reused, prefix_reused_pct=round(100*reused/(2*target), 5),
            prefill_tokens=sum(t["prefill_tokens"] for t in follow))
    return out


def work_observed(summary):
    """Cold work can be known even when the reason for the miss is not.

    result.rs writes all three diagnostics together only for a nonempty
    reason. Preserve the incomplete diagnostic status and never synthesize
    a reason. Require full timing, restore and follow-up evidence.
    """
    if summary["status"] == "observed":
        return True
    turns = summary["turns"]
    return (summary["status"] == "incomplete" and len(turns) == 3
            and turns[0].get("cached_tokens") == 0 and turns[0].get("reuse") == "none"
            and set(turns[0].get("missing", ())) ==
                {"cache_miss_reason", "common_prefix_tokens", "nearest_checkpoint_tokens"}
            and all(t["status"] == "observed" and t.get("exceeds_empty_fixture") is True
                    for t in turns[1:]) and summary["followups"] is not None)


def summarize_switch(report):
    """Report A's return after an unrelated B. The middle turn never earns A credit.

    The empty fixture includes the template, questions and opening register.
    Its total bounds the credit attributable to that material alone. A hit
    below the threshold is inconclusive about reuse of the manifest rows.
    """
    out = dict(status="incomplete", eviction_evidence="not_measured", turns=[],
               followups=None, ram_register_reused=None, empty_fixture_tokens=None)
    if not isinstance(report, dict) or not isinstance(report.get("long_test"), dict):
        return out
    test = report["long_test"]
    rows, turns = report.get("requests"), test.get("turns")
    if not all(isinstance(items, list) and len(items) == len(STEPS) for items in (rows, turns)):
        return out
    if ("generation" not in report or any(k not in test for k in
            ("fixture", "switch_test", "target", "answers_verified"))):
        return out
    if (type(report["generation"]) is not int or report["generation"] not in (73, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88)
            or test["fixture"] != 3 or test["switch_test"] is not True
            or test.get("multimodal", False) is not False or test["target"] != TARGET
            or not _count(test["answers_verified"]) or test["answers_verified"] > 3):
        out["status"] = "inconsistent"
        return out
    if test["answers_verified"] != 3:
        return out
    empty = test.get("empty_fixture_tokens")
    if "empty_fixture_tokens" in test and (not _count(empty) or not 0 < empty < TARGET):
        out["status"] = "inconsistent"
        return out
    if "counts" in test:
        sizes = test["counts"]
        if (not isinstance(sizes, list) or len(sizes) < 2 or not _count(sizes[0])
                or sizes[-1] != TARGET or (empty is not None and sizes[0] != empty)):
            out["status"] = "inconsistent"
            return out
    data = [_turn(step, row, turn, LIMIT, empty, independent=i == 1)
            for i, (step, row, turn) in enumerate(zip(STEPS, rows, turns))]
    out.update(turns=data, prefix_tokens=TARGET, empty_fixture_tokens=empty)
    if any(t["status"] == "inconsistent" for t in data):
        out["status"] = "inconsistent"
        return out
    if not all("reuse" in t for t in data):
        return out

    back = data[2]
    used = back["prefix_reused_tokens"]
    deeper = back["exceeds_empty_fixture"]
    if "reuse_verified" in test and (type(test["reuse_verified"]) is not bool
            or (deeper is not None and test["reuse_verified"] is not deeper)):
        out["status"] = "inconsistent"
        return out
    if empty is not None:
        beyond = max(0, used-empty)
        back.update(empty_fixture_overlap_max_tokens=min(used, empty),
                    prefix_reused_beyond_empty_tokens=beyond,
                    prefix_reused_beyond_empty_pct=round(100*beyond/(TARGET-empty), 5))
        if "reuse_verified" in test:
            out["ram_register_reused"] = back["reuse"] == "ram" and deeper
    out["followups"] = dict(
        turns_by_source={s: int(back["reuse"] == s) for s in ("live", "ram", "none")},
        prefix_positions=TARGET, prefix_reused_tokens=used, prefix_prefilled_tokens=TARGET-used,
        prefix_reused_pct=back["prefix_reused_pct"], prefill_tokens=back["prefill_tokens"])
    if (all(t["status"] == "observed" for t in data)
            and out["ram_register_reused"] is not None):
        out["status"] = "observed"
    return out
