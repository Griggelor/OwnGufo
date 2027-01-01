"""Local G69–G87 Nano field check. Only bounded counters and fixed reason codes leave here."""
import re

import metrics79
from memory_watch import handles81, PAL_LABELS81
import filter80
import retention80

# Only registered engine identities inherit earlier field contracts.
ENGINES = {
    "OwnGufo-G69-fbb2a8cb": 69, "OwnGufo-G70-cb2674bb": 70,
    "OwnGufo-G71-3eeeacf6": 71, "OwnGufo-G72-9f626137": 72,
    "OwnGufo-G73-4da5cd87": 73, "OwnGufo-G79-4da5cd87": 79,
    "OwnGufo-G80-4da5cd87": 80, "OwnGufo-G81-4da5cd87": 81,
    "OwnGufo-G82-4da5cd87": 82, "OwnGufo-G83-4da5cd87": 83,
    "OwnGufo-G84-4da5cd87": 84, "OwnGufo-G85-4da5cd87": 85, "OwnGufo-G86-4da5cd87": 86,
    "OwnGufo-G87-4da5cd87": 87,
    "OwnGufo-G88-4da5cd87": 88,
}
FROM_G70, FROM_G71, FROM_G72, FROM_G73, FROM_G79, FROM_G80, FROM_G81 = (
    frozenset(g for g in ENGINES.values() if g >= first) for first in (70, 71, 72, 73, 79, 80, 81)
)
COUNT_PREFIXES = tuple(f"G{g} input_tokens=" for g in sorted(FROM_G71))

# The G69 watcher logs on phase changes and every 15 s, sampling at 250 ms.
# Allow two seconds of scheduler jitter, including at the edges of a phase.
MAX_GAP_MS = 17000
CHAT = "/v1/chat/completions"
COUNT = CHAT + "/input_tokens"


def _number(fields, key):
    raw = fields.get(key, "")
    if re.fullmatch(r"[0-9]{1,20}", raw) and int(raw) < 2**64:
        return int(raw)
    return None


def _counters(f, names, times=()):
    row = {}
    for key in names:
        if (value := _number(f, key)) is not None:
            row[key] = value
    for key in times:
        if re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,9})?", f.get(key, "")):
            row[key] = float(f[key])
    return row


def _capacity(f, plan, counts, failed):
    keys = ("weight_bytes", "buffer_bytes", "state_bytes", "growth_bytes",
            "host_bytes", "error_bytes", "gpu_bytes")
    if counts.get("generation") in FROM_G72:
        keys += ("later_bytes",)
    row = _counters(f, keys)
    counts["capacity_plan"] = row
    # Enforce the larger overflow bound only for the explicit 4 GiB tier.
    admission = 4 << 30 if counts.get("cache_budget82", {}).get("selected_mib") == 4096 else 2 << 30
    if f.get("result") == "deny":
        stop = dict(event="capacity_plan", result="deny")
        if f.get("reason") in ("overflow", "invalid_plan", "host", "device"):
            stop["reason"] = f["reason"]
        counts.setdefault("stop_details", stop)
    if (f.get("profile") != "nano" or f.get("result") != "allow" or len(row) != len(keys)
            or not plan or not all(plan) or row["weight_bytes"] < sum(plan)
            or not row["buffer_bytes"] or not (row["state_bytes"] or row["growth_bytes"])
            or row["error_bytes"] != 1 << 30
            or row["host_bytes"] + admission >= 1 << 64
            or sum(row[k] for k in keys if k not in ("host_bytes", "gpu_bytes")) != row["gpu_bytes"]):
        failed.add("capacity_plan")


def _gate(key, total, counts, failed, missing):
    # Recheck native68/gate.inc's two separate snapshots against each plan.
    # Only the ready-state plan includes growth. Upload scratch is transient.
    row = counts.get(key, {})
    if not all(name in row for name in ("bytes", "usable", "hip_dedicated_free", "local_free", "host_free")):
        missing.add(key)
    elif (row["bytes"] != total or row["usable"] < row["bytes"] + (4 << 30)
          or row["usable"] > min(row["hip_dedicated_free"], row["local_free"])
          or row["host_free"] < 8 << 30):
        failed.add(key)


# 9f626137 component_text_cache.cpp and result.rs. These groups are
# conditional. They must be complete when advertised. Never echo free text.
REUSE = ("none", "live", "ram", "disk")
MISSES = ("no_compatible_boundary", "disabled", "no_checkpoint")
COMPONENT_COUNTERS = ("cache_captures", "cache_captured_capacity_bytes", "cache_global_ledger_bytes")
MISS_COUNTERS = ("common_prefix_tokens", "nearest_checkpoint_tokens")
CACHE_EVIDENCE = ("cache_reuse", "cache_miss_reason", *COMPONENT_COUNTERS, *MISS_COUNTERS)


def _cache_evidence(f, row, failed):
    if any(key in f for key in ("cache_schema", "cache_reuse", *COMPONENT_COUNTERS)):
        if f.get("cache_schema") != "component-cache-v1" or f.get("cache_reuse") not in REUSE:
            failed.add("component_cache")
        else:
            row["cache_reuse"] = f["cache_reuse"]
        for key in COMPONENT_COUNTERS:
            value = _number(f, key)
            if value is None:
                failed.add("component_cache")
            else:
                row[key] = value
    if any(key in f for key in ("cache_miss_reason", *MISS_COUNTERS)):
        if f.get("cache_miss_reason") not in MISSES or row.get("cache") != "miss":
            failed.add("cache_miss")
        else:
            row["cache_miss_reason"] = f["cache_miss_reason"]
        for key in MISS_COUNTERS:
            value = _number(f, key)
            if value is None:
                failed.add("cache_miss")
            else:
                row[key] = value


def _request(f, chat, counts, generation, missing, failed):
    # Gufo 3eeeacf6, text/backend/src/result.rs and runtime/logging/logging.cpp.
    row = _counters(f, ("generated_tokens", "prompt_tokens", "prefill_tokens", "cached_tokens",
                        "draft_rounds", "draft_proposed", "draft_accepted", "lookup_proposed",
                        "lookup_accepted", "batch_width", "queue_depth"),
                    ("ttft_ms", "prefill_tps", "decode_tps", "duration_ms", "queue_ms",
                     "cache_restore_ms", "shared_prefix_wait_ms", "acceptance_pct"))
    row.update(chat.get("count", {}))
    if f.get("cache") in ("memory", "disk", "miss"):
        row["cache"] = f["cache"]
    if f.get("finish") in ("stop", "stop_sequence", "length", "cancelled"):
        row["finish"] = f["finish"]
    if "input_tokens" in row and "prompt_tokens" in row:
        row["count_delta"] = row["prompt_tokens"] - row["input_tokens"]
    if generation in FROM_G71:
        if "draft_accepted" not in row:
            missing.add("draft_accepted")
        elif (row["draft_accepted"] > row.get("draft_proposed", 0)
              or row.get("draft_rounds", 0) > row.get("draft_proposed", 0)
              or row.get("acceptance_pct", 0) > 100):
            failed.add("draft_range")
    if generation in FROM_G72:
        # result.rs omits these two fields exactly when the byte count is zero.
        # Keep malformed values distinct from absence, including on cancellation.
        for key in ("cache_snapshot_bytes", "cache_disk_queued_bytes"):
            value = _number(f, key) if key in f else 0
            if value is None:
                failed.add("cache_work")
            else:
                row[key] = value
        _cache_evidence(f, row, failed)
        _check_request(row, chat, counts, missing, failed)
    for key in ("generated_tokens", "draft_rounds", "draft_proposed"):
        # The copy task proves draft activity. One-word follow-ups may have no drafts.
        if key not in row or not row[key] and (key == "generated_tokens" or chat["index"] == 0):
            missing.add(key)
        else:
            counts[key] += row[key]
    counts["requests"].append(row)
    counts["chats"] += 1


