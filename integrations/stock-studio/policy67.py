"""A request to disable expert streaming is weaker than a strict allocator."""
from adapter_config import STOCK67, NATIVE68, native_hash

def configure(args, parts, label, note):
    nano = parts.profile.name == "gufo-nano"
    pinned = label in (STOCK67, NATIVE68)
    strict = args.strict_vram or (nano and label == NATIVE68)
    mode = args.expert_mode or ("resident" if nano and (pinned or strict) else "auto")
    if strict and not nano:
        raise ValueError("Strict VRAM requires a calibrated Nano MTP profile. Use --memory-plan.")
    if strict and mode != "resident":
        raise ValueError("Strict VRAM requires --expert-mode resident.")
    if mode != "auto" and not nano:
        raise ValueError("--expert-mode resident/stream applies only to Nano in this adapter.")
    if not args.memory_plan and not args.memory_check:
        if nano and label != NATIVE68 and native_hash() and args.expert_mode is None:
            raise ValueError("G68 engine changed. Restore it or explicitly request --expert-mode auto with stock.")
        if strict and label != NATIVE68:
            raise ValueError("Strict VRAM requires the matching G68 engine. No fallback to a stock allocator.")
        if mode != "auto" and not pinned:
            raise ValueError("This Gufo build has no verified expert mode switch. Use the complete G67 or G68 engine.")
    args.strict_vram = strict
    if strict:
        if args.cache_ram_mib is not None and args.cache_ram_mib > 2048:
            raise ValueError("Strict VRAM permits --cache-ram up to 2048 MiB. Use auto for 2048 MiB, or 0 to disable checkpoints.")
        if args.cache_reserve_mib is not None and args.cache_reserve_mib < 8192:
            raise ValueError("Strict VRAM requires --cache-reserve-mib >= 8192.")
    if strict or (pinned and nano):
        if args.cache_ram_mib is None:
            args.cache_ram_mib = 2048
        if args.cache_reserve_mib is None:
            args.cache_reserve_mib = 8192
    note(f"event=placement_request mode={mode} strict={int(strict)} "
         f"verified_switch={int(pinned and nano)} offline={int(args.memory_plan)}")
    if mode == "auto":
        return []
    return ["--stream-experts=false" if mode == "resident" else "--stream-experts=true"]
