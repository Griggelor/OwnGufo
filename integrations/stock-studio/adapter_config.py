"""One local engine at a time. Never consult PATH or the working directory."""
import hashlib
from pathlib import Path
import re

G64 = "bf2a359093c3db5b4d6256697fcc03270db9202610b28eabe767d879e48e790b"
UP45 = "d864fc35efa263c26e0b021d7c233e7a4f38343f344892be6e87c88aace822ac"
EFFORTS = ("none", "minimal", "low", "medium", "high", "xhigh", "max")
GIB = 1024 ** 3


def engine_home(folder):
    folder = Path(folder).resolve()
    found = [d for d in (folder.parent / "gufo", folder / "gufo") if (d / "gufo.exe").is_file()]
    if len(found) > 1:
        raise ValueError("Found multiple Gufo engines. Keep exactly one gufo folder.")
    if not found:
        raise ValueError("Missing gufo.exe. Put the complete gufo folder next to Adapter.")
    return found[0]


def identity(home):
    with (home / "gufo.exe").open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    label = {G64: "OwnGufo-G64", UP45: "Gufo-v0.45.0"}.get(digest, "external")
    return label, digest


def memory_options(args, parts):
    """Keep automatic policy unless the user selects limits or a Flash diagnostic."""
    flash = parts.profile.name == "gufo-flash-next"
    cap = args.cache_ram_mib
    reserve = args.cache_reserve_mib
    if flash:
        if cap is None:
            cap = 2048
        if reserve is None:
            reserve = 8192
    if reserve is not None and cap is None:
        raise ValueError("Set --cache-ram-mib too. A reserve alone changes Gufo's automatic ceiling.")
    flags = []
    if cap is not None:
        flags += ["--cache-ram-bytes", "off" if cap == 0 else str(cap * 1048576)]
    if reserve is not None:
        flags += ["--cache-ram-reserve-bytes", str(reserve * 1048576)]
    return flags


def plan(args, parts):
    flags = memory_options(args, parts)
    summary = f"event=memory_plan profile={parts.profile.name} context={args.ctx_size} slots=1 draft={parts.mode}"
    for flag, key in (("--cache-ram-bytes", "checkpoint_bytes"), ("--cache-ram-reserve-bytes", "reserve_bytes")):
        val = flags[flags.index(flag) + 1] if flag in flags else "auto"
        summary += f" {key}={val}"
    if parts.profile.name == "gufo-flash-next":
        n = args.ctx_size
        # Shape estimate for one GPU, speculative mode. Excludes weights, workspaces and other state.
        kv = (2048*n + 256*(n//4 + 1))
        summary += (f" target_kv_index_gib={12*kv/GIB:.3f} speculative_region_gib={kv/GIB:.3f}"
                    " total_vram=unknown flash_hold=" + str(int(not args.allow_flash_next)))
    return summary


def request_settings(payload, defaults):
    """Log only known numeric or enum values. Never log text, paths, tools or secrets."""
    result = []
    for key in ("temperature", "top_p", "min_p", "top_k", "repeat_penalty", "presence_penalty",
                "frequency_penalty", "reasoning_budget_tokens", "thinking_budget_tokens"):
        val = payload.get(key)
        source = "request"
        if val is None and key in defaults:
            val = defaults[key]
            source = "props"
        if type(val) in (float, int) and len(str(val)) <= 32:
            result.append(f"{key}={val}@{source}")
    kw = payload.get("chat_template_kwargs")
    kw = kw if isinstance(kw, dict) else {}
    effort = payload.get("reasoning_effort") or kw.get("reasoning_effort")
    if effort in EFFORTS:
        result.append(f"effort={effort}")
    for key in ("preserve_thinking", "enable_thinking"):
        if type(kw.get(key)) is bool:
            result.append(f"{key}={int(kw[key])}")
    return "event=chat_options " + " ".join(result)


def safe_build(props):
    # Extract the numeric version and Git revision only.
    info = props.get("build_info")
    match = re.search(r"\b[vV]?(\d{1,4}\.\d{1,4}\.\d{1,4})\b", info) if isinstance(info, str) else None
    return match[1] if match else "unknown"