def _check_request(row, chat, counts, missing, failed):
    """Check Gufo's completion against the adapter's count and the loaded capacity."""
    required = {"input_tokens", "count_ms", "prompt_tokens", "generated_tokens", "prefill_tokens",
                "cached_tokens", "cache", "cache_restore_ms", "ttft_ms", "duration_ms",
                "prefill_tps", "decode_tps"}
    missing.update(required - row.keys())
    if "vision_encoded" in chat:
        row["vision_encoded"] = chat["vision_encoded"]
    proposed = row.get("draft_proposed", 0)
    if proposed and "acceptance_pct" not in row:
        missing.add("acceptance_pct")
    elif proposed and abs(row["acceptance_pct"] - 100 * row.get("draft_accepted", 0) / proposed) > .050001:
        failed.add("draft_range")
    if not required <= row.keys():
        return
    context = counts.get("context") or 0
    prompt = row["prompt_tokens"]
    if not (0 < row["input_tokens"] < context and 0 < prompt <= context - row["generated_tokens"]):
        failed.add("request_context")
    # Alignment to a live session can change the prompt. The very first
    # request in this process has neither a live prefix nor a checkpoint.
    if chat["index"] == 0 and (row["count_delta"] or row["cache"] != "miss" or row["cached_tokens"]):
        failed.add("not_fresh")
    if row["cached_tokens"] + row["prefill_tokens"] != prompt:
        failed.add("prefill_work")
    if row["cache"] == "miss" and (row["cached_tokens"] or row["cache_restore_ms"]):
        failed.add("cache_work")
    if (not 0 < row["ttft_ms"] <= row["duration_ms"]
            or (row["prefill_tokens"] and not row["prefill_tps"])
            or (row["generated_tokens"] > 1 and not row["decode_tps"])):
        failed.add("request_timing")


def _metrics(f, counts, failed, missing):
    phase, event = f["phase"], f["event"]
    if "peak_since_ready_mib" in f:
        peak = _number(f, "peak_since_ready_mib")
        if peak is None:
            missing.add("runtime_peak")
        elif peak < counts.get("peak_since_ready_mib", 0):
            failed.add("runtime_peak")
        else:
            counts["peak_since_ready_mib"] = peak
            if peak >= 4096:
                failed.add("memory_limit")
            if event == "memory_summary" and peak > (_number(f, "max_gpu_shared_mib") or 0):
                failed.add("runtime_peak")
    aggregate = event != "memory"
    for key in ("ram_free_mib", "commit_free_mib", "gpu_dedicated_mib", "gpu_shared_mib"):
        low = key in ("ram_free_mib", "commit_free_mib")
        metric = ("min_" if low else "max_") + key
        value = _number(f, metric if aggregate else key)
        if value is None:
            if low or phase in ("idle", "chat"):
                missing.add("memory_counters")
            continue
        counts[metric] = (min if low else max)(counts.get(metric, value), value)
        if (low and value < 8192) or (key == "gpu_shared_mib" and value >= 4096):
            failed.add("memory_limit")
        if key == "gpu_dedicated_mib" and phase in ("idle", "chat") and value == 0:
            missing.add("dedicated")


def _coverage(chats, memory, idle_begin, idle_end, idle_windows, idle_seconds, counts, failed, missing, live):
    if not chats:
        missing.add("chat")
    previous = 0
    for chat in chats:
        if "end" not in chat or "done" not in chat or "options" not in chat:
            missing.add("chat_incomplete")
            continue
        start, end = chat["start"], chat["end"]
        points = [t for t, p in memory if p == "chat" and start - 250 <= t <= end and t > previous]
        if (previous > start or not points or any(p != "chat" for t, p in memory if start < t < end)
                or any(b - a > MAX_GAP_MS for a, b in zip([start] + points, points + [end]))):
            missing.add("chat_coverage")
        previous = end
    if live:
        return
    if idle_begin is None or idle_end is None:
        missing.add("idle_markers")
    else:
        counts["idle_ms"] = idle_end - idle_begin
        points = [t for t, p in memory if p == "idle" and idle_begin <= t <= idle_end]
        if any(p != "idle" for t, p in memory if t > previous):
            failed.add("idle_interrupted")
        counts["max_idle_gap_ms"] = max(b - a for a, b in zip([idle_begin] + points, points + [idle_end]))
        # A late begin marker must not conceal a silent gap after chat_end.
        first = next((t for t, p in memory if p == "idle" and t >= previous), None)
        if first is None or first - previous > MAX_GAP_MS:
            missing.add("idle_start")
        if (idle_windows + 1) * MAX_GAP_MS < counts["idle_ms"]:
            missing.add("idle_windows")
        if (not points or counts["idle_ms"] < idle_seconds * 1000
                or counts["max_idle_gap_ms"] > MAX_GAP_MS or idle_begin - previous > MAX_GAP_MS):
            missing.add("idle_coverage")


def _compare(counts, calibration, failed, missing, *, studio_long=False):
    import compare71
    import long73
    target = long73.STUDIO_TARGET if studio_long else compare71.TARGET
    limit = 2048 if studio_long else compare71.LIMIT
    if (counts.get("generation") not in FROM_G71 or counts["chats"] != 1
            or not 1 <= calibration <= compare71.MAX_COUNTS
            or counts["calibration_requests"] != calibration
            or counts["count_completions"] != calibration + 1):
        failed.add("calibration")
    if len(counts["requests"]) != 1:
        return
    row = counts["requests"][0]
    for key, expected in (("input_tokens", target), ("prompt_tokens", target),
                          ("prefill_tokens", target), ("cached_tokens", 0), ("cache", "miss")):
        if key not in row:
            missing.add(key)
        elif row[key] != expected:
            failed.add("not_fresh")
    if not 64 < row.get("generated_tokens", 0) <= limit:
        failed.add("output_length")
    for key in ("prefill_tps", "decode_tps", "ttft_ms", "duration_ms"):
        if not row.get(key):
            missing.add(key)


# Static markers are emitted at most once per process and path. They
# cannot be attributed to an individual request or used as hit counts.
OBSERVATIONS83 = {
    "event=nano_draft83 mode=single lead=512 rest=1024": "draft_single",
    "event=nano_draft83 mode=batch lead=512 rest=1024": "draft_batch",
    "event=nano_lookup83 window=262144 beyond16k=1": "lookup_far",
    "event=nano_penalty83 result=compact": "penalty_compact",
    "event=nano_penalty83 result=full": "penalty_full",
}
EVENTS83 = frozenset(line.split()[0][6:] for line in OBSERVATIONS83)


def observe83(pairs, evidence):
    if any(k == "event" and v in EVENTS83 for k, v in pairs):
        key = " ".join(k+"="+v for k, v in pairs)
        evidence[OBSERVATIONS83.get(key, "invalid")] = True


def observe85(pairs, evidence):
    if ("event", "nano_minp85") in pairs:
        key = pairs[1][1] if (len(pairs) == 2 and pairs[0][0] == "event" and
                               pairs[1][0] == "result" and pairs[1][1] in ("compact", "full")) else "invalid"
        evidence[key] = evidence.get(key, 0) + 1


def observe84(pairs, evidence):
    if ("event", "nano_decode84") not in pairs:
        return
    line = " ".join(k+"="+v for k, v in pairs)
    row = re.fullmatch("event=nano_decode84 action=(shorter|longer|copy) proposed=([0-7]) accepted=([0-7])", line)
    if not row or row[3] > row[2] or (row[1] == "copy" and int(row[2]) <= 3):
        evidence["invalid"] = evidence.get("invalid", 0) + 1
        return
    totals = evidence.setdefault(row[1], dict(rounds=0, proposed=0, accepted=0))
    totals["rounds"] += 1
    totals["proposed"] += int(row[2])
    totals["accepted"] += int(row[3])


_V86 = ("rows", "listed", "overflow", "reuse", "compact", "full", "bonus_compact", "bonus_full")


