"""One-pass Studio launch checks. Only schema constants enter diagnostics."""
import re
from argparse import Namespace
from pathlib import Path

from adapter_config import EFFORTS
from gufo_model import PROFILES, first_split, offload_count


def integer(raw):
    if not re.fullmatch(r"[+-]?[0-9]+", raw):
        raise ValueError
    return int(raw)


def studio_cache(raw):
    if raw == "auto":
        return None
    value = integer(raw)
    if value < 0:
        raise ValueError
    return value


def schema(thinking_defaults, host):
    # Canonical option first. Keep aliases out of Studio's capability probe.
    options = {}

    def add(flags, kind=str, default=None, hint="a nonempty value"):
        names = flags.split()
        name = names[0]
        if isinstance(kind, tuple):
            hint = "one of " + ", ".join(kind)
        if kind is bool:
            default, hint = False, "a flag without a value"
        for flag in names:
            options[flag] = (name, name[2:].replace("-", "_"), kind, default, hint)

    for flags in ("--model -m", "--api-key-file", "--mmproj", "--mtp-model",
                  "--dflash-model", "--chat-template-file"):
        add(flags, hint="a file path")
    add("--alias -a")
    add("--host", (host, "localhost"), host)
    add("--port", integer, None, "an integer from 1 to 65535")
    add("--parallel -np", integer, 1, "one slot (1)")
    add("--ctx-size -c", integer, 0, "an integer from 0 to 262144")
    for flag in ("--image-survey88", "--nano-trace", "--memory-check", "--strict-vram", "--direct", "--no-context-shift", "--no-mmproj-auto", "--spec-default",
                 "--jinja", "--memory-plan", "--gufo-native-loading", "--allow-flash-next",
                 "--mmap", "--no-mmap"):
        add(flag, bool)
    add("--chat-template-kwargs", thinking_defaults, None, "a JSON object of supported thinking options")
    add("--reasoning", ("auto", "on", "off"))
    add("--reasoning-effort", EFFORTS)
    add("--reasoning-budget", integer, None, "an integer from -1 to 2147483647")
    import profile88
    add("--nano-trial88", profile88.MODES)
    add("--nano-trial87", ("dense", "profile", "head", "mtp", "lookup", "combined"))
    add("--nano-queues", ("auto", "inherit", "3"), "auto")
    add("--expert-mode", ("auto", "stream", "resident"))
    add("--lazy-mode -lzm", ("on", "off", "auto", "on-direct"))
    add("--load-mode -lm", ("none", "mmap", "mlock", "mmap+mlock", "dio", "direct", "auto"))
    add("--draft-max --spec-draft-n-max", integer, None, "an integer")
    add("--cache-ram-mib", integer, None, "a nonnegative integer in MiB")
    for flag in ("--cache-ram", "-cram"):
        options[flag] = ("--cache-ram", "cache_ram_mib", studio_cache, None,
                         "auto or a nonnegative integer in MiB (unlimited is unsupported)")
    add("--cache-reserve-mib", integer, None, "a positive integer in MiB")
    add("--gpu-layers --n-gpu-layers -ngl", hint="full GPU offload, Auto or -1")
    add("--fit -fit", ("on", "off", "auto", "0", "1"))
    for flags in ("--batch-size -b", "--ubatch-size -ub", "--threads -t", "--threads-batch -tb"):
        add(flags, integer, None, "an integer")
    add("--flash-attn -fa", ("auto", "on", "1"))
    add("--cache-type-k -ctk", ("auto", "f16"))
    add("--cache-type-v -ctv", ("auto", "f16"))
    return options


