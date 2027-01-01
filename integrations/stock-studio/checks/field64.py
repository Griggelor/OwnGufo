"""Summarize Studio logs locally. Emit only known counters, never prompt data or file paths."""
import json
from pathlib import Path
import re
import sys

# The source checkout keeps this program in checks/. The isolated portable
# interpreter already points at Adapter/runtime. Never use a log's directory.
if __name__ == "__main__" and Path(__file__).name == "field64.py":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from field70 import NATIVE_EVENTS, record_native, q8_marker, observe83, observe84, observe85, observe86, summary86
from filter80 import COUNTERS, LAYERS, WIDTH, RECOVERY
from retention80 import Retention
from metrics79 import HOST81
from memory_watch import handles81, PAL_LABELS81
from cache73 import budget_key82

PLAN_PHASES81 = " ".join(
    key for side, phases in (
        ("device", "conversion mtp_split vision_upload ready prefill prefill_vision"),
        ("host", "weight_upload vision_upload ready_disk prefill_disk promotion ready_resident "
                 "prefill_resident prefill_resident_if_cache_kept"))
    for phase in phases.split()
    for key in (f"{side}_{phase}_subset_bytes", f"reference_{side}_{phase}_excess_bytes"))

GUARDS = {"strict_vram": ("allow", "device"), "memory_preflight": ("pass",),
          "capacity_plan": ("allow",), "memory_stop": ()}

INTERVAL = re.compile(
    r"expert cache interval: ([\d.]+)% route hits, ([\d.]+) MiB read/token .*?, "
    r"([\d.]+) ms host wait/token \(([\d.]+) routes, ([\d.]+) reads\), "
    r"([\d.]+) GiB allocated, (\d+) tokens")
PLACEMENT = "needed_mib available_mib dedicated_free_mib budget_left_mib host_mib session_mib vision_extra_mib trunk_mib allocation_fallback"
PERFORMANCE = ("prompt_tokens prefill_tokens cached_tokens generated_tokens prefill_tps decode_tps "
               "ttft_ms duration_ms cache_restore_ms draft_accepted draft_proposed draft_rounds acceptance_pct "
               "lookup_proposed lookup_accepted cache_captures cache_captured_capacity_bytes cache_global_ledger_bytes "
               "common_prefix_tokens nearest_checkpoint_tokens cache_snapshot_bytes cache_disk_queued_bytes "
               "queue_ms shared_prefix_wait_ms queue_depth resident_at_admission batch_width")


def counters(fields, keys):
    result = {}
    for k in keys.split():
        v = fields.get(k, "")
        if re.fullmatch(r"[0-9]{1,16}(?:\.[0-9]{1,10})?", v):
            result[k] = float(v) if "." in v else int(v)
    return result


def model_need(fields):
    # #2560 reports a historical difference. #2597 can report a bound.
    # Preserve the kind and value without inferring placement from either.
    row = {"kind": fields["kind"]}
    for key in ("announced_mib", "held_mib", "weights_mib", "managed_mib", "buffers_mib",
                "state_mib", "host_mib", "growth_mib", "flexible_mib", "error_mib", "difference_mib"):
        value = fields.get(key, "")
        pattern = r"-?[0-9]{1,14}" if key == "difference_mib" else r"[0-9]{1,14}"
        if re.fullmatch(pattern, value):
            row[key] = int(value)
    return row


def _filter_record(fields, native, issues):
    """Validate a standalone marker, without joining passes across log sessions."""
    values = {}
    recovery = RECOVERY if any(key in fields for key in RECOVERY) else ()
    for key in ("rows", "enabled", *COUNTERS, *recovery):
        raw = fields.get(key, "")
        if not re.fullmatch(r"0|[1-9][0-9]{0,8}", raw):
            issues.add("filter80_marker")
            return
        values[key] = int(raw)
    mode = values.pop("enabled")
    rows = values["rows"]
    groups, sent, checks, overflow, rejected = (values[k] for k in COUNTERS)
    # The adapter's 262144 limit keeps p0 below the switch to 256-row groups.
    # Within each active layer all submitted groups need one grouped check.
    chunks = (rows + WIDTH - 1) // WIDTH
    if (fields.get("stage") != "checked" or mode > 1 or not 1 <= rows <= 32768
            or groups not in (0, chunks * LAYERS) or groups != sent + rejected
            or overflow > sent or checks > sent or (not mode and checks != sent)
            or (mode and (checks > LAYERS or sent > checks * chunks))):
        issues.add("filter80_marker")
        return
    if recovery:
        reads, selective, retained = (values[k] for k in recovery)
        if not (selective <= reads <= min(4, overflow)
                and selective <= retained <= (WIDTH - 1) * selective):
            issues.add("filter80_marker")
            return
    bucket = native.setdefault("filter80", {}).setdefault("grouped" if mode else "single", {})
    for key, value in dict(values, passes=1, saved_checks=sent-checks).items():
        bucket[key] = bucket.get(key, 0) + value


def _media_ranges(images, covered, size=None):
    if not 1 <= images <= 32 or covered > 128 << 20:
        return False
    # Match the original 256 KiB range policy or the bounded medium-body
    # path. Only media_read80 carries the original, pre-rewrite body size.
    old = images * 262144 <= covered
    medium = max(images * 131072, 5 << 18) <= covered <= (4 << 20) - images * 9
    if size is None:
        return old or medium
    if not (1 << 20) <= size <= (128 << 20) or not images * 9 <= size - covered <= size//2:
        return False
    return (old and size - covered <= 1 << 20) or (medium and (5 << 19) <= size <= (4 << 20))


