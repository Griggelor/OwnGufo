"""Offline G81 Nano replay. One Studio log per argument, in caller order.

Only fixed event names and allowlisted numeric measurements leave the parser.
Missing measurements stay absent. An attempt end is evidence of termination,
not a reason for it. Logs have no authentication, so replay assumes genuine
producer records. Never use this output to admit a model or disable a guard.
"""
import json
from pathlib import Path
import re
import sys


LAUNCH = "G81 event=launch profile=gufo-nano part=00001 quant=UD-Q4_K_XL load=unset lazy=unset"
VISION = "G81 Invalid launch arguments. Enable vision or specify --mmproj when using --no-mmproj-auto."
GUARD = "G81 Windows memory guard unavailable or tripped. Closing child job."
BLOCK = "G81 Strict memory preflight blocked launch. Check ram_low."
END = re.compile(r"\[studio\] attempt end reason=(exited|killed) exit_code=([012])")
STAMP = r"[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2} "


def numeric(pattern):
    """Match complete records. # consumes an ignored integer, @ retains one."""
    value = r"[0-9]{1,15}"
    return re.compile(pattern.replace("#", value).replace("@", "(" + value + ")"))


# Capture neither process IDs nor timestamps, model locations or request payloads.
RULES = (
    ("guard", numeric(r"G81 event=memory_guard ram_floor_mib=@ commit_floor_mib=# shared_stop_mib=@"),
     ("ram_floor_mib", "shared_stop_mib")),
    ("plan", numeric(r"G81 event=memory_plan profile=gufo-nano context=@ slots=1 draft=mtp "
                     r"checkpoint_bytes=@ reserve_bytes=@ splits=# weights_bytes=# draft_bytes=# "
                     r"vision_bytes=# files_bytes=# kv_state_est_bytes=# workspace_est_bytes=# "
                     r"gpu_est_bytes=# gpu_reserve_bytes=#"),
     ("context", "checkpoint_bytes", "reserve_bytes")),
    ("capacity", numeric(r"event=strict_vram phase=capacity_plan result=allow bytes=# hip_free=# "
                         r"hip_dedicated_free=# local_free=# usable=# host_free=@"), ("host_free_bytes",)),
    ("weights_device", numeric(r"event=strict_vram phase=weights result=device bytes=# status=0"), ()),
    ("host_deny", numeric(r"event=strict_vram phase=host_plan result=deny reason=host bytes=@ host_free=@"),
     ("host_plan_bytes", "host_free_bytes")),
    ("backing_host_pages", numeric(STAMP + r"\[INFO\] \[nemochonk cache\] schema=component-cache-v1 "
                                   r"event=backing_prepared committed_bytes=@ long_term_pinned_bytes=# "
                                   r"capacity_bytes=# backing=host_pages prepare_ms=#"), ("backing_bytes",)),
    ("ready", numeric(r"G81 ready context=# session=1 vision=on draft=mtp"), ()),
    ("ready_sample", numeric(r"G81 event=memory unix_ms=# pid=# adapter_pid=# phase=ready samples=# "
                             r"ram_free_mib=@ commit_free_mib=# private_mib=# adapter_private_mib=# "
                             r"gpu_dedicated_mib=# gpu_shared_mib=@ peak_since_ready_mib=#"),
     ("ready_ram_mib", "ready_shared_mib")),
    ("load_failed", numeric(STAMP + r"\[ERROR\] \[loader\] event=load_failed kind=text rss_mib=# "
                             r"host_available_mib=# gpu_device_free_mib=# gpu_device_total_mib=#"), ()),
    ("vision_encoded", numeric(r"event=nano_vision encoded=[1-9][0-9]{0,5}"), ()),
    ("wide_submitted", numeric(r"event=nano_prefill rows=# wide=1 dense_rows=# filtered_rows=# "
                               r"fallback_rows=# saved_bytes=# capacity_rows=# stage=submitted identity_rows=#"), ()),
    ("chat_forward", numeric(r"G81 event=chat_forward unix_ms=#"), ()),
    ("chat_end", numeric(r"G81 event=chat_end unix_ms=#"), ()),
    ("summary", numeric(r"G81 event=memory_summary unix_ms=# pid=# adapter_pid=# phase=(chat|prepare|load) "
                        r"samples=# min_ram_free_mib=@ min_commit_free_mib=@ max_private_mib=# "
                        r"max_adapter_private_mib=# max_gpu_dedicated_mib=@ max_gpu_shared_mib=@ "
                        r"pal_override81=unset(?: peak_since_ready_mib=#)?"),
     ("min_ram_free_mib", "min_commit_free_mib", "max_gpu_dedicated_mib", "max_gpu_shared_mib")),
)
PREFLIGHT = numeric(r"G81 event=memory_preflight dedicated_free_bytes=# dxgi_local_free_bytes=# "
                    r"ram_free_bytes=@ commit_free_bytes=@ gpu_required_bytes=# host_required_bytes=@ "
                    r"gpu_est_context_limit=# (result=pass reason=within_estimate|result=blocked reason=ram_low)")
