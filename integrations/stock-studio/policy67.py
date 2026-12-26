"""A request to disable expert streaming is weaker than a strict allocator."""
from adapter_config import PINNED, NATIVES, COUNTED, native_hash

def configure(args, parts, label, note):
    nano = parts.profile.name == "gufo-nano"
    pinned = label in PINNED
    strict = args.strict_vram or (nano and label in NATIVES)
    mode = args.expert_mode or ("resident" if nano and (pinned or strict) else "auto")
    if strict and not nano:
        if not (parts.profile.name == "gufo-qwen4-q4" and parts.mode == "mtp"
                and 8192 <= args.ctx_size <= 131072):
            raise ValueError("Strict VRAM needs Nano MTP or G69/G70 Qwen4 Q4 MTP with BF16 and 8192..131072 context. Use --memory-plan.")
        if label not in COUNTED and not args.memory_plan:
            raise ValueError("Strict Qwen4 pre-upload checks require the matching G69/G70 engine.")
    if strict and nano and mode != "resident":
        raise ValueError("Strict VRAM requires --expert-mode resident.")
    if mode != "auto" and not nano:
        raise ValueError("--expert-mode resident/stream applies only to Nano in this adapter.")
    if not args.memory_plan and not args.memory_check:
        if nano and label not in NATIVES and native_hash() and args.expert_mode is None:
            raise ValueError("G68/G69/G70 engine changed. Restore it or explicitly request --expert-mode auto with stock.")
        if strict and label not in NATIVES:
            raise ValueError("Strict VRAM requires the matching G68/G69/G70 engine. No fallback to a stock allocator.")
        if mode != "auto" and not pinned:
            raise ValueError("This Gufo build has no verified expert mode switch. Use the complete G67, G68 or G69/G70 engine.")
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
