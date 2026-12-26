"""Read-only cache evidence from the three serial G73 long-test requests.

The 130k prefix is a positional reference, not a byte-equality claim about
re-rendered templates. A candidate boundary need not be decodable. This run
has no competing conversation, retention history or observed eviction cost.
"""
from long73 import CONTEXT, LIMIT, STEPS, TARGET


def _count(n):
    return type(n) is int and 0 <= n < 2**64


def _time(n):
    return type(n) in (int, float) and 0 <= n <= 1_000_000


def _turn(step, row, turn, limit, empty):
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
    if (row["step"] != step or turn["step"] != step or turn["reuse"] != source
            or not all(_count(n) for n in (cached, fresh, prompt, turn["original_prefix_not_reused"]))
            or cached + fresh != prompt
            or (cold and (prompt != TARGET or cached))
            or (not cold and not TARGET < prompt <= CONTEXT - limit)
            or not _count(row["generated_tokens"]) or not 0 < row["generated_tokens"] <= limit
            or turn["original_prefix_not_reused"] != max(0, TARGET - cached)
            or source not in (("live", "ram") if cached else ("none",))
            or row["cache"] != ("memory" if cached else "miss")
            or row.get("prefill_passes_mismatch") or row.get("usage_mismatch")):
        return dict(step=step, status="inconsistent")
    for key, expected in (("component_selected_tokens", cached), ("component_prefilled_tokens", fresh),
                          ("component_restored_bytes", row.get("cache_restore_bytes")),
                          ("cache_captures", turn.get("captures"))):
        if key in row and (not _count(row[key]) or not _count(expected) or row[key] != expected):
            return dict(step=step, status="inconsistent")

    result.update(reuse=source, cached_tokens=cached, prefill_tokens=fresh)
    if not cold:
        used = min(cached, TARGET)
        result.update(prefix_reused_tokens=used, prefix_reused_pct=round(100*used/TARGET, 5),
                      prefix_prefilled_tokens=TARGET-used, beyond_prefix_cached_tokens=cached-used,
                      beyond_prefix_prefilled_tokens=fresh-(TARGET-used),
                      exceeds_empty_fixture=used > empty if empty is not None else None)

    missing = []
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
    rows, turns = report.get("requests"), test.get("turns")
    if not all(isinstance(items, list) and len(items) == len(STEPS) for items in (rows, turns)):
        return out
    if (report.get("generation") != 73 or test.get("target") != TARGET
            or test.get("answers_verified") != 3):
        return out
    empty = test.get("empty_fixture_tokens")
    if not _count(empty) or not 0 < empty < TARGET:
        empty = None
    limits = (LIMIT,) * len(STEPS)
    if test.get("multimodal") is True:
        import agent73
        limits = agent73.LIMITS
    out["multimodal"] = test.get("multimodal") is True
    data = [_turn(*args, empty) for args in zip(STEPS, rows, turns, limits)]
    out.update(turns=data, prefix_tokens=TARGET)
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
            prefix_positions=2*TARGET, prefix_reused_tokens=reused,
            prefix_prefilled_tokens=2*TARGET-reused, prefix_reused_pct=round(100*reused/(2*TARGET), 5),
            prefill_tokens=sum(t["prefill_tokens"] for t in follow))
    return out
