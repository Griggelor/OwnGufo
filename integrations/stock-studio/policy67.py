"""A request to disable expert streaming is weaker than a strict allocator."""
from pathlib import Path
from budget67 import qwen_limit, wide_cache89
from adapter_config import NATIVE82, NATIVE83, NATIVE84, NATIVE85, NATIVE86, NATIVE87, NATIVE88, PINNED, NATIVES, COUNTED, CAPACITY, native_hash

def has_index82():
    # Offline preview only. Launch and --memory-check verify the binary and HIP.
    return any(Path(__file__).with_name(f"native{g}.index").is_file() for g in (82, 83, 84, 85, 86, 87, 88))


def configure(args, parts, label, note):
    nano = parts.profile.name == "gufo-nano"
    pinned = label in PINNED
    # A model-only plan cannot verify the installed executable. Preview the
    # native package policy without opening the engine or querying any device.
    preview = bool(args.memory_plan and nano and args.expert_mode in (None, "resident") and native_hash())
    strict = args.strict_vram or (nano and label in NATIVES) or preview
    mode = args.expert_mode or ("resident" if nano and (pinned or strict) else "auto")
    if strict and not nano:
        q4 = parts.profile.name == "gufo-qwen4-q4"
        q8 = parts.profile.name == "gufo-qwen4-q8"
        if not (q4 or q8):
            raise ValueError("Strict VRAM needs Nano MTP or a supported Qwen4 profile.")
        profile = "Qwen4 Q4" if q4 else "Qwen4 Q8"
        if parts.mode not in (("mtp", "dflash2") if q4 else ("dflash2",)):
            required = "MTP or DFlash2" if q4 else "DFlash2"
            raise ValueError(f"Strict VRAM {profile} requires {required}.")
        limit = qwen_limit(parts, NATIVE88 if args.memory_plan else label)
        if not 8192 <= args.ctx_size <= limit:
            allowed = f"8192..{limit}" if limit > 8192 else "8192 only (131072 is for Q4)"
            source = getattr(args, "ctx_source", "unknown")
            raise ValueError(f"Strict VRAM {profile} mode={parts.mode} context={args.ctx_size} "
                             f"source={source} requires {allowed}. Set Studio context length to "
                             f"{limit} (--ctx-size {limit}).")
        if parts.mode == "dflash2" and not args.memory_plan and label not in CAPACITY:
            raise ValueError("Strict Qwen4 DFlash2 requires G71, G72, G73, G79, G80, G81, G82, G83, G84, G85, G86, G87 or G88. Older strict profiles only support Q4 MTP.")
        if label not in COUNTED and not args.memory_plan:
            raise ValueError("Strict Qwen4 pre-upload checks require the matching G69/G70/G71/G72/G73/G79/G80/G81/G82/G83/G84/G85/G86/G87/G88 engine.")
    if strict and nano and mode != "resident":
        raise ValueError("Strict VRAM requires --expert-mode resident.")
    if mode != "auto" and not nano:
        raise ValueError("--expert-mode resident/stream applies only to Nano in this adapter.")
    if not args.memory_plan and not args.memory_check:
        if nano and label not in NATIVES and native_hash() and args.expert_mode is None:
            raise ValueError("G68/G69/G70/G71/G72/G73/G79/G80/G81/G82/G83/G84/G85/G86/G87/G88 engine changed. Restore it or explicitly request --expert-mode auto with stock.")
        if strict and label not in NATIVES:
            raise ValueError("Strict VRAM requires the matching G68/G69/G70/G71/G72/G73/G79/G80/G81/G82/G83/G84/G85/G86/G87/G88 engine. No fallback to a stock allocator.")
        if mode != "auto" and not pinned:
            raise ValueError("This Gufo build has no verified expert mode switch. Use the complete G67, G68 or G69/G70/G71/G72/G73/G79/G80/G81/G82/G83/G84/G85/G86/G87/G88 engine.")
    args.strict_vram = strict
    if strict:
        if args.cache_ram_mib is not None and args.cache_ram_mib > 2048:
            if args.cache_ram_mib != 4096 or not wide_cache89(parts, label):
                raise ValueError("Strict VRAM permits --cache-ram up to 2048 MiB. "
                                 "Only verified G89 Nano MTP also permits exactly 4096 MiB.")
        if args.cache_reserve_mib is not None and args.cache_reserve_mib < 8192:
            raise ValueError("Strict VRAM requires --cache-reserve-mib >= 8192.")
    qwen = parts.profile.name in ("gufo-qwen4-q4", "gufo-qwen4-q8")
    if qwen and (label in (NATIVE82, NATIVE83, NATIVE84, NATIVE85, NATIVE86, NATIVE87, NATIVE88) or (args.memory_plan and has_index82() and native_hash())):
        # G82R1: every long Qwen prefill can refill the shared, registered
        # backing pool. A short chat can precede a large request in one process.
        # Apply after strict validation. Never change context or the live slot.
        requested = "auto" if args.cache_ram_mib is None else args.cache_ram_mib
        args.cache_ram_mib = 0  # memory_options emits 'off'. Native '0' means auto.
        args.cache_reserve_mib = max(8192, args.cache_reserve_mib or 0)
        note(f"event=qwen_budget82 requested_mib={requested} selected_mib=0 "
             f"floor_mib={args.cache_reserve_mib} reason=shared_guard offline={int(args.memory_plan)}")
    elif strict or (pinned and nano):
        if args.cache_ram_mib is None:
            args.cache_ram_mib = 2048
        if args.cache_reserve_mib is None:
            args.cache_reserve_mib = 8192
    note(f"event=placement_request mode={mode} strict={int(strict)} "
         f"verified_switch={int(pinned and nano)} offline={int(args.memory_plan)} preview_native={int(preview)}")
    if mode == "auto":
        return []
    return ["--stream-experts=false" if mode == "resident" else "--stream-experts=true"]