def scan(argv, options, errors):
    args = Namespace(**{dest: default for _, dest, _, default, _ in options.values()})
    seen = set()
    i = 0
    while i < len(argv):
        flag, eq, raw = argv[i].partition("=")
        i += 1
        if flag not in options:
            # argparse accepts attached single-letter short values, e.g. -c8192.
            if flag[:2] in options and len(flag) > 2 and not flag.startswith("-tb"):
                flag, eq, raw = flag[:2], "=", argv[i - 1][2:]
            else:
                errors.append("Unsupported Studio argument or unexpected value. Remove it and check --help.")
                continue
        name, dest, kind, _, hint = options[flag]
        if dest in seen:
            errors.append(f"{name} specified more than once. Keep only one occurrence across aliases.")
        seen.add(dest)
        if kind is not bool and not eq and i < len(argv):
            value = argv[i]
            if not value.startswith("-") or re.fullmatch(r"-[0-9]+", value):
                raw = value
                i += 1
        try:
            if kind is bool:
                if eq:
                    raise ValueError
                result = True
            elif not raw.strip() or "\0" in raw:
                raise ValueError
            elif isinstance(kind, tuple):
                if raw not in kind:
                    raise ValueError
                result = raw
            else:
                result = kind(raw)
        except (ValueError, TypeError, RecursionError):
            if dest in ("cache_type_k", "cache_type_v"):
                errors.append(f"{name} requires {hint}.")
                errors.append("Reset Studio KV cache K and V to auto or remove the overrides. "
                              "Gufo manages its own cache.")
            else:
                errors.append(f"{name} requires {hint}. Check --help.")
            continue
        setattr(args, dest, result)
    return args, seen


def check_profile(args, errors):
    reserve_only = args.cache_reserve_mib is not None and args.cache_ram_mib is None
    if not args.model or not (reserve_only or args.mtp_model or args.dflash_model):
        return
    try:
        _, profile = first_split(args.model)
    except (OSError, ValueError, RuntimeError):
        # The regular component resolver diagnoses missing or ambiguous files.
        return
    if reserve_only and profile.name != "gufo-flash-next":
        errors.append("Pair --cache-reserve-mib with --cache-ram-mib or remove the reserve.")
    if args.mtp_model and not profile.mtp:
        errors.append("Remove --mtp-model. The selected profile requires DFlash2.")
    if args.dflash_model and not profile.dflash:
        errors.append("Remove --dflash-model. The selected profile requires MTP.")


def check_offload(args, errors):
    value = args.gpu_layers
    if value is None or value.lower() in ("auto", "all", "-1", "999", "9999"):
        return
    reason = "Full GPU offload could not be verified"
    try:
        count = integer(value)
        if count <= 0:
            reason = "Partial GPU offload is unsupported"
        elif args.model and count <= 2147483647:
            required = offload_count(args.model)
            if count >= required:
                return
            reason = "Partial GPU offload is unsupported (include the output layer)"
    except (ValueError, RuntimeError, OSError):
        pass
    errors.append(f"--gpu-layers (--n-gpu-layers, -ngl): {reason}. Use Auto or -1.")


def check_thinking(args, errors):
    kw = dict(args.chat_template_kwargs or {})
    if args.direct:
        if kw:
            errors.append("Remove --chat-template-kwargs in direct mode. Use --reasoning or --reasoning-effort.")
        if args.api_key_file:
            errors.append("Direct mode has no authentication. Use Studio for --api-key-file.")
    for key, value, flag in (("enable_thinking", {"on": True, "off": False}.get(args.reasoning), "--reasoning"),
                             ("reasoning_effort", args.reasoning_effort, "--reasoning-effort")):
        if value is not None:
            if key in kw and kw[key] != value:
                errors.append(f"{flag} conflicts with --chat-template-kwargs. Keep one setting.")
            kw[key] = value
    if ((kw.get("enable_thinking") is True and kw.get("reasoning_effort") == "none")
            or (kw.get("enable_thinking") is False and kw.get("reasoning_effort") not in (None, "none")
                and (args.reasoning_effort is not None or args.reasoning == "off"))):
        errors.append("Align --reasoning, --reasoning-effort and --chat-template-kwargs or reset to Auto.")
    if not args.direct and kw:
        args.chat_template_kwargs = kw