def host_evidence82(safety, plans, summaries, ambiguous, *, generation=None):
    """Keep admission, optional backing and observed low water marks separate."""
    data = {}
    seen = set()
    budget = {}
    capacity = None
    terminal = []
    qwen = configured = None
    prepared = False
    for row in safety:
        event = row["event"]
        if event in ("nano_budget82", "nano_host82", "nano_cache82", "capacity_plan", "memory_preflight", "configured", "qwen_budget82"):
            ambiguous |= event in seen
            seen.add(event)
        if event in ("nano_budget82", "nano_host82", "nano_cache82") or (event == "configured" and budget):
            budget.update({k:v for k,v in row.items() if k != "event"})
        if event == "qwen_budget82":
            qwen = row
        if event == "configured":
            configured = row
        if event in ("backing_prepared", "backing_grown"):
            prepared = True
        if event == "capacity_plan":
            capacity = row if row.get("result") == "allow" and row.get("profile") == "nano" else None
            if row.get("result") == "deny" and row.get("reason") == "host":
                terminal.append("native_host")
        if event == "memory_preflight" and row.get("result") == "blocked":
            terminal.append("preflight")
        if event == "memory_stop":
            if row.get("action") == "already_exited":
                data["counter_after_exit"] = True
            elif row.get("action") in ("requested", "job_cleanup"):
                terminal.append("guard_" + row.get("reason", "unknown"))
        if event == "backing_prepared" and row.get("backing") == "host_pages":
            if "committed_bytes" in row:
                data["prepared_host_bytes"] = row["committed_bytes"]
    if qwen is not None:
        # Only confirm the cache configuration reported by one native start.
        # An offline plan, missing counters or actual backing are insufficient.
        zero = ("capacity_bytes", "disk_capacity_bytes", "disk_backing_bytes")
        data["qwen_cache_confirmed_off"] = bool(
            qwen.get("offline") == 0 and qwen.get("selected_mib") == 0 and
            len(plans) == 1 and plans[0].get("checkpoint_bytes") == "off" and
            plans[0].get("profile") in ("gufo-qwen4-q4", "gufo-qwen4-q8") and
            configured and configured.get("ram_cache") == "off" and not prepared and
            all(type(configured.get(k)) is int and configured[k] == 0 for k in zero))
    if not (data or terminal or budget):
        return None
    if ambiguous or len(terminal) > 1 or len(plans) > 1 or len(summaries) > 1:
        return {"evidence": "ambiguous"}
    if terminal:
        data["stop"] = terminal[0]
    if budget:
        if plans:
            value = plans[0].get("checkpoint_bytes")
            budget["plan_bytes"] = 0 if value == "off" else value
        plan = plans[0] if plans else {}
        key = budget_key82(dict(cache_budget82=budget, capacity_plan=capacity, generation=generation,
                                profile=plan.get("profile"), draft=plan.get("draft")))
        data["budget_consistent"] = key is not None
        if key is not None:
            data.update(requested_mib=key[0], floor_mib=key[1], selected_bytes=key[2], backing_limit_bytes=key[3])
    return data


# G82R3 writes untagged stderr records across sessions and threads. Never
# associate them with individual HTTP requests or infer missing final slices.
NATIVE82 = {"qwen_vision82", "qwen_rows82", "qwen_borrow82", "qwen_verify82", "cache_registration82"}


def _uint82(fields, names):
    values = {}
    for key in names.split():
        raw = fields.get(key, "")
        if not re.fullmatch(r"0|[1-9][0-9]{0,19}", raw) or int(raw) >= 1 << 64:
            return {}
        values[key] = int(raw)
    return values


def _registration82(fields, report):
    result = fields.get("result")
    reason = fields.get("reason")
    status = _uint82(fields, "hip_status").get("hip_status")
    size = _uint82(fields, "bytes").get("bytes")
    phase = fields.get("phase")
    required = {"same": {"bytes"}, "held": {"bytes"}, "retained": {"reason"},
                "denied": {"reason", "hip_status"}, "fatal": {"reason", "hip_status", "phase", "exit"}}
    if fields.keys() & {"reason", "hip_status", "bytes", "phase", "exit"} != required.get(result):
        return False
    if result in ("same", "held") and size:
        key = result
    elif result == "retained" and reason == "reservation":
        key = result
    elif status is None or status >= 1 << 31:
        return False
    elif result == "denied" and (reason == "address" or reason == "register" and status):
        key = "denied_" + reason
    elif (result == "fatal" and reason == "unregister" and phase in ("release", "rollback")
          and status and fields.get("exit") == "82"):
        key = "fatal_" + phase
    else:
        return False
    row = report.setdefault("registration", {}).setdefault(key, dict(count=0))
    row["count"] += 1
    if result in ("same", "held"):
        row["max_bytes"] = max(size, row.get("max_bytes", 0))
    if result in ("denied", "fatal"):
        row["last_hip_status"] = status
    if result == "fatal":
        row["exit"] = 82
    return True