def observe86(pairs, result):
    """Fixed schema only. A dispatch is not a completion or an accepted token."""
    if ("event", "nano_mtp86") in pairs:
        for k in ("8", "32"):
            if pairs == [("event", "nano_mtp86"), ("k", k), ("phase", "launch")]:
                key = "launch_top" + k
                if key not in result:
                    result[key] = 1
                    return
        result["invalid"] = True
        return
    if ("event", "nano_verify86") not in pairs:
        return
    data = dict(pairs)
    source = data.get("source")
    if (tuple(k for k, v in pairs) != ("event", "source", *_V86)
            or source not in ("tree", "mtp", "lookup", "guided")
            or any(not re.fullmatch("[0-8]", data[k]) for k in _V86)):
        result["invalid"] = True
        return
    v = {k:int(data[k]) for k in _V86}
    rows, listed, overflow, reuse, compact, full, bonus, other = v.values()
    if (not rows or listed not in (0, rows) or overflow > listed
            or reuse not in (0, listed) or (reuse and overflow)
            or compact + bonus > listed - overflow
            or bonus + other > 1 or compact + full + bonus + other > rows):
        result["invalid"] = True
        return
    v.update(rounds=1, reused_passes=int(bool(reuse)))
    for group in (result.setdefault("total", {}), result.setdefault("sources", {}).setdefault(source, {})):
        for k, value in v.items():
            group[k] = group.get(k, 0) + value
    return source, rows


def summary86(paths):
    """No probabilities from unseen rows. Counts of visited decisions only."""
    row = paths.get("total")
    if not row or paths.get("invalid"):
        return
    compact = row["compact"] + row["bonus_compact"]
    full = row["full"] + row["bonus_full"]
    return dict(sampled_decisions=compact + full, compact=compact, full=full,
                listed_rows=row["listed"], overflow_rows=row["overflow"],
                reused_argmax_rows=row["reuse"], avoided_argmax_calls=row["reused_passes"])


NATIVE_EVENTS = ("nano_prefill", "nano_wide", "nano_drafts", "nano_wait", "nano_head", "nano_index79", "nano_cost79", "nano_filter80")


def record_native(event, f, chat, counts, failed):
    """Keep only aggregated, validated native measurements within the active chat."""
    if event in ("nano_index79", "nano_cost79"):
        return metrics79.record(event, f, chat, counts, failed)
    if event == "nano_wait":
        us = _number(f, "final_us")
        if us is None:
            failed.add("wait_marker")
            return
        for scope in (chat, counts):
            w = scope.setdefault("prefill_finish", dict(calls=0, total_us=0, max_us=0))
            w.update(calls=w["calls"]+1, total_us=w["total_us"]+us, max_us=max(w["max_us"], us))
            if w["total_us"] >= 2**64:
                failed.add("wait_marker")
        return
    if event == "nano_head":
        mode = f.get("mode")
        paths = counts.setdefault("target_head_dispatch", [])
        if mode not in ("screen", "q8") or mode in paths:
            failed.add("head_marker")
        else:
            paths.append(mode)
        return
    if event == "nano_drafts":
        source = f.get("source")
        values = _counters(f, ("proposed", "accepted", "us", "expanded"))
        if (source not in ("tree", "mtp", "lookup", "guided") or len(values) != 4
                or not values["proposed"] or values["accepted"] > values["proposed"]
                or values["expanded"] > 1 or (values["expanded"] and source != "lookup")):
            failed.add("draft_marker")
            return
        for scope in (chat, counts):
            bucket = scope.setdefault("draft_sources", {}).setdefault(source, {})
            for key, value in dict(rounds=1, **values).items():
                bucket[key] = bucket.get(key, 0) + value
                if bucket[key] >= 2**64:
                    failed.add("draft_overflow")
        return source, values["proposed"], values["accepted"], values["us"]
    if event == "nano_wide":
        result, size = f.get("result"), _number(f, "bytes")
        if result not in ("allocated", "denied", "failed") or not size:
            failed.add("wide_marker")
            return
        # A refused optional size probe is benign. A real failure during
        # allocation or construction is not qualified by a successful retry.
        if result == "failed":
            failed.add("wide_allocation")
        for scope in (chat, counts):
            tries = scope.setdefault("wide_attempts", {})
            if tries.get("bytes", size) != size or tries.get("allocated"):
                failed.add("wide_order")
            tries["bytes"] = size
            tries[result] = tries.get(result, 0) + 1
        return
    fields = ("rows", "wide", "dense_rows", "filtered_rows", "fallback_rows", "saved_bytes", "capacity_rows")
    if "identity_rows" in f or counts.get("generation") in FROM_G79:
        fields += ("identity_rows",)
    v = _counters(f, fields)
    if (len(v) != len(fields) or f.get("stage") != "submitted" or v["wide"] > 1
            or v["capacity_rows"] != (32768 if v["wide"] else 5632)
            or not (5632 if v["wide"] else 0) < v["rows"] <= v["capacity_rows"]
            or v["saved_bytes"] != v["capacity_rows"] * 3136 * 8
            or v.get("identity_rows", 0) > v["dense_rows"] or v["fallback_rows"] > v["dense_rows"]):
        failed.add("prefill_marker")
        return
    if v["wide"] and not counts.get("wide_attempts", {}).get("allocated"):
        failed.add("wide_order")
    width = "wide" if v["wide"] else "narrow"
    for scope in (chat, counts):
        bucket = scope.setdefault("prefill_passes", {}).setdefault(width, {})
        bucket.update(saved_bytes=v["saved_bytes"], capacity_rows=v["capacity_rows"])
        bucket["passes"] = bucket.get("passes", 0) + 1
        for key in ("rows", "dense_rows", "filtered_rows", "fallback_rows", "identity_rows"):
            if key not in v:
                continue
            bucket[key] = bucket.get(key, 0) + v[key]
            if bucket[key] >= 2**64:
                failed.add("prefill_overflow")


def _check_native(chat, row, measure, cancelling, missing, failed, *, plain89=False):
    if chat.pop("_pending86", None) is not None and not cancelling:
        missing.add("verify_pair86")
    if chat.pop("_pending83", None) is not None and not cancelling:
        missing.add("draft_pair83")
    if measure and not cancelling and row.get("prefill_tokens") and "prefill_finish" not in chat:
        missing.add("prefill_finish")
    for key in ("draft_sources", "prefill_passes", "wide_attempts", "prefill_finish", "mtp_first_dispatch",
                "index_first_dispatch", "verify_costs", "prefix83", "native86"):
        if key in chat:
            row[key] = chat[key]
    # Cancellation can discard already submitted work before the HTTP result.
    # Retain those counters, but do not require equality for an interrupted turn.
    for group, names in (("draft_sources", (("rounds", "draft_rounds"), ("proposed", "draft_proposed"),
                                           ("accepted", "draft_accepted"))),
                         ("prefill_passes", (("rows", "prefill_tokens"),))):
        if group not in chat:
            if plain89 and group == "draft_sources":
                continue
            if measure and not cancelling and any(row.get(field) for _, field in names):
                missing.add(group)
            continue
        if any(sum(v[key] for v in chat[group].values()) != row.get(native) for key, native in names):
            row[group + "_mismatch"] = True
            if not cancelling:
                failed.add(group + "_mismatch")