def parse_launch(argv, *, thinking_defaults, host, note, require_model):
    errors = []
    options = schema(thinking_defaults, host)
    args, seen = scan(argv, options, errors)
    if args.image_survey88 and (args.direct or args.memory_check or args.memory_plan):
        errors.append("--image-survey88 needs a Studio run.")
    if args.nano_trial88 and (args.nano_trial87 or args.nano_trace):
        errors.append("Use only one Nano experiment.")
    if (args.nano_trace or args.nano_trial87 or args.nano_trial88) and (args.direct or args.memory_check or args.memory_plan):
        errors.append("--nano-trace or --nano-trial87 needs a Studio Nano run.")
    if args.memory_check:
        args.strict_vram = True
        if args.memory_plan:
            errors.append("Choose --memory-check or --memory-plan.")
    if require_model and "model" not in seen:
        errors.append("Use --model to select the first supported GGUF split.")
    if "port" not in seen and (args.direct or args.memory_plan or args.memory_check):
        args.port = 8091
    if (args.port is None and "port" not in seen) or (args.port is not None and not 1 <= args.port <= 65535):
        errors.append("Set --port to an integer from 1 to 65535.")
    if args.parallel != 1:
        errors.append("Set --parallel to 1.")
    if not 0 <= args.ctx_size <= 262144:
        errors.append("Set --ctx-size to an integer from 0 to 262144.")
    args.ctx_source = "default" if "ctx_size" not in seen else ("explicit" if args.ctx_size else "auto")
    args.ctx_size = args.ctx_size or 262144
    if args.reasoning_budget is not None and not -1 <= args.reasoning_budget <= 2147483647:
        errors.append("Set --reasoning-budget to -1 or an integer from 0 to 2147483647.")
    for flag, value, lower in (("--cache-ram-mib", args.cache_ram_mib, 0),
                               ("--cache-reserve-mib", args.cache_reserve_mib, 1)):
        if value is not None and not lower <= value < 2**43:
            errors.append(f"Set {flag} to an integer from {lower} to {2**43 - 1}.")
    if "draft_max" in seen:
        errors.append("Remove --draft-max / --spec-draft-n-max. Gufo sets draft depth per model.")
    if args.no_mmproj_auto and not args.mmproj and (args.direct or not args.model):
        errors.append("Text-only --no-mmproj-auto requires a Nano model in Studio mode.")
    if args.mtp_model and args.dflash_model:
        errors.append("Choose only one of --mtp-model and --dflash-model.")
    if args.chat_template_file and not Path(args.chat_template_file).name.startswith("unsloth_chat_template_"):
        errors.append("Remove custom --chat-template-file. Gufo uses its built-in template.")
    if args.mmap and args.no_mmap:
        errors.append("Remove conflicting --mmap and --no-mmap.")
    if ((args.no_mmap and args.load_mode in ("mmap", "mmap+mlock"))
            or (args.mmap and args.load_mode in ("none", "direct", "dio", "mlock"))):
        errors.append("Reset --load-mode to auto or remove the conflicting --mmap / --no-mmap flag.")
    overrides = [flag for flag, active in (("--mmap", args.mmap), ("--no-mmap", args.no_mmap),
                 ("--load-mode", args.load_mode not in (None, "auto")),
                 ("--lazy-mode", args.lazy_mode not in (None, "auto"))) if active]
    if overrides and not (args.gufo_native_loading or args.memory_plan):
        errors.append("Gufo cannot apply " + ", ".join(overrides) +
                      ". Remove overrides, reset to Auto or delegate with --gufo-native-loading.")
    check_thinking(args, errors)
    check_profile(args, errors)
    check_offload(args, errors)
    if errors:
        raise ValueError("Invalid launch arguments. " + " ".join(dict.fromkeys(errors)))

    if args.model:
        name = Path(args.model).name
        profile = next((p for p in PROFILES if p.first.casefold() == name.casefold()), None)
        # Only report data from a known profile, never a substring of a private path.
        note(f"event=launch profile={profile.name if profile else 'other'} "
             f"part={profile.first.split('-of-')[0][-5:] if profile else 'unknown'} "
             f"quant={profile.quant if profile else 'unknown'} "
             f"load={args.load_mode or 'unset'} lazy={args.lazy_mode or 'unset'}")
    owner = "offline" if args.memory_plan else "gufo"
    if "cache_ram_mib" in seen and args.cache_ram_mib is None:
        note(f"event=cache_policy owner={owner} cache_ram=auto")
    unapplied = [name for name in ("--batch-size", "--ubatch-size", "--threads", "--threads-batch",
                                    "--fit", "--flash-attn", "--cache-type-k", "--cache-type-v",
                                    "--jinja", "--no-context-shift")
                 if options[name][1] in seen]
    if unapplied:
        note(f"event=studio_options owner={owner} llama_settings=not_applied flags={','.join(unapplied)}")
    if overrides:
        note(f"event=loader_policy owner={owner} llama_settings=not_applied flags={','.join(overrides)}")
    if args.chat_template_file:
        note("Studio supplied a template file. Gufo uses its own built-in template exclusively.")
    for key in ("load_mode", "lazy_mode"):
        if getattr(args, key):
            setattr(args, key, [getattr(args, key)])
    return args