FIXED = {
    "event=capacity_plan profile=nano result=deny reason=host": "capacity_deny",
    "G81 event=memory_stop phase=load reason=gpu_unknown action=already_exited": "gpu_unknown_after_exit",
    "G81 event=memory_stop phase=chat reason=ram action=requested": "guard_ram_chat",
    "G81 event=memory_stop phase=prepare reason=ram action=requested": "guard_ram_prepare",
    BLOCK: "blocked",
    GUARD: "guard_close",
}


def classify(events, data):
    # A missing end, a contradiction or an unrecognised sequence stays unknown.
    if data.get("exit") != "exited":
        return "unknown"
    if events == ["vision_args"] and data["exit_code"] == 2:
        return "vision_args"
    if events[:3] != ["launch", "guard", "plan"]:
        return "unknown"
    ram = data.get("preflight_ram_bytes")
    required = data.get("host_required_bytes")
    if events[3:] == ["preflight_ram", "blocked"] and data["exit_code"] == 2 and ram < required:
        return "preflight_ram"
    if events[3:4] != ["preflight_pass"] or min(ram, data["preflight_commit_bytes"]) < required:
        return "unknown"
    floor = data["ram_floor_mib"]
    if events[4:7] == ["host_deny", "capacity_deny", "load_failed"] and data["exit_code"] == 1:
        if (events[7:] in ([], ["summary"], ["gpu_unknown_after_exit"], ["gpu_unknown_after_exit", "summary"])
                and data.get("summary_phase", "load") == "load"
                and data["host_free_bytes"] < (floor << 20) + data["host_plan_bytes"]):
            return "native_host"
    if (events[4:10] != ["capacity", "weights_device", "weights_device", "backing_host_pages",
                         "ready", "ready_sample"] or data["exit_code"] != 2
            or events[-2:] != ["summary", "guard_close"] or data["min_ram_free_mib"] >= floor):
        return "unknown"
    in_chat = False
    for event in events[10:-3]:
        if event == "chat_forward" and not in_chat:
            in_chat = True
        elif event == "chat_end" and in_chat:
            in_chat = False
        elif not (in_chat and event in ("vision_encoded", "wide_submitted")):
            return "unknown"
    phase = "chat" if in_chat else "prepare"
    if events[-3] == "guard_ram_" + phase and data["summary_phase"] == phase:
        return "guard_ram"
    return "unknown"


def replay(lines):
    events = []
    data = {"primary": "unknown", "events": events}
    started = False
    for raw in lines:
        line = raw.rstrip("\r\n")
        if not line:
            continue
        if not started:
            if line not in (LAUNCH, VISION):
                return data
            started = True
            events.append("launch" if line == LAUNCH else "vision_args")
            continue
        if line in (LAUNCH, VISION) or "exit" in data or len(events) > 256:
            return {"primary": "unknown", "events": ["ambiguous"]}
        if events == ["vision_args"] and not END.fullmatch(line):
            return {"primary": "unknown", "events": ["ambiguous"]}
        if end := END.fullmatch(line):
            data.update(exit=end[1], exit_code=int(end[2]))
        elif line in FIXED:
            events.append(FIXED[line])
        elif match := PREFLIGHT.fullmatch(line):
            events.append("preflight_pass" if match[4].startswith("result=pass ") else "preflight_ram")
            data.update(preflight_ram_bytes=int(match[1]), preflight_commit_bytes=int(match[2]),
                        host_required_bytes=int(match[3]))
        else:
            for event, pattern, names in RULES:
                if match := pattern.fullmatch(line):
                    events.append(event)
                    values = match.groups()
                    if event == "summary":
                        data["summary_phase"], *values = values
                    data.update(zip(names, map(int, values), strict=True))
                    break
    data["primary"] = classify(events, data)
    return data


def main(paths):
    if not paths:
        return 2
    try:
        attempts = []
        for path in paths:
            with Path(path).open("rb") as source:
                attempts.append(replay(line.decode("ascii", "replace") for line in source))
    except (OSError, ValueError):
        print("Cannot read replay input.", file=sys.stderr)
        return 1
    print(json.dumps({"schema": "g81-field-replay-v1", "attempts": attempts}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