def _record82(event, fields, report):
    if event == "cache_registration82":
        return _registration82(fields, report)
    if event == "qwen_borrow82":
        # Power-of-two milestones are cumulative per process, not increments.
        hits = _uint82(fields, "hits").get("hits")
        if not hits or hits & (hits - 1):
            return False
        report["borrow_hits_lower_bound"] = max(hits, report.get("borrow_hits_lower_bound", 0))
    elif event == "qwen_rows82":
        v = _uint82(fields, "slots row_bytes pairing")
        slots = v.get("slots")
        if (not slots or slots & (slots-1) or not v["row_bytes"] or slots*v["row_bytes"] >= 1 << 64
                or v["pairing"] != int(slots > 1)):
            return False
        row = report.setdefault("rows", dict(tables=0, paired_tables=0, max_slots=0, max_row_bytes=0))
        row["tables"] += 1
        row["paired_tables"] += v["pairing"]
        row["max_slots"] = max(row["max_slots"], slots)
        row["max_row_bytes"] = max(row["max_row_bytes"], v["row_bytes"])
    elif event == "qwen_vision82":
        v = _uint82(fields, "images patches padded scratch_bytes upload_bytes prior_upload_bytes")
        if not v:
            return False
        n, patches, padded = v["images"], v["patches"], v["padded"]
        # Each image contains 2x2 merge cells, independently padded to 64.
        # The old offset includes a guard page. The new buffer also has to
        # hold the entire position array, even for many tiny images.
        pixels = patches * 768
        limit = 16 << 20
        prior = min(limit, ((pixels+4095)//4096 + 1)*4096)
        upload = v["upload_bytes"]
        if not (n and 4*n <= patches <= padded <= (65536 if n == 1 else 8192)
                and patches % 4 == padded % 64 == 0 and 64*n <= padded <= patches + 60*n
                and v["prior_upload_bytes"] == prior
                and min(limit, max(4*padded, (pixels+n-1)//n)) <= upload <= min(limit, pixels)
                and (upload == 4*padded or upload == limit or
                     upload % 3072 == 0 and upload <= pixels - 3072*(n-1))
                and v["scratch_bytes"] > pixels and v["scratch_bytes"] % 4096 == 0):
            return False
        row = report.setdefault("vision", dict(groups=0))
        row["groups"] += 1
        for key, value in v.items():
            if key.endswith("_bytes"):
                row["max_"+key] = max(row.get("max_"+key, 0), value)
            else:
                row[key] = row.get(key, 0) + value
    elif event == "qwen_verify82":
        v = _uint82(fields, "sampled rounds proposed selected neural copied forced kept accepted "
                    "above_three accepted_above_three host_prepare_us host_forward_us host_finish_us")
        if not v:
            return False
        n, wide, excess = v["neural"], v["above_three"], v["accepted_above_three"]
        accepted, kept = v["accepted"], v["kept"]
        # Each completed round retains an anchor. Copy and grammar suffixes
        # can increase kept beyond the accepted neural prefix.
        if not (v["sampled"] <= 1 and v["rounds"] == 64
                and accepted <= n <= v["selected"] <= v["proposed"] <= 64*7
                and max(kept, v["copied"], v["forced"]) <= 64*((1 << 32)-1)
                and 64 + accepted <= kept <= 64 + accepted + v["copied"] + v["forced"]
                and wide <= 64 and 4*wide <= n <= 64*3 + 4*wide
                and excess <= min(4*wide, n - 3*wide, accepted)
                and 3*((excess+3)//4) <= accepted - excess <= 64*3):
            return False
        mode = "sampled" if v.pop("sampled") else "greedy"
        row = report.setdefault("verify", {}).setdefault(mode, dict(slices=0))
        row["slices"] += 1
        for key, value in v.items():
            row[key] = row.get(key, 0) + value
    return True


def summarize(lines):
    import profile87
    native87 = {}
    import profile88
    import media88
    image88 = {}
    native88 = {}
    native82 = {}
    native83, native85, studio85, native86 = {}, {}, {}, {}
    native84, studio84 = {}, {}
    placements, chats, errors, stats = [], [], {}, []
    model_needs = []
    native, issues = {}, set()
    media, reads, wire, scans, history = {}, {}, {}, {}, {}
    retention = Retention(262144)  # Adapter maximum, not a per-request context.
    cache_events = {}
    gpu_wait_gave_up = chat_failures = pending = 0
    incomplete = False
    transport_errors = 0
    cpu = []
    short = prepared = count_only = 0
    memory, plans, options = {}, [], []
    safety = []
    malformed_guards = 0
    ambiguous82 = False
    revisions = set()
    placement_evidence, queue_budgets, queue_policies, engine_contracts = set(), [], [], []
    memory_fields = ("ram_free_mib", "commit_free_mib", "private_mib", "adapter_private_mib",
                     "gpu_dedicated_mib", "gpu_shared_mib")
    sampled, summaries = {}, []
    extrema = [("min_" if i < 2 else "max_") + k for i,k in enumerate(memory_fields)]
    phases = ("load","ready","prepare","chat","idle","direct")
    for line in lines:
        if line.startswith(("G81 engine=", "G82 engine=", "G83 engine=", "G84 engine=", "G85 engine=", "G86 engine=", "G87 engine=", "G88 engine=")):
            revisions.add(int(line[1:3]))
        if "streaming routed experts" in line:
            placement_evidence.add("stream")
        if "expert cache interval:" in line:
            m = INTERVAL.search(line)
            if m:
                stats.append(tuple(map(float, m.groups())))
                placement_evidence.add("stream")
        if "event=" not in line:
            continue
        retention.observe(line)
        pairs = re.findall(r"(?:^|\s)([a-z_][a-z_0-9]*)=(\S*)", line)
        f = dict(pairs)
        event = f.get("event")
        if len(f) != len(pairs) and any(k == "event" and v in (
                "nano_budget82", "nano_host82", "nano_cache82", "qwen_budget82", "memory_plan", "backing_prepared", "backing_grown", "configured")
                for k,v in pairs):
            ambiguous82 = True
        media88.record(image88,line)
        observe83(pairs, native83)
        observe84(pairs, native84)
        observe85(pairs, native85)
        profile87.observe(pairs, native87)
        if profile88.EVENT.search(line):
            try:
                profile88.observe(native88, line)
            except (ValueError, KeyError, TypeError, ArithmeticError, IndexError):
                native88["invalid"] = True
        observe86(pairs, native86)
        if any(k == "event" and v in ("qwen_head85", "media_detail85") for k,v in pairs):
            key = "invalid"
            if pairs == [("event", "qwen_head85"), ("target", "bf16"), ("draft", "q8_0")]:
                key = "qwen_bf16_draft_q8"
            if (pairs == [("event", "media_detail85"), ("reason", f.get("reason"))]
                    and f.get("reason") in ("normalized", "key_escape", "unterminated", "marker", "nonascii",
                                            "control", "escape", "base64", "scanner", "small", "side", "average", "mutable")):
                key = "media_" + f["reason"]
            studio85[key] = studio85.get(key, 0) + 1
        if any(key == "event" and name in ("studio_probe84", "studio_token84", "media_skip84")
               for key, name in pairs):
            marker = " ".join(k+"="+v for k, v in pairs)
            match = re.fullmatch("event=(?:studio_probe84 source=(native|cached)|"
                                 "studio_token84 kind=(control|add_special|other) result=(200|400|other)|"
                                 "media_skip84 reason=(missing|coverage|limit|unsafe|placement))", marker)
            label = "invalid"
            if match:
                label = ("probe_" + match[1] if match[1] else "media_" + match[4]
                         if match[4] else "token_" + match[2] + "_" + match[3])
            studio84[label] = studio84.get(label, 0) + 1
        for marker in sorted({v for k, v in pairs if k == "event" and v in NATIVE82}):
            if len(f) != len(pairs) or not _record82(marker, f, native82):
                invalid = native82.setdefault("invalid", {})
                invalid[marker] = invalid.get(marker, 0) + 1
                if marker == "cache_registration82":
                    malformed_guards += 1
        # Do not let a second event, result or status hide an earlier stop.
        # Treat ambiguous guard lines as failures without retaining raw fields.
        if (len(f) != len(pairs) and any(k == "event" and v in GUARDS for k,v in pairs)
                or event in GUARDS and event != "memory_stop" and
                (f.get("status", "0") != "0" or f.get("result") not in
                 (*GUARDS[event], "deny", "blocked", "failed"))):
            malformed_guards += 1
        if event in ("media_scan84", "media_history86"):
            if event == "media_scan84":
                group, routes, count = scans, ("python", "sse2"), "scans"
            else:
                group, routes, count = history, ("scaffold", "structural"), "requests"
            route = f.get("path")
            numbers = [f.get(k, "") for k in ("images", "uri_bytes")]
            if (route in routes and len(f) == len(pairs)
                    and all(re.fullmatch(r"[1-9][0-9]{0,8}", n) for n in numbers)):
                images, covered = map(int,numbers)
                if _media_ranges(images, covered):
                    totals = group.setdefault(route, {count:0, "images":0, "uri_bytes":0})
                    totals[count] += 1
                    totals["images"] += images
                    totals["uri_bytes"] += covered
                    continue
            group["invalid"] = group.get("invalid", 0) + 1
        if event == "media_read80":
            numbers = [f.get(k, "") for k in ("images", "uri_bytes", "input_bytes")]
            if len(f) == len(pairs) and all(re.fullmatch(r"[1-9][0-9]{0,8}", n) for n in numbers):
                images, covered, size = map(int, numbers)
                if _media_ranges(images, covered, size):
                    for key, n in dict(requests=1, images=images, uri_bytes=covered, input_bytes=size).items():
                        reads[key] = reads.get(key, 0) + n
                    continue
            reads["invalid"] = reads.get("invalid", 0) + 1
        if event == "media_wire81":
            route = f.get("route")
            numbers = [f.get(k, "") for k in ("images", "uri_bytes", "output_bytes")]
            if (route in ("chat", "count", "responses", "response_count", "template", "other")
                    and len(f) == len(pairs) and all(re.fullmatch(r"[1-9][0-9]{0,8}", n) for n in numbers)):
                images, covered, size = map(int, numbers)
                if _media_ranges(images, covered) and covered < size <= 129 << 20:
                    totals = wire.setdefault(route, dict(sends=0, images=0, uri_bytes=0, output_bytes=0))
                    for key, n in dict(sends=1, images=images, uri_bytes=covered, output_bytes=size).items():
                        totals[key] += n
                    continue
            wire["invalid"] = wire.get("invalid", 0) + 1
        if event == "media_json80":
            mode = f.get("mode")
            counts = [f.get(k, "") for k in ("input_bytes", "output_bytes")]
            if (mode in ("chunked", "unchanged", "fallback", "segments") and len(f) == len(pairs)
                    and all(re.fullmatch(r"[1-9][0-9]{0,9}", n) for n in counts)
                    and int(counts[0]) >= 1 << 20
                    and (mode != "unchanged" or counts[0] == counts[1])):
                row = media.setdefault(mode, dict(requests=0, input_bytes=0, output_bytes=0))
                row["requests"] += 1
                row["input_bytes"] += int(counts[0])
                row["output_bytes"] += int(counts[1])
            else:
                media["invalid"] = media.get("invalid", 0) + 1
        if event == "nano_q8_80":
            if len(f) != len(pairs):
                issues.add("duplicate_fields")
            else:
                q8_marker(f, native, issues, None)
        if event in NATIVE_EVENTS:
            if len(f) != len(pairs):
                issues.add("duplicate_fields")
            elif event == "nano_filter80":
                _filter_record(f, native, issues)
            else:
                # Whole-log observations only, never infer which completion
                # owns a pass from nearby, interleaved stdout/stderr lines.
                if event == "nano_cost79":
                    present = sum(k in f for k in ("fast81", *HOST81))
                    if (present and present != 1 + len(HOST81)) or (
                            "verify_costs" in native and bool(present) != ("fast81" in native)):
                        issues.add("verify_cost_marker")
                        continue
                    if present:
                        native["generation"] = 88 if revisions == {88} else 87 if revisions == {87} else 86 if revisions == {86} else 85 if revisions == {85} else 84 if revisions == {84} else 83 if revisions == {83} else 82 if revisions == {82} else 81
                record_native(event, f, {}, native, issues)
        elif event in ("adapter_incomplete", "adapter_drain_timeout"):
            transport_errors += 1
        elif any(k == "event" and v in ("gpu_wait_gave_up:", "gpu_wait_gave_up") for k, v in pairs):
            # Nano emits no request identifier. A step may affect several
            # requests. Never attach the fault to an adjacent HTTP line.
            gpu_wait_gave_up += 1
        elif event in ("host_pressure_release", "state_reclaimed", "state_reclaim_failed",
                       "capture_refused", "capture_failed", "persistence_refused", "frontier_capture_refused"):
            item = cache_events.setdefault(event, dict(count=0))
            item["count"] += 1
            if event == "host_pressure_release":
                for field, value in counters(f, "shortfall_bytes wanted_bytes released_bytes evicted").items():
                    key = "sum_"+field
                    item[key] = item.get(key, 0) + value
        elif event == "model_need" and f.get("kind") in ("llm", "text"):
            model_needs.append(model_need(f))
        elif event in ("memory_window", "memory_summary") and f.get("phase") in phases:
            row = {k:int(f[k]) for k in ("samples","gpu_pairs","min_gpu_dedicated_mib",*extrema)
                   if re.fullmatch(r"[0-9]{1,14}", f.get(k,""))}
            if event == "memory_summary":
                row.update(counters(f, "phase_overlaps peak_since_ready_mib"))
                if f.get("pal_override81") in PAL_LABELS81:
                    row["pal_override81"] = f["pal_override81"]
                summaries.append(row)
            elif row.get("samples", 0) > 0 and 0 <= row.get("gpu_pairs", -1) <= row["samples"]:
                bucket = sampled.setdefault(f["phase"], {})
                handles81(bucket, f, row["samples"])
                for key, value in row.items():
                    if key in ("samples", "gpu_pairs"):
                        bucket[key] = bucket.get(key, 0) + value
                    else:
                        fn = min if key.startswith("min_") else max
                        bucket[key] = fn(bucket.get(key, value), value)
        elif event == "memory" and f.get("phase") in phases:
            bucket = memory.setdefault(f["phase"], {"logged_samples": 0})
            bucket["logged_samples"] += 1
            for key, v in counters(f, " ".join(memory_fields)).items():
                minimize = key in memory_fields[:2]
                tag = ("min_" if minimize else "max_") + key
                bucket[tag] = (min if minimize else max)(v, bucket.get(tag,v))
        elif event == "device_inventory" and f.get("source") in ("dedicated", "hip_unverified"):
            safety.append(dict(event=event, source=f["source"], **counters(f, "total_bytes free_bytes")))
        elif event == "engine_capabilities":
            safety.append(dict(event=event, **counters(f, "strict_allocator nano_wait_check qwen_need attention_update joint_nano_plan capacity_check hip_runtime_verified")))
        elif event == "load_completed" and f.get("kind") in ("text", "llm"):
            row = counters(f, "elapsed_ms draft_limit sessions context_tokens gpu_device_used_mib gpu_device_total_mib "
                           "state_reserved_mib state_mapped_mib state_pooled_mib state_outstanding_mib")
            if f.get("speculative") in ("mtp", "dflash2"):
                row["speculative"] = f["speculative"]
            safety.append(dict(event=event, **row))
        elif event == "nano_mtp" and f.get("source") in ("top", "lanes"):
            safety.append(dict(event=event, source=f["source"]))
        elif event == "nano_vision":
            safety.append(dict(event=event, **counters(f, "encoded")))
        elif event == "nano_lookup" and f.get("hit") == "1":
            safety.append(dict(event=event, hit=1))
        elif event == "slot_contract":
            safety.append(dict(event=event, **counters(f, "speculative")))
        elif event == "qwen_view82" and len(f) == len(pairs) and f.get("crlf") == "1":
            safety.append(dict(event=event, crlf=1))
        elif event == "qwen_dflash82" and len(f) == len(pairs):
            size = counters(f, "state_bytes heap_bytes")
            if len(size) == 2 and all(type(v) is int and v > 0 for v in size.values()):
                logical = size["state_bytes"]
                heap = logical if logical <= 1 << 20 else (logical + (2 << 20) - 1) & -(2 << 20)
                if heap == size["heap_bytes"]:
                    safety.append(dict(event=event, rounding_bytes=heap-logical, **size))
        elif event == "qwen_budget82":
            row = counters(f, "requested_mib selected_mib floor_mib offline")
            if f.get("requested_mib") == "auto":
                row["requested_mib"] = "auto"
            safety.append(dict(event=event, **row))
        elif event == "ngram_table":
            row = counters(f, "table_bytes host_available_bytes host_needed_bytes probe_median_us probe_reads")
            if f.get("resident") in ("true", "false"):
                row["resident"] = f["resident"] == "true"
            safety.append(dict(event=event, **row))
        elif event == "configured" and f.get("schema") == "component-cache-v1":
            row = counters(f, "capacity_bytes disk_capacity_bytes disk_backing_bytes")
            if f.get("ram_cache") in ("on","off"):
                row["ram_cache"] = f["ram_cache"]
            safety.append(dict(event=event, **row))
        elif (event == "row_storage" and f.get("schema") == "component-cache-v1"
              and len(f) == len(pairs) and f.get("mode") in ("shared_pages", "backing")):
            safety.append(dict(event=event, mode=f["mode"]))
        elif event == "backing_grown":
            safety.append(dict(event=event, **counters(f, "committed_bytes long_term_pinned_bytes segments acquire_ms")))
        elif event in ("nano_budget82","nano_host82","nano_cache82","backing_prepared"):
            fields = {"nano_budget82":"requested_mib selected_mib floor_mib working_mib startup_mib",
                      "nano_host82":"checkpoint_bytes admission_bytes host_bytes",
                      "nano_cache82":"budget_bytes margin_mib",
                      "backing_prepared":"committed_bytes capacity_bytes long_term_pinned_bytes prepare_ms"}
            row = counters(f, fields[event])
            if event == "nano_budget82" and f.get("reason") in ("requested", "pressure", "too_small"):
                row["reason"] = f["reason"]
            if event == "backing_prepared" and f.get("backing") in ("host_pages", "state_pages"):
                row["backing"] = f["backing"]
            safety.append(dict(event=event, **row))
        elif event in ("memory_preflight","qwen_plan","nano_plan","nano_upload","placement_request","strict_vram","capacity_plan",
                       "memory_guard","memory_stop","side_stream","backing_host_pages","backing_limited"):
            row = counters(f, "trunk_bytes mtp_bytes other_bytes staging_bytes total_bytes gpu_bytes host_bytes bytes status hip_free hip_dedicated_free local_free "
                           "usable host_free segment_bytes strict verified_switch offline stream "
                           "weight_bytes buffer_bytes state_bytes growth_bytes later_bytes error_bytes committed_bytes "
                           "dedicated_free_bytes dxgi_local_free_bytes ram_free_bytes commit_free_bytes "
                           "gpu_required_bytes host_required_bytes gpu_est_context_limit ram_floor_mib commit_floor_mib shared_stop_mib")
            for key, allowed in (
                ("allocator", ("device",)), ("result", ("pass","blocked","device","allow","deny","failed")),
                ("profile", ("nano", "qwen")),
                ("action", ("already_exited", "requested", "job_cleanup")),
                ("phase", ("qwen_plan","nano_plan","capacity_plan","host_plan","pin_host","pin_direct","load","ready","prepare","chat","idle","direct","weight_plan","weights","pages",
                           "snapshot","device","AllocateManaged","AllocateDevice","AllocateDeviceOrManaged")),
                ("mode", ("auto","stream","resident")),
                ("reason", ("host_unknown","gpu_unknown","device","ram","commit","shared","monitor",
                            "host_reserve","commit_reserve","own_share","device_heap_reserve","host_free_floor",
                            "host","drafter_size","overflow","incomplete","invalid_plan","unknown","within_estimate","unknown_plan"))):
                if f.get(key) in allowed:
                    row[key] = f[key]
            if f.get("concurrent") in ("true", "false", "false:"):
                row["concurrent"] = f["concurrent"] == "true"
            if event == "memory_preflight" and re.fullmatch(
                r"(?:dedicated|dxgi_local|ram|commit)_(?:low|unknown)(?:,(?:dedicated|dxgi_local|ram|commit)_(?:low|unknown)){0,3}",
                f.get("reason", "")):
                row["reason"] = f["reason"]
            if (event == "nano_upload" and row.get("allocator") == "device" and row.get("stream") == 0
                    and row.get("trunk_bytes", 0) > 0 and row.get("mtp_bytes", 0) > 0):
                placement_evidence.add("resident")
            safety.append(dict(event=event, **row))
        elif event == "memory_plan":
            plan = counters(f, "context slots checkpoint_bytes reserve_bytes target_kv_index_gib speculative_region_gib flash_hold weights_bytes draft_bytes vision_bytes files_bytes gpu_est_bytes gpu_reserve_bytes qwen_size_match offline_only ngram_encoded_bytes ngram_rows ngram_row_dim ngram_row_bytes ngram_ggml_type ngram_required_rows weights_excluding_ngram_bytes ngram_host_if_resident_bytes field64_size_match field64_load_mib field64_kv_adjusted_bytes field64_target_kv_delta_bytes field64_delta_is_saving")
            plan.update(counters(f,
                "target_tensor_bytes target_other_tensor_bytes target_non_tensor_bytes ngram_host_cache_rows "
                "ngram_host_cache_payload_bytes ngram_host_promotion_payload_bytes device_target_kv_shape_bytes "
                "qwen_kv_pool_shape_bytes qwen_vision_shape_bytes device_target_pool_shape_bytes device_spec_kv_pool_shape_bytes device_dflash2_state_shape_bytes "
                "device_runtime_allowance_bytes prefill_wide_rows host_ple_pinned_wide_bytes host_ple_prefetch_wide_bytes "
                "device_ple_copy_bytes host_upload_slots_bytes host_upload_pack_if_all_bytes prefill_narrow_rows "
                "host_ple_pinned_narrow_bytes host_ple_prefetch_narrow_bytes device_gdn_shape_bytes "
                "device_ple_history_shape_bytes device_scratch_narrow_floor_bytes device_scratch_wide_floor_bytes "
                "inventory_complete target_geometry_complete target_layers_complete target_context_length "
                "context_within_metadata draft_tensor_bytes vision_tensor_bytes target_expert_tensor_bytes "
                "device_expert_heap_if_dedicated_bytes device_full_context_subset_bytes reference_device_subset_excess_bytes "
                "device_target_dense_heap_bytes device_target_c12_heap_bytes device_target_conversion_source_heap_bytes "
                "device_mtp_expert_heap_bytes device_mtp_dense_heap_bytes device_mtp_c12_heap_bytes "
                "device_mtp_conversion_source_heap_bytes device_mtp_combined_temporary_heap_bytes "
                "device_persistent_subset_bytes device_capacity_state_subset_bytes "
                "device_subset_with_vision_growth_bytes reference_vision_subset_excess_bytes "
                "reference_promotion_excess_bytes device_wide_with_narrow_floor_bytes device_index_rings_narrow_bytes "
                "device_index_rings_wide_bytes kv_state_est_bytes workspace_est_bytes plan_complete"))
            plan.update(counters(f, "device_dflash2_workspace_request_bytes device_workspace_subset_bytes "
                                  "checkpoint_slot_floor_bytes " + PLAN_PHASES81))
            if f.get("checkpoint_bytes") == "off":
                plan["checkpoint_bytes"] = "off"
            if f.get("draft") in ("mtp","dflash2"):
                plan["draft"] = f["draft"]
            if f.get("profile") in ("gufo-qwen4-q4", "gufo-qwen4-q8", "gufo-nano"):
                plan["profile"] = f["profile"]
            plans.append(plan)
        elif event == "chat_options":
            # One adapter log, one slot. Direct mode has no options lines.
            pending += 1
            row = {}
            for key in ("temperature","top_k","top_p","min_p","presence_penalty","frequency_penalty",
                        "repeat_penalty","reasoning_budget_tokens","thinking_budget_tokens"):
                val = f.get(key,"")
                if re.fullmatch(r"-?[0-9.]{1,24}(@request|@props)",val):
                    row[key] = val
            if f.get("effort") in ("none","minimal","low","medium","high","xhigh","max"):
                row["effort"] = f["effort"]
            options.append(dict(row, **counters(f, "enable_thinking preserve_thinking")))
        elif event == "studio_tokenize" and f.get("source") == "studio_count_only":
            count_only += 1
        elif event == "queue_budget" and f.get("kind") in ("llm", "text"):
            row = counters(f, "observed budget expected_max")
            cap = f.get("cap", "")
            if re.fullmatch(r"(?:runtime|operator(?::[0-9]{1,16})?|[0-9]{1,16})", cap):
                row["cap"] = cap
            queue_budgets.append(row)
        elif event == "queue_policy":
            row = {}
            for key, allowed in (("engine", ("stock45", "stock44", "fixed", "g64", "external")),
                                 ("policy", ("engine", "inherited", "probe3")),
                                 ("fix", ("present", "absent", "unknown"))):
                if f.get(key) in allowed:
                    row[key] = f[key]
            queue_policies.append(row)
        elif event == "engine_contract":
            row = counters(f, "slots context vision")
            if re.fullmatch(r"[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}", f.get("version", "")):
                row["version"] = f["version"]
            engine_contracts.append(row)
        elif event == "expert_placement":
            v = counters(f, PLACEMENT)
            if f.get("mode") in ("resident", "stream"):
                v["mode"] = f["mode"]
            if f.get("source") in ("host", "dedicated_vram", "explicit"):
                v["source"] = f["source"]
            placements.append(v)
            if v.get("mode") == "stream":
                placement_evidence.add("stream")
            elif v.get("mode") == "resident" and v.get("allocation_fallback") == 0:
                placement_evidence.add("resident")
        elif event == "studio_cpu" and f.get("phase") in ("chat", "load"):
            cpu.append(dict(phase=f["phase"], **counters(f, "wall_ms engine_cpu_ms engine_cores "
                                                          "adapter_cpu_ms adapter_cores")))
        elif event == "studio_speed":
            short += 1
        elif event == "studio_tokenize" and f.get("source") == "prepared":
            prepared += 1
        elif event == "completed":
            code = counters(f, "status").get("status", 0)
            path = f.get("path")
            if code >= 400:
                key = (path if path in ("/apply-template", "/tokenize", "/v1/chat/completions",
                                        "/v1/chat/completions/input_tokens") else "other") + " " + str(code)
                errors[key] = errors.get(key, 0) + 1
            if path != "/v1/chat/completions":
                continue
            pending = max(0, pending - 1)
            # A stream can already have committed status 200 before a fault.
            # Accept evidence only from this completion, without logging IDs.
            markers = [k for k, _ in pairs if k in ("event","path","status","outcome","finish")]
            if (code >= 400 or "error_code" in f or len(markers) != len(set(markers))
                    or f.get("outcome") in ("stream_error", "disconnected")
                    or f.get("finish") in ("cancelled", "error")):
                chat_failures += 1
                continue
            if (f.get("status") != "200" or f.get("outcome", "completed") != "completed"
                    or f.get("finish") not in ("stop", "stop_sequence", "length", "tool_calls")):
                incomplete = True
                continue
            # Retain legacy HTTP measurements and truncated output separately
            # from positive evidence that every observed chat finished.
            incomplete |= "outcome" not in f or f["finish"] == "length"
            # Do not let a conflicting duplicate silently pick a performance value.
            performance = [k for k, _ in pairs if k in PERFORMANCE.split() or k in
                           ("cache", "cache_schema", "cache_reuse", "cache_miss_reason")]
            if len(performance) != len(set(performance)):
                incomplete = True
                continue
            row = counters(f, PERFORMANCE)
            if f.get("cache") in ("memory", "disk", "miss"):
                row["cache"] = f["cache"]
            if f.get("cache_schema") == "component-cache-v1" and f.get("cache_reuse") in ("none","live","ram","disk"):
                row["cache_reuse"] = f["cache_reuse"]
            if f.get("cache_miss_reason") in ("no_checkpoint","disabled","no_compatible_boundary"):
                row["cache_miss_reason"] = f["cache_miss_reason"]
            if row.get("prompt_tokens") and "cached_tokens" in row and "prefill_tokens" in row:
                if row["cached_tokens"] + row["prefill_tokens"] == row["prompt_tokens"]:
                    row["reused_pct"] = round(100 * row["cached_tokens"] / row["prompt_tokens"], 2)
                else:
                    incomplete = True
            if row.get("lookup_proposed") and "lookup_accepted" in row:
                if row["lookup_accepted"] <= row["lookup_proposed"]:
                    row["lookup_accepted_pct"] = round(100 * row["lookup_accepted"] / row["lookup_proposed"], 2)
                else:
                    incomplete = True
            row["stopped"] = f.get("finish") == "stop"
            if row.get("duration_ms") and row.get("generated_tokens"):
                row["http_output_tps"] = round(row["generated_tokens"] * 1000 / row["duration_ms"], 2)
                if row.get("draft_rounds"):
                    row["output_per_round"] = round(row["generated_tokens"] / row["draft_rounds"], 3)
            chats.append(row)
    for bucket in sampled.values():
        if "handles81" in bucket and bucket["handles81"]["samples"] != bucket["samples"]:
            bucket["handles_incomplete81"] = True
    registration = native82.get("registration", {})
    fatal82 = "fatal_release" in registration or "fatal_rollback" in registration
    guard_failed = malformed_guards or fatal82 or any(row["event"] == "memory_stop" or row.get("result") in ("blocked", "deny", "failed")
                       for row in safety)
    status = ("failed" if gpu_wait_gave_up or chat_failures or guard_failed or transport_errors or "wide_allocation" in issues else
              "incomplete" if incomplete or pending else "completed" if chats else "unknown")
    result = dict(transport_errors=transport_errors, model_needs=model_needs, gpu_wait_gave_up=gpu_wait_gave_up,
                  chat_failures=chat_failures, chat_run_status=status,
                  cache_events=cache_events, safety=safety, placements=placements, cpu=cpu, http_errors=errors, chats=chats, speed_lines=short,
                  prepared_counts=prepared, stock_counts=count_only, expert_intervals=len(stats),
                  memory_logged=memory, memory_sampled=sampled, memory_summary=summaries,
                  memory_plans=plans, chat_options=options,
                  actual_placement=next(iter(placement_evidence)) if len(placement_evidence) == 1 else "unknown",
                  queue_budgets=queue_budgets, queue_policies=queue_policies, engine_contracts=engine_contracts)
    if studio84:
        result["studio84"] = dict(scope="log", **studio84)
    if studio85:
        result["studio85"] = dict(scope="log", **studio85)
    if image88:
        result["image88"] = dict(scope="log", **image88)
    if native88:
        result["native88"] = dict(scope="log", **native88)
    if native87:
        result["native87"] = dict(scope="log", **native87)
    if native86:
        result["native86"] = dict(scope="log", **native86)
        if summary := summary86(native86):
            result["sampling86"] = summary
    if native85:
        result["native85"] = dict(scope="log", **native85)
    if native84:
        result["native84"] = dict(scope="log", **native84)
    if native83:
        result["native83"] = dict(scope="log", **native83)
    if native82:
        result["native82"] = dict(scope="log", **native82)
    if malformed_guards:
        result["guard_anomalies81"] = malformed_guards
    evidence = host_evidence82(safety, plans, summaries, ambiguous82 or malformed_guards or len(revisions) > 1,
                               generation=next(iter(revisions), None))
    if evidence is not None:
        result["host82"] = evidence
    if scans:
        result["media_scan84"] = scans
    if history:
        result["media_history86"] = history
    if reads:
        result["media_read80"] = reads
    if wire:
        result["media_wire81"] = wire
    if media:
        result["media_json80"] = media
    observed = retention.report()
    if observed["status"] != "absent":
        result["retention80"] = observed
    if native or issues:
        native.update(scope="log", issues=sorted(issues))
        for row in native.get("draft_sources", {}).values():
            row["acceptance_pct"] = round(100 * row["accepted"] / row["proposed"], 2)
            row["mean_round_us"] = round(row["us"] / row["rounds"], 2)
        if not issues and native.get("generation") in (81, 82, 83, 84, 85, 86, 87, 88) and native.get("verify_costs"):
            # Scope is the observed lines of this whole file, not a paired
            # request. Never infer a matched HTTP response from log order.
            groups = native["verify_costs"]
            native["observed_host81"] = dict(
                tree_rounds=sum(v["rounds"] for k, v in groups.items() if k.startswith("tree_")),
                **{name:sum(v[name] for v in groups.values()) for name in HOST81})
        result["nano_native"] = native
    # These are internal work units. They can differ from delivered tokens with speculation.
    for name, items in (("large_blocks", [s for s in stats if s[-1] >= 1024]),
                        ("small_blocks", [s for s in stats if s[-1] < 1024])):
        total = sum(i[-1] for i in items)
        if total:
            result[name] = dict(intervals=len(items), internal_tokens=int(total),
                                min_hit_pct=min(i[0] for i in items), max_read_mib=max(i[1] for i in items),
                                wait_ms=round(sum(i[2] * i[-1] for i in items) / total, 3),
                                route_ms=round(sum(i[3] * i[-1] for i in items) / total, 3))
    # A heuristic, not evidence that the measured time is avoidable GPU idle time.
    small = result.get("small_blocks")
    result["high_route_wait_full_cache"] = (
        small["route_ms"] >= 10 and small["min_hit_pct"] == 100
        if small else None)
    from budget67 import vram_checkpoint84
    estimate = vram_checkpoint84(result)
    if estimate is not None:
        result["vram_checkpoint84"] = estimate
    return result


if __name__ == "__main__":
    with Path(sys.argv[1]).open(encoding="utf-8-sig", errors="replace") as stream:
        print(json.dumps(summarize(stream), indent=2))