def _long_run(counts, result, failed, missing):
    import long73
    if not isinstance(result, dict):
        failed.add("long_result")
        return
    boundary = result.get("boundary79") is True
    if boundary and (counts.get("generation") not in FROM_G79 or result.get("fixture") != 1
                     or result.get("switch_test") or result.get("multimodal")):
        failed.add("boundary_fixture")
        return
    target = long73.BOUNDARY_TARGET if boundary else long73.TARGET
    sizes, turns = result.get("counts"), result.get("turns")
    if (counts.get("generation") not in FROM_G73 or not isinstance(sizes, list)
            or not 2 <= len(sizes) <= long73.MAX_COUNTS
            or any(type(n) is not int or not 0 < n <= 1_000_000 for n in sizes)
            or sizes[-1] != target or target in sizes[:-1] or result.get("target") != target
            or counts["calibration_requests"] != len(sizes)
            or counts["count_completions"] != len(sizes) + len(long73.STEPS)):
        failed.add("long_calibration")
        return
    switch = result.get("switch_test") is True
    if switch and (result.get("multimodal") or result.get("fixture") != 3
                   or result.get("empty_fixture_tokens") != sizes[0]):
        failed.add("switch_fixture")
        return
    if (not isinstance(turns, list) or len(turns) != 3 or counts["chats"] != 3
            or result.get("answers_verified") != 3 or type(result.get("reuse_verified")) is not bool
            or (not switch and not result["reuse_verified"])):
        missing.add("long_turns")
        return
    limits = (long73.LIMIT,) * 3
    if result.get("multimodal") is True:
        import agent73
        limits = agent73.LIMITS
        if not (result.get("readback") is True and result.get("tool_cleanup") is True):
            failed.add("long_tool")
        if result.get("codes_verified") != 32 or counts["requests"][0].get("generated_tokens", 0) <= 64:
            failed.add("long_output")
        if result.get("vision_answer") is not True or counts["requests"][0].get("vision_encoded") != 1:
            failed.add("long_vision")
    for i, (step, turn, row) in enumerate(zip(long73.STEPS, turns, counts["requests"])):
        prompt, cached = row.get("prompt_tokens", 0), row.get("cached_tokens", 0)
        independent = switch and i == 1
        if (not isinstance(turn, dict) or turn.get("step") != step
                or turn.get("reuse") != row.get("cache_reuse") or type(turn.get("captures")) is not int
                or turn.get("captures") != row.get("cache_captures")
                or "original_prefix_not_reused" not in turn
                or turn["original_prefix_not_reused"] != (None if independent else max(0, target - cached))
                or not 0 < row.get("generated_tokens", 0) <= limits[i]):
            failed.add("long_turn")
        if boundary and prompt + (row.get("generated_tokens", 0) if not i else 0) <= long73.BOUNDARY:
            failed.add("boundary_not_crossed")
        if i == 0:
            if prompt != target or cached or row.get("cache_reuse") != "none":
                failed.add("long_fresh")
        elif switch:
            if (row.get("cache") != ("memory" if cached else "miss") or
                    row.get("cache_reuse") not in (("ram", "live") if cached else ("none",))):
                failed.add("switch_source")
            if independent:
                if not 0 < prompt <= long73.SWITCH_LIMIT or not row.get("prefill_tokens"):
                    failed.add("switch_context")
            elif (not target < prompt <= long73.CONTEXT - limits[i]
                    or result["reuse_verified"] != (cached > sizes[0])):
                failed.add("switch_return")
        elif (not target < prompt <= long73.CONTEXT - limits[i]
              or cached <= sizes[0] or row.get("cache_reuse") not in ("live", "ram")
              or row.get("cache") != "memory"):
            failed.add("long_reuse")


def q8_marker(fields, report, failed, request):
    """First submission per input precision and Add branch in this process."""
    if (fields.get("stage") != "submitted" or
            any(fields.get(k) not in ("0","1") for k in ("xh","add","split"))):
        failed.add("q8_marker")
        return
    split = int(fields["split"])
    shape = ("f16" if fields["xh"]=="1" else "f32") + ("_add" if fields["add"]=="1" else "_write")
    q8 = report.setdefault("q8_dispatch80", dict(split=split, first={}))
    if split != q8["split"] or shape in q8["first"]:
        failed.add("q8_conflict")
        return
    q8["first"][shape] = request


