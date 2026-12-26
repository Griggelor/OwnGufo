"""Local G69/G70 Nano field check. Only bounded counters and fixed reason codes leave here."""
import re

# The G69 watcher logs on phase changes and every 15 s, sampling at 250 ms.
# Allow two seconds of scheduler jitter, including at the edges of a phase.
MAX_GAP_MS = 17000
CHAT = "/v1/chat/completions"


def _number(fields, key):
    raw = fields.get(key, "")
    if re.fullmatch(r"[0-9]{1,20}", raw) and int(raw) < 2**64:
        return int(raw)
    return None


def _metrics(f, counts, failed, missing):
    phase, event = f["phase"], f["event"]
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


def _coverage(chats, memory, idle_begin, idle_end, idle_windows, idle_seconds, counts, failed, missing):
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


def evaluate(lines, *, context=8192, idle_seconds=60):
    """Check one continuous, serial chat run, including the runner's idle markers."""
    if type(context) is not int or context <= 0 or type(idle_seconds) is not int or idle_seconds <= 0:
        raise ValueError("Positive integer context and idle_seconds required")
    failed, missing = set(), set()
    counts = dict(chats=0, generated_tokens=0, draft_rounds=0, draft_proposed=0, idle_ms=0,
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
    order = list(expected)
    seen = set()
    generation = plan = None
    joint = None
    process = last_ts = idle_begin = idle_end = None
    samples = windows = 0
    summary = False
    chats, memory = [], []
    paired = {"chat": 0, "idle": 0}
    phases = {}
    active_phase = None
    idle_windows = 0
    for line in lines:
        identity = re.search(r"(?:^|\s)engine=(\S+) sha256=\S+ profile=(\S+)", line)
        if identity:
            if generation is not None or "adapter_capabilities" not in seen or "nano_upload" in seen:
                failed.add("mixed_session")
            generation = {"OwnGufo-G69-fbb2a8cb": 69, "OwnGufo-G70-cb2674bb": 70}.get(identity[1])
            if (not generation or identity[2] != "gufo-nano"
                    or not re.search(rf"\bdraft=mtp, vision=on, context={context}(?:\s|$)", line)):
                failed.add("engine_identity")
            counts["generation"] = generation
        if "Windows memory guard" in line or "Missing live Windows memory counters" in line:
            failed.add("guard_unavailable")
        if "client disconnected or invalid response" in line:
            failed.add("runtime_error")
        if "event=" not in line:
            if "[ERROR]" in line:
                failed.add("runtime_error")
            continue
        pairs = re.findall(r"(?:^|\s)(\w+)=([^\s]*)", line)
        f = dict(pairs)
        event = f.get("event", "").rstrip(":")
        if len(pairs) != len(f):
            failed.add("duplicate_field")
        # Readiness polling receives HTTP 503 while the native model loads.
        if (event == "completed" and "engine_contract" not in seen and f.get("method") == "GET"
                and f.get("path") in ("/ready", "/health") and f.get("status") == "503"):
            continue
        if "[ERROR]" in line:
            failed.add("runtime_error")
        if event in ("memory_stop", "gpu_wait_gave_up", "adapter_incomplete", "adapter_drain_timeout"):
            failed.add(event)
        if event == "strict_vram" and (f.get("result") not in ("allow", "device")
                                      or f.get("status", "0") != "0"):
            failed.add("strict_vram")
        if event == "memory_stop" or (event == "strict_vram" and
                (f.get("result") in ("deny", "failed") or f.get("phase") == "nano_plan")):
            key = "upload_gate" if event == "strict_vram" and f.get("result") == "allow" else "stop_details"
            row = dict(event=event)
            for name in ("bytes", "status", "hip_free", "hip_dedicated_free", "local_free", "usable",
                         "host_free", "hip", "dxgi", "dedicated", "host"):
                value = _number(f, name)
                if value is not None:
                    row[name] = value
            for name, allowed in (("result", ("allow", "deny", "failed")),
                                  ("phase", ("load", "ready", "chat", "idle", "nano_plan", "weight_plan",
                                             "weights", "device", "pages", "AllocateDeviceOrManaged")),
                                  ("reason", ("ram", "commit", "shared", "monitor", "device", "unknown",
                                              "gpu_unknown", "host_unknown"))):
                if f.get(name) in allowed:
                    row[name] = f[name]
            counts.setdefault(key, row)
        if event == "expert_placement" and (f.get("mode") != "resident"
                                             or f.get("allocation_fallback", "0") != "0"):
            failed.add("placement_conflict")
        if event == "engine_capabilities":
            joint = f.get("joint_nano_plan")
        if event == "nano_plan":
            if generation != 70 or plan or "nano_upload" in seen:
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
        if event in expected:
            if event in seen or chats or idle_begin is not None:
                failed.add("mixed_session")
            if seen.intersection(order[order.index(event) + 1:]):
                failed.add("startup_order")
            seen.add(event)
            if not expected[event].items() <= f.items():
                failed.add(event)
            if event == "nano_upload":
                for key in ("trunk_bytes", "mtp_bytes"):
                    counts[key] = _number(f, key)
                    if not counts[key]:
                        failed.add("arena_size")
                if plan and plan != (counts["trunk_bytes"], counts["mtp_bytes"]):
                    failed.add("arena_mismatch")
        if event == "completed":
            if ("error_code" in f or f.get("outcome") in ("disconnected", "stream_error")
                    or f.get("finish") in ("cancelled", "error") or (_number(f, "status") or 0) >= 400):
                failed.add("request_error")
            if f.get("path") != CHAT:
                continue
            if not chats or "forward" not in chats[-1] or "done" in chats[-1]:
                failed.add("unexpected_completion")
                continue
            chats[-1]["done"] = True
            if (f.get("method") != "POST" or f.get("status") != "200" or f.get("outcome") != "completed"
                    or f.get("finish") not in ("stop", "stop_sequence")):
                missing.add("regular_stop")
            for key in ("generated_tokens", "draft_rounds", "draft_proposed"):
                value = _number(f, key)
                if value:
                    counts[key] += value
                else:
                    missing.add(key)
            counts["chats"] += 1
        if event == "chat_options":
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
            if (f.get("route") != "v1_chat_completions" or idle_begin is not None
                    or "engine_contract" not in seen or (chats and "end" not in chats[-1])):
                failed.add("unexpected_request")
            chats.append(dict(start=ts))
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
            if not n or phase not in ("load", "ready", "chat", "idle"):
                missing.add("memory_record")
                continue
            _metrics(f, counts, failed, missing)
            if event == "memory_window":
                if n > 61:
                    failed.add("window_size")
                if phase != active_phase or windows + n < samples:
                    failed.add("window_order")
                windows += n
                bucket = phases.setdefault(phase, {})
                for key in ("min_gpu_dedicated_mib", "max_gpu_dedicated_mib", "max_gpu_shared_mib",
                            "min_ram_free_mib", "min_commit_free_mib"):
                    value = _number(f, key)
                    if value is not None:
                        fn = min if key.startswith("min_") else max
                        bucket[key] = fn(bucket.get(key, value), value)
                if phase in paired and generation == 70:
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
                summary = True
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

    if not generation:
        missing.add("engine_identity")
    if (generation == 70 and joint != "1") or (generation == 69 and joint == "1"):
        failed.add("joint_nano_plan")
    if generation == 70 and not plan:
        missing.add("nano_plan")
    missing.update(expected.keys() - seen)
    for phase, total in paired.items():
        counts[phase + "_samples"] = total
        if not total:
            missing.add(phase + "_window")
    _coverage(chats, memory, idle_begin, idle_end, idle_windows, idle_seconds, counts, failed, missing)
    return dict(verdict="fail" if failed else "incomplete" if missing else "pass",
                reasons=sorted(failed | missing), phases=phases, **counts)