def evaluate(lines, *, context=8192, idle_seconds=60, cancel_index=None, live=False, calibration=None,
             long_test=None, measure=False, prefill_cancel=False, studio85=False, plain89=False):
    """Check one continuous, serial chat run, including the runner's idle markers."""
    if type(context) is not int or context <= 0 or type(idle_seconds) is not int or idle_seconds <= 0:
        raise ValueError("Positive integer context and idle_seconds required")
    failed, missing = set(), set()
    counts = dict(chats=0, requests=[], generated_tokens=0, draft_rounds=0, draft_proposed=0, idle_ms=0,
                  idle_samples=0, chat_samples=0, max_idle_gap_ms=0)
    expected = {
        "engine_capabilities": dict(strict_allocator="1", nano_wait_check="1"),
        "memory_guard": dict(ram_floor_mib="8192", commit_floor_mib="8192", shared_stop_mib="4096"),
        "placement_request": dict(mode="resident", strict="1", verified_switch="1", offline="0"),
        "memory_plan": dict(profile="gufo-nano", draft="mtp", slots="1", context=str(context)),
        "memory_preflight": dict(result="pass"),
        "queue_policy": dict(engine="fixed", policy="engine", fix="present"),
        "adapter_capabilities": dict(memory_watch="1"),
        "nano_upload": dict(allocator="device", stream="0"),
        "engine_contract": dict(slots="1", context=str(context), vision="1"),
    }
    if prefill_cancel and (cancel_index != 0 or context != 8192 or long_test is not None or calibration is None or live):
        failed.add("prefill_cancel_mode")
    agent_run = isinstance(long_test, dict) and long_test.get("multimodal") is True
    counting = calibration is not None or long_test is not None
    if long_test is not None and (context != 131072 or calibration is not None or cancel_index is not None):
        failed.add("long_mode")
    if counting:
        counts.update(calibration_requests=0, count_completions=0)
    if calibration is not None:
        expected["memory_plan"]["checkpoint_bytes"] = "off"
        if context not in (8192, 131072) or (cancel_index is not None and not prefill_cancel) or live:
            failed.add("comparison_mode")
    order = list(expected)
    seen = set()
    generation = plan = None
    joint = None
    slot = False
    process = last_ts = idle_begin = idle_end = None
    samples = windows = 0
    summary = False
    chats, memory = [], []
    paired = {"chat": 0, "idle": 0}
    phases = {}
    active_phase = None
    idle_windows = 0
    protocol = None
    budget82 = {}
    budget_events = set()
    paths83 = {}
    import profile87
    paths87 = {}
    paths88 = {}
    pending_gpu88 = None
    import profile88
    paths84, paths85, paths86 = {}, {}, {}
    retention = retention80.Retention(context)
    for line in lines:
        retention.observe(line)
        marker = re.match(r"(G[0-9]+) (?:event|engine|input_tokens)=", line)
        if marker:
            protocol = protocol or marker[1]
            if protocol != marker[1] and any(g in (protocol, marker[1]) for g in ("G82", "G83", "G84", "G85", "G86", "G87", "G88")):
                failed.add("mixed_session")
        identity = re.search(r"(?:^|\s)engine=(\S+) sha256=\S+ profile=(\S+)", line)
        if identity:
            if generation is not None or "adapter_capabilities" not in seen or "nano_upload" in seen:
                failed.add("mixed_session")
            generation = ENGINES.get(identity[1])
            if (not generation or identity[2] != "gufo-nano"
                    or not re.search(rf"\bdraft=mtp, vision=on, context={context}(?:\s|$)", line)):
                failed.add("engine_identity")
            elif generation == 88 and budget82.get("requested_mib") == 4096:
                counts.update(profile=identity[2], draft="mtp")
            counts["generation"] = generation
            if (generation in (82, 83, 84, 85, 86, 87, 88) or protocol in ("G82", "G83", "G84", "G85", "G86", "G87", "G88")) and protocol != f"G{generation}":
                failed.add("mixed_session")
        if "Windows memory guard" in line or "Missing live Windows memory counters" in line:
            failed.add("guard_unavailable")
        if "client disconnected or invalid response" in line:
            failed.add("runtime_error")
        if line.startswith(COUNT_PREFIXES) and chats:
            if generation in FROM_G72 and not line.startswith(f"G{generation} "):
                failed.add("mixed_session")
            if (generation in FROM_G72 or calibration is not None) and ("count" in chats[-1] or "forward" in chats[-1]):
                failed.add("calibration_order")
            fields = re.findall(r"(?:^|\s)(\w+)=(\S*)", line)
            info = dict(fields)
            if len(info) != len(fields):
                failed.add("duplicate_field")
            if (generation in FROM_G72 or calibration is not None) and _number(info, "context") != context:
                failed.add("count_context")
            chats[-1]["count"] = _counters(info, ("input_tokens",), ("count_ms",))
        if "event=" not in line:
            if "[ERROR]" in line:
                failed.add("runtime_error")
            continue
        pairs = re.findall(r"(?:^|\s)(\w+)=([^\s]*)", line)
        f = dict(pairs)
        if profile88.EVENT.search(line):
            if (studio85 and "event=trial88 " not in line and (not chats or
                    "forward" not in chats[-1] or "done" in chats[-1] or "end" in chats[-1])):
                failed.add("native88_order")
            try:
                pair = profile88.observe(paths88, line)
                if pair is not None:
                    if pending_gpu88 is not None:
                        paths88["gpu_pair_error"] = True
                    pending_gpu88 = pair
            except (ValueError, KeyError, TypeError, ArithmeticError, IndexError):
                paths88["invalid"] = True
                event88 = f.get("event")
                if event88 not in ("trial88", "nano_gpu88", "nano_mode88", "nano_mtp88", "nano_lookup88"):
                    event88 = "unknown"
                bad = paths88.setdefault("rejected_markers", {})
                bad[event88] = bad.get(event88, 0) + 1
                failed.add("native88_marker")
        observe83(pairs, paths83)
        observe84(pairs, paths84)
        observe85(pairs, paths85)
        if profile87.observe(pairs, paths87) and generation not in (87, 88):
            failed.add("mixed_session")
        # Gpu88::Read reports the outer pair immediately during verification.
        # Report87 closes that same single-slot step. Check before aggregation
        # can hide an omitted event compensated by a duplicate of equal width.
        if f.get("event") == "nano_step87" and paths88.get("mode") in profile88.MODES:
            if profile88.config(paths88["mode"])["profile"]:
                outer = tuple(_number(f, key) for key in ("rows", "trunk_us", "head_us"))
                if pending_gpu88 != outer:
                    paths88["gpu_pair_error"] = True
                else:
                    paths88["gpu_pairs"] = paths88.get("gpu_pairs", 0) + 1
                pending_gpu88 = None
        pair86 = observe86(pairs, paths86)
        if ("event", "nano_verify86") in pairs or ("event", "nano_mtp86") in pairs:
            if generation not in (86, 87, 88):
                failed.add("mixed_session")
            if paths86.get("invalid"):
                failed.add("native86_marker")
            if not chats or "forward" not in chats[-1] or "done" in chats[-1] or "end" in chats[-1]:
                failed.add("native_order")
            elif pair86:
                if "_pending86" in chats[-1]:
                    failed.add("verify_pair86")
                chats[-1]["_pending86"] = pair86
                observe86(pairs, chats[-1].setdefault("native86", {}))
        if (studio85 and ("event", "nano_minp85") in pairs and
                (not chats or "forward" not in chats[-1] or "done" in chats[-1] or "end" in chats[-1])):
            failed.add("studio_sampling_unverified")
        event = f.get("event", "").rstrip(":")
        if len(pairs) != len(f):
            failed.add("duplicate_field")
        # Readiness polling receives HTTP 503 while the native model loads.
        if (event == "completed" and "engine_contract" not in seen and f.get("method") == "GET"
                and f.get("path") in ("/ready", "/health") and f.get("status") == "503"):
            continue
        if "[ERROR]" in line:
            failed.add("runtime_error")
        cancelling = (generation in FROM_G71 and chats and chats[-1]["index"] == cancel_index
                      and "forward" in chats[-1])
        if event == "adapter_incomplete" and cancelling and "end" not in chats[-1] and "cut" not in chats[-1]:
            # The controlled client disconnect interrupts the adapter's own upstream read.
            # Still require Gufo's cancelled finish and disconnected outcome below.
            chats[-1]["cut"] = True
            continue
        if event in ("memory_stop", "gpu_wait_gave_up", "adapter_incomplete", "adapter_drain_timeout",
                     "device_lost", "device_lost_shutdown", "load_failed"):
            failed.add(event)
        if event == "nano_budget82":
            if budget_events or "memory_preflight" in seen or "memory_plan" in seen:
                failed.add("budget_order82")
            budget_events.add(event)
            # G82 selects the tier before it prints the effective CLI plan.
            order.remove("memory_plan")
            order.insert(order.index("memory_preflight") + 1, "memory_plan")
            budget82.update(_counters(f, ("requested_mib", "selected_mib", "floor_mib", "startup_mib", "working_mib")))
            if f.get("reason") in ("requested", "pressure", "too_small"):
                budget82["reason"] = f["reason"]
            counts["cache_budget82"] = budget82
        if event == "memory_plan" and budget82:
            budget82["plan_bytes"] = 0 if f.get("checkpoint_bytes") == "off" else _number(f, "checkpoint_bytes")
        if event in ("nano_host82", "nano_cache82") or (generation in (82, 83, 84, 85, 86, 87, 88) and event == "configured"):
            if (not budget82 or generation not in (82, 83, 84, 85, 86, 87, 88) or event in budget_events or chats or "load" in counts
                    or "configured" in budget_events or (event == "nano_host82" and "capacity_plan" in counts)
                    or (event != "nano_host82" and "nano_upload" not in seen)):
                failed.add("budget_order82")
            budget_events.add(event)
            if event == "configured":
                if f.get("schema") != "component-cache-v1" or f.get("ram_cache") not in ("on", "off"):
                    failed.add("cache_budget82")
                else:
                    budget82["ram_cache"] = f["ram_cache"]
                keys = ("capacity_bytes", "disk_capacity_bytes", "disk_backing_bytes")
            elif event == "nano_host82":
                keys = ("checkpoint_bytes", "admission_bytes", "host_bytes")
            else:
                keys = ("budget_bytes", "margin_mib")
            values = _counters(f, keys)
            if len(values) != len(keys):
                failed.add("cache_budget82")
            budget82.update(values)
        if event in ("host_pressure_release", "state_reclaimed", "state_reclaim_failed",
                     "capture_refused", "capture_failed", "persistence_refused", "frontier_capture_refused"):
            activity = counts.setdefault("cache_events", {})
            activity[event] = activity.get(event, 0) + 1
            if event == "host_pressure_release":
                for metric in ("wanted_bytes", "released_bytes", "evicted", "shortfall_bytes"):
                    if (value := _number(f, metric)) is not None:
                        key = "sum_" + metric
                        activity[key] = activity.get(key, 0) + value
        if event == "backing_limited" and f.get("reason") in (
                "host_reserve", "commit_reserve", "own_share", "device_heap_reserve", "host_free_floor"):
            limits = counts.setdefault("cache_limits", {})
            limits[f["reason"]] = limits.get(f["reason"], 0) + 1
        if event == "strict_vram" and (f.get("result") not in ("allow", "device")
                                      or f.get("status", "0") != "0"):
            failed.add("strict_vram")
        if event == "memory_stop" or (event == "strict_vram" and
                (f.get("result") in ("deny", "failed") or f.get("phase") in ("nano_plan", "capacity_plan"))):
            key = "stop_details"
            if event == "strict_vram" and f.get("result") == "allow":
                key = "upload_gate" if f.get("phase") == "nano_plan" else "capacity_gate"
                if generation in FROM_G71 and (key in counts or "nano_upload" in seen or
                        (key == "upload_gate" and plan) or (key == "capacity_gate" and (not plan or "capacity_plan" in counts))):
                    failed.add("gate_order")
            row = dict(event=event)
            for name in ("bytes", "status", "hip_free", "hip_dedicated_free", "local_free", "usable",
                         "host_free", "hip", "dxgi", "dedicated", "host"):
                value = _number(f, name)
                if value is not None:
                    row[name] = value
            for name, allowed in (("result", ("allow", "deny", "failed")),
                                  ("phase", ("load", "ready", "prepare", "direct", "chat", "idle", "nano_plan", "weight_plan",
                                             "capacity_plan", "host_plan", "pin_host", "pin_direct",
                                             "weights", "device", "pages", "AllocateDeviceOrManaged")),
                                  ("reason", ("ram", "commit", "shared", "monitor", "device", "unknown", "host",
                                              "gpu_unknown", "host_unknown"))):
                if f.get(name) in allowed:
                    row[name] = f[name]
            if event == "memory_stop" and f.get("action") in ("requested", "job_cleanup", "already_exited"):
                row["action"] = f["action"]
                if row["action"] == "already_exited":
                    # Final native stderr may still be in the pipe.
                    key = "post_exit_stop"
            counts.setdefault(key, row)
        if event == "expert_placement" and (f.get("mode") != "resident"
                                             or f.get("allocation_fallback", "0") != "0"):
            failed.add("placement_conflict")
        if event == "engine_capabilities":
            joint = f.get("joint_nano_plan")
            for name in ("capacity_check", "hip_runtime_verified"):
                if f.get(name) in ("0", "1"):
                    counts[name] = f[name] == "1"
        if event == "nano_plan":
            if generation not in FROM_G70 or plan or "nano_upload" in seen:
                failed.add("plan_order")
            plan = tuple(_number(f, key) for key in ("trunk_bytes", "mtp_bytes"))
            if all(plan):
                counts["planned_trunk_bytes"], counts["planned_mtp_bytes"] = plan
            for key in ("other_bytes", "staging_bytes", "total_bytes"):
                counts[key] = _number(f, key)
            if (f.get("result") != "allow" or not all(plan) or counts["other_bytes"] is None
                    or not counts["staging_bytes"]
                    or sum(plan) + counts["other_bytes"] + counts["staging_bytes"] != counts["total_bytes"]):
                failed.add("nano_plan")
        if event == "slot_contract":
            if (slot or generation not in FROM_G71 or "load" not in counts or "engine_contract" in seen
                    or f.get("speculative") != "1"):
                failed.add("slot_contract")
            slot = True
        if event == "capacity_plan":
            if generation not in FROM_G71 or "capacity_plan" in counts or "nano_upload" in seen or not plan:
                failed.add("capacity_order")
            _capacity(f, plan, counts, failed)
        if event == "load_completed" and f.get("kind") == "text":
            if "load" in counts or (generation in FROM_G71 and ("nano_upload" not in seen or "engine_contract" in seen)):
                failed.add("load_order")
            load = _counters(f, ("elapsed_ms", "draft_limit", "sessions", "context_tokens", "gpu_device_used_mib", "gpu_device_total_mib",
                                 "state_reserved_mib", "state_mapped_mib", "state_pooled_mib",
                                 "state_outstanding_mib"))
            if f.get("speculative") == "mtp":
                load["speculative"] = "mtp"
                if (load.get("draft_limit") == 0 or load.get("sessions", 1) != 1
                        or load.get("context_tokens", context) != context):
                    failed.add("load_contract")
            elif generation in FROM_G71:
                failed.add("loaded_mode")
            if generation in FROM_G72 and (load.get("sessions") != 1 or load.get("context_tokens") != context
                                     or not load.get("draft_limit") or not load.get("elapsed_ms")
                                     or f.get("model") != "gufo-nano"):
                failed.add("load_contract")
            if calibration is not None and load.get("context_tokens") != context:
                failed.add("load_contract")
            if counting and f.get("disk_cache") != "off":
                failed.add("disk_cache")
            counts["load"] = load
        if event == "model_need" and f.get("kind") == "text":
            # #2597 requires a nonzero process GTT counter, generally unavailable on Windows.
            need = _counters(f, ("announced_mib", "held_mib", "weights_mib", "managed_mib",
                                 "buffers_mib", "state_mib", "host_mib", "growth_mib", "flexible_mib",
                                 "error_mib"))
            if re.fullmatch(r"-?[0-9]{1,18}", f.get("difference_mib", "")):
                need["difference_mib"] = int(f["difference_mib"])
            counts["model_need"] = need
        if event == "studio_cpu" and f.get("phase") in ("load", "chat"):
            cpu = _counters(f, (), ("wall_ms", "engine_cpu_ms", "adapter_cpu_ms", "engine_cores", "adapter_cores"))
            counts.setdefault("cpu", []).append(dict(phase=f["phase"], **cpu))
        if event in expected:
            if event in seen or chats or idle_begin is not None:
                failed.add("mixed_session")
            if seen.intersection(order[order.index(event) + 1:]):
                failed.add("startup_order")
            seen.add(event)
            if not expected[event].items() <= f.items():
                failed.add(event)
            if event == "engine_contract":
                counts["context"] = _number(f, "context")
            if event == "nano_upload":
                for key in ("trunk_bytes", "mtp_bytes"):
                    counts[key] = _number(f, key)
                    if not counts[key]:
                        failed.add("arena_size")
                if plan and plan != (counts["trunk_bytes"], counts["mtp_bytes"]):
                    failed.add("arena_mismatch")
        if event == "adapter_cancel" and prefill_cancel:
            if (not cancelling or f.get("phase") != "before_headers" or f.get("shutdown") != "1"
                    or counts.get("shutdown_confirmed")):
                failed.add("cancel_scope")
            else:
                counts["shutdown_confirmed"] = True
        if event == "hip_module":
            status = f.get("status")
            if status not in ("verified", "missing", "multiple", "unavailable", "mismatch"):
                status = "invalid"
            duplicate = "hip_module_status" in counts
            counts.setdefault("hip_module_status", status)
            if (generation not in FROM_G79 or chats or duplicate
                    or status != "verified" or not re.fullmatch(r"[a-f0-9]{64}", f.get("sha256", ""))):
                failed.add("loaded_hip")
            else:
                counts["loaded_hip_sha256"] = f["sha256"]
        if event == "completed":
            interrupted = (cancelling and f.get("path") == CHAT and f.get("outcome") == "disconnected"
                           and f.get("finish") == "cancelled" and "error_code" not in f)
            if not interrupted and ("error_code" in f or f.get("outcome") in ("disconnected", "stream_error")
                    or f.get("finish") in ("cancelled", "error") or (_number(f, "status") or 0) >= 400):
                failed.add("request_error")
            if counting and f.get("path") == COUNT:
                if f.get("method") != "POST" or f.get("status") != "200" or f.get("outcome") != "completed":
                    failed.add("count_completion")
                counts["count_completions"] += 1
            if f.get("path") != CHAT:
                continue
            if not chats or "forward" not in chats[-1] or "done" in chats[-1]:
                failed.add("unexpected_completion")
                continue
            chats[-1]["done"] = True
            if prefill_cancel and interrupted:
                # A cut before headers can have no generated tokens and no
                # native timing/acceptance row. It is never a speed sample.
                if (f.get("method") != "POST" or f.get("status") not in ("200", "499")
                        or f.get("generated_tokens") != "0"
                        or any(f.get(k, "0") != "0" for k in ("draft_rounds", "draft_proposed", "draft_accepted"))
                        or chats[-1].get("draft_sources") or chats[-1].get("verify_costs")
                        or not chats[-1].get("prefill_passes")):
                    failed.add("cancel_evidence")
                counts["requests"].append(dict(finish="cancelled", generated_tokens=_number(f,"generated_tokens"),
                                               input_tokens=chats[-1].get("count", {}).get("input_tokens"),
                                               prefill_passes=chats[-1].get("prefill_passes", {})))
                if generation in FROM_G80:
                    filter80.finish(chats[-1], counts["requests"][-1], failed)
                counts["chats"] += 1
                continue
            if f.get("method") != "POST" or f.get("status") != "200":
                missing.add("regular_stop")
            if cancelling:
                if not interrupted:
                    failed.add("cancel_unconfirmed")
            elif f.get("outcome") != "completed" or f.get("finish") not in ("stop", "stop_sequence"):
                missing.add("regular_stop")
            _request(f, chats[-1], counts, generation, missing, failed)
            if generation in FROM_G80:
                filter80.finish(chats[-1], counts["requests"][-1], failed)
            if generation in FROM_G73:
                _check_native(chats[-1], counts["requests"][-1], measure, cancelling, missing, failed, plain89=plain89)
        if event == "nano_q8_80":
            if generation not in FROM_G80:
                failed.add("native_generation")
            # Warm-up dispatches are distinguishable from measured requests.
            active = chats and "forward" in chats[-1] and "done" not in chats[-1]
            q8_marker(f, counts, failed, len(chats) if active else 0)
        if event in NATIVE_EVENTS:
            if event == "nano_filter80" and generation not in FROM_G80:
                failed.add("native_generation")
                continue
            if event.endswith("79") and generation not in FROM_G79:
                failed.add("native_generation")
            if generation not in FROM_G73 or not chats or "forward" not in chats[-1] or "done" in chats[-1]:
                failed.add("native_order")
            else:
                if generation in FROM_G80:
                    filter80.record(event, f, chats[-1], counts, failed)
                if event != "nano_filter80":
                    if generation in (86, 87, 88) and event == "nano_cost79":
                        pair = chats[-1].pop("_pending86", None)
                        if pair is not None and pair != (f.get("source"), _number(f, "rows")):
                            failed.add("verify_pair86")
                    signature = record_native(event, f, chats[-1], counts, failed)
                    if generation in FROM_G81 and measure and event in ("nano_cost79", "nano_drafts"):
                        # NanoFeedback73::Finish emits both lines serially for p>0.
                        # Keep at most one validated tuple and never export it.
                        pending = chats[-1].pop("_pending83", None)
                        if event == "nano_cost79":
                            if pending is not None:
                                missing.add("draft_pair83")
                            if signature is not None:
                                chats[-1]["_pending83"] = signature
                        elif pending is None:
                            missing.add("draft_pair83")
                        elif pending != signature:
                            failed.add("draft_pair83")
        if event in ("nano_mtp", "nano_lookup"):
            # First execution per native branch is logged once per process.
            # The aggregate draft counters alone also include context lookup.
            if generation not in FROM_G72 or not chats or "forward" not in chats[-1] or "done" in chats[-1]:
                failed.add("draft_order")
            elif event == "nano_mtp":
                sources = counts.setdefault("mtp_sources", [])
                if f.get("source") not in ("top", "lanes") or f["source"] in sources:
                    failed.add("mtp_source")
                else:
                    sources.append(f["source"])
                    if generation in FROM_G73:
                        chats[-1].setdefault("mtp_first_dispatch", []).append(f["source"])
            elif f.get("hit") != "1" or "lookup_hit" in counts:
                failed.add("lookup_source")
            else:
                counts["lookup_hit"] = True
        if event == "nano_vision":
            encoded = _number(f, "encoded")
            if (generation not in FROM_G72 or not chats or "forward" not in chats[-1] or "done" in chats[-1]
                    or chats[-1]["index"] not in ((0, 1, 2) if agent_run else (1, 2)) or "vision_encoded" in chats[-1] or encoded != 1):
                failed.add("vision_order")
            else:
                chats[-1]["vision_encoded"] = encoded
        if event == "chat_options":
            if studio85:
                required = dict(temperature="1@request", top_p="1@request", top_k="0@request",
                                min_p="0.01@request", presence_penalty="1@request",
                                repeat_penalty="1@request", frequency_penalty="0@request",
                                enable_thinking="1", effort="high")
                if (len(f) != len(pairs) or any(f.get(k) != v for k, v in required.items())
                        or "reasoning_budget_tokens" in f or "thinking_budget_tokens" in f):
                    failed.add("studio_options")
            elif (generation in FROM_G72 or calibration is not None) and (
                    f.get("temperature") != "0@request" or f.get("enable_thinking") != "0"
                    or f.get("reasoning_budget_tokens") != "0@request"):
                failed.add("comparison_options")
            if not chats or "options" in chats[-1] or "forward" in chats[-1]:
                failed.add("unexpected_options")
            else:
                chats[-1]["options"] = True
        if event not in ("adapter_input", "chat_forward", "chat_end", "field_idle",
                         "memory", "memory_window", "memory_summary"):
            continue
        if summary:
            failed.add("after_summary")
        ts = _number(f, "unix_ms")
        if event != "memory_window" and not ts:
            missing.add("unix_ms")
            continue
        if event == "adapter_input":
            if counting and f.get("route") == "v1_chat_completions_input_tokens":
                if chats or "engine_contract" not in seen:
                    failed.add("calibration_order")
                counts["calibration_requests"] += 1
                continue
            if (f.get("route") != "v1_chat_completions" or idle_begin is not None
                    or "engine_contract" not in seen or (chats and "end" not in chats[-1])):
                failed.add("unexpected_request")
            chats.append(dict(start=ts, index=len(chats)))
        elif event in ("chat_forward", "chat_end"):
            key = "forward" if event == "chat_forward" else "end"
            prev = "start" if key == "forward" else "forward"
            if not chats or key in chats[-1] or prev not in chats[-1] or ts < chats[-1][prev]:
                failed.add("chat_order")
            else:
                chats[-1][key] = ts
        elif event == "field_idle":
            if (not chats or "end" not in chats[-1] or ts < chats[-1]["end"]
                    or ("begin" in f) == ("end" in f)):
                failed.add("idle_order")
            elif f.get("begin") == "1" and idle_begin is None:
                idle_begin = ts
            elif f.get("end") == "1" and idle_begin is not None and idle_end is None and ts >= idle_begin:
                idle_end = ts
            else:
                failed.add("idle_order")
        else:
            phase = f.get("phase")
            n = _number(f, "samples")
            if phase == "prepare" and counting:
                # The watch can coalesce very short count calls. Check every
                # observed window, but do not infer one sample per request.
                paired.setdefault("prepare", 0)
                if chats and event == "memory":
                    failed.add("calibration_order")
            elif phase not in ("load", "ready", "chat", "idle"):
                missing.add("memory_record")
                continue
            if not n:
                missing.add("memory_record")
                continue
            _metrics(f, counts, failed, missing)
            if event == "memory" and phase == "chat" and "initial_shared_mib" not in counts:
                counts["initial_shared_mib"] = _number(f, "gpu_shared_mib")
            if event == "memory_window":
                if n > 61:
                    failed.add("window_size")
                if phase != active_phase or windows + n < samples:
                    failed.add("window_order")
                windows += n
                bucket = phases.setdefault(phase, {})
                if generation in FROM_G81:
                    handles81(bucket, f, n)
                    bucket["window_samples81"] = bucket.get("window_samples81", 0) + n
                for key in ("min_gpu_dedicated_mib", "max_gpu_dedicated_mib", "max_gpu_shared_mib",
                            "min_ram_free_mib", "min_commit_free_mib"):
                    value = _number(f, key)
                    if value is not None:
                        fn = min if key.startswith("min_") else max
                        bucket[key] = fn(bucket.get(key, value), value)
                if phase in paired and generation in FROM_G70:
                    low = _number(f, "min_gpu_dedicated_mib")
                    high = _number(f, "max_gpu_dedicated_mib")
                    if low is None:
                        missing.add("dedicated_floor")
                    elif high is not None and low > high:
                        failed.add("counter_range")
                    elif plan and all(plan) and low < sum(plan) // (1 << 20):
                        # Windows counters are truncated to whole MiB. A low
                        # reading contradicts the expected footprint. A high
                        # reading cannot prove which allocations are resident.
                        missing.add("below_weight_footprint")
                if phase == "idle":
                    idle_windows += 1
                if phase in paired:
                    if _number(f, "gpu_pairs") != n:
                        missing.add("gpu_pairs")
                    paired[phase] += n
                continue
            ids = (_number(f, "pid"), _number(f, "adapter_pid"))
            if not all(ids) or (process and ids != process) or (last_ts and ts < last_ts):
                failed.add("mixed_memory")
            process, last_ts = ids, ts
            if event == "memory_summary":
                if generation in FROM_G81 and f.get("pal_override81") in PAL_LABELS81:
                    counts["pal_override81"] = f["pal_override81"]
                summary = True
                if "phase_overlaps" in f:
                    counts["phase_overlaps"] = _number(f, "phase_overlaps")
                    if counts["phase_overlaps"] is None:
                        missing.add("overlap_count")
                    elif counts["phase_overlaps"] and "peak_since_ready_mib" not in f:
                        # The last overlap may postdate the last heartbeat.
                        # Only the full-run maximum is safe for escalation.
                        counts.pop("peak_since_ready_mib", None)
                if n != windows or n < samples:
                    missing.add("summary_count")
                continue
            # A still open 15 s window cannot contain more than 60 polls
            # at 250 ms spacing (the next poll flushes before recording).
            if n - windows > 60:
                missing.add("window_gap")
            if memory and phase == active_phase and phase in paired:
                # The adapter's own stale-reading limit is five seconds.
                if ts - memory[-1][0] > (n - samples) * 5000:
                    missing.add("sparse_samples")
            if n <= samples or n <= windows:
                failed.add("memory_order")
            if phase != active_phase:
                # A phase transition flushes all preceding windows and logs the
                # first sample immediately. Window timestamps are not inferred.
                if n != windows + 1:
                    missing.add("window_boundary")
                if (phase == "load" and active_phase) or (phase == "ready" and chats):
                    failed.add("mixed_session")
                if phase == "idle":
                    idle_windows = 0
                active_phase = phase
            samples = n
            memory.append((ts, phase))

    studio_long = (studio85 and generation in (86, 87, 88) and context == 131072 and calibration is not None
                   and long_test is None and cancel_index is None)
    if studio85 and (generation not in (85, 86, 87, 88) or (not studio_long and (context != 8192 or counting))
                     or live or len(chats) != 1
                     or paths85.get("compact") != 1 or paths85.get("full", 0) > 1):
        failed.add("studio_sampling_unverified")
    if paths88:
        if pending_gpu88 is not None:
            paths88["gpu_pair_error"] = True
        counts["native88"] = dict(scope="log", **paths88)
        if generation != 88:
            failed.add("mixed_session")
    if paths87:
        counts["native87"] = dict(scope="log", **paths87)
        if paths87.get("invalid"):
            failed.add("native87_marker")
    if paths86:
        counts["native86"] = dict(scope="log", **paths86)
    if plain89:
        if (not studio85 or not measure or generation != 88 or cancel_index is not None
                or paths88.get("mode") not in profile88.PLAIN or paths87
                or paths86 != {"launch_top32":1} or not counts.get("draft_rounds")
                or any(k in counts for k in ("draft_sources","verify_costs","fast81"))):
            failed.add("plain89_evidence")
    elif generation in (86, 87, 88) and (studio85 or "total" in paths86) and cancel_index is None:
        if not paths86.get("total") or paths86["total"]["rounds"] != sum(
                cell["rounds"] for cell in counts.get("verify_costs", {}).values()):
            missing.add("verify_coverage86")
        elif studio85 and not summary86(paths86):
            failed.add("native86_marker")
        elif studio85 and not summary86(paths86)["sampled_decisions"]:
            missing.add("studio_sampled86")
    if paths85:
        counts["native85"] = dict(scope="log", **paths85)
        if generation not in (85, 86, 87, 88):
            failed.add("mixed_session")
        if "invalid" in paths85:
            failed.add("nano_minp85")
    if paths84:
        counts["native84"] = dict(scope="log", **paths84)
        if generation not in (84, 85, 86, 87, 88):
            failed.add("mixed_session")
        if "invalid" in paths84:
            failed.add("nano_decode84")
    if paths83:
        counts["native83"] = dict(scope="log", **paths83)
        if generation not in (83, 84, 85, 86, 87, 88):
            failed.add("mixed_session")
    if (generation in (82, 83, 84, 85, 86, 87, 88) or budget_events) and "load" in counts:
        import cache73
        if generation not in (82, 83, 84, 85, 86, 87, 88) or cache73.budget_key82(counts) is None:
            failed.add("cache_budget82")
    if generation in FROM_G80:
        filter80.close(chats, failed)
        counts["retention80"] = retention.report()
    if prefill_cancel and calibration is not None:
        import compare71
        first = counts["requests"][0] if counts["requests"] else {}
        submitted = sum(v["rows"] for v in first.get("prefill_passes", {}).values())
        if (type(calibration) is not int or not 1 <= calibration <= compare71.MAX_COUNTS
                or counts["calibration_requests"] != calibration or counts["count_completions"] != calibration + 2
                or first.get("input_tokens") != compare71.TARGET or not 0 < submitted <= compare71.TARGET):
            failed.add("cancel_calibration")
    elif calibration is not None:
        _compare(counts, calibration, failed, missing, studio_long=studio_long)
    if long_test is not None:
        _long_run(counts, long_test, failed, missing)
    if not plain89 and generation in FROM_G81 and measure and counts.get("draft_rounds") and "fast81" not in counts:
        missing.add("host81")
    if generation in FROM_G79 and measure and "loaded_hip_sha256" not in counts:
        missing.add("loaded_hip")
    if not generation:
        missing.add("engine_identity")
    if (generation in FROM_G70 and joint != "1") or (generation == 69 and joint == "1"):
        failed.add("joint_nano_plan")
    if not prefill_cancel and generation in FROM_G72 and not counts.get("mtp_sources"):
        missing.add("mtp_execution")
    if generation in FROM_G71:
        # WeightLoader::kStaging + sizeof(int), checked on 3eeeacf6 and 9f626137 on Windows x64.
        if not counts.get("capacity_check") or not counts.get("hip_runtime_verified"):
            failed.add("engine_capabilities")
        if plan and counts["staging_bytes"] != (1 << 30) + 4:
            failed.add("staging_bytes")
        _gate("upload_gate", counts.get("total_bytes"), counts, failed, missing)
        _gate("capacity_gate", counts.get("capacity_plan", {}).get("gpu_bytes"), counts, failed, missing)
        if not slot:
            missing.add("slot_contract")
        if "capacity_plan" not in counts:
            missing.add("capacity_plan")
        if "elapsed_ms" not in counts.get("load", {}):
            missing.add("load_completed")
    if prefill_cancel:
        if (generation not in FROM_G79 or len(chats) != 2 or not counts.get("shutdown_confirmed") or
                len(counts["requests"]) != 2 or counts["requests"][0].get("finish") != "cancelled" or
                counts["requests"][1].get("finish") not in ("stop", "stop_sequence")):
            failed.add("prefill_cancel_evidence")
    elif cancel_index is not None and (generation not in FROM_G71 or not 0 < cancel_index < len(chats)):
        failed.add("cancel_unconfirmed")
    if generation in FROM_G70 and not plan:
        missing.add("nano_plan")
    missing.update(expected.keys() - seen)
    for phase, total in paired.items():
        counts[phase + "_samples"] = total
        if not total:
            missing.add(phase + "_window")
    for bucket in phases.values():
        if "handles81" in bucket and bucket["handles81"]["samples"] != bucket.get("window_samples81"):
            bucket["handles_incomplete81"] = True
    _coverage(chats, memory, idle_begin, idle_end, idle_windows, idle_seconds, counts, failed, missing, live)
    return dict(verdict="fail" if failed else "incomplete" if missing else "pass",
                reasons=sorted(failed | missing), phases=phases, **counts)
