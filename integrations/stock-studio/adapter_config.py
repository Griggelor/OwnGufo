"""One local engine at a time. Never consult PATH or the working directory."""
import hashlib
import mmap
from pathlib import Path
import re

ADAPTER_REVISION = "G88"
STOCK67 = "Gufo-ci-db9b741c"
NATIVE68 = "OwnGufo-G68-db9b741c"
NATIVE69 = "OwnGufo-G69-fbb2a8cb"
NATIVE70 = "OwnGufo-G70-cb2674bb"
NATIVE71 = "OwnGufo-G71-3eeeacf6"
NATIVE72 = "OwnGufo-G72-9f626137"
NATIVE73 = "OwnGufo-G73-4da5cd87"
NATIVE79 = "OwnGufo-G79-4da5cd87"
NATIVE80 = "OwnGufo-G80-4da5cd87"
NATIVE81 = "OwnGufo-G81-4da5cd87"
NATIVE82 = "OwnGufo-G82-4da5cd87"
NATIVE83 = "OwnGufo-G83-4da5cd87"
NATIVE84 = "OwnGufo-G84-4da5cd87"
NATIVE85 = "OwnGufo-G85-4da5cd87"
NATIVE86 = "OwnGufo-G86-4da5cd87"
NATIVE87 = "OwnGufo-G87-4da5cd87"
NATIVE88 = "OwnGufo-G88-4da5cd87"
CAPACITY = (NATIVE71, NATIVE72, NATIVE73, NATIVE79, NATIVE80, NATIVE81, NATIVE82, NATIVE83, NATIVE84, NATIVE85, NATIVE86, NATIVE87, NATIVE88)
COUNTED = (NATIVE69, NATIVE70, *CAPACITY)
NATIVES = (NATIVE68, *COUNTED)
PINNED = (STOCK67, *NATIVES)
NATIVE_MARKERS = (b"OWNGUFO_STRICT_VRAM", b"event=nano_upload", b"event=strict_vram")
WAVE69 = (b"event=gpu_wait_gave_up:", b"event=qwen_plan")
WAVE70 = (b"event=nano_plan", b"Strict VRAM refused combined Nano MTP plan")
WAVE71 = (b"event=capacity_plan", b"Strict Nano requires the serving memory plan", b"pin_host", b"pin_direct",
          b"commit_reserve", b"out of host memory while loading the model")
WAVE72 = (b"event=nano_lookup hit=1", b"event=nano_mtp source=top", b"event=nano_mtp source=lanes",
          b"event=nano_vision encoded=", b"later_bytes=%llu")
STRICT72 = NATIVE_MARKERS + WAVE69 + WAVE70 + WAVE71 + WAVE72
WAVE73 = (b"event=nano_drafts", b"event=nano_prefill", b"event=nano_wide", b"event=nano_wait",
          b"event=nano_head", b"OWNGUFO_TRACE73")
STRICT73 = STRICT72 + WAVE73
WAVE79 = (b"event=nano_cost79", b"event=nano_index79", b"identity_rows=")
STRICT79 = STRICT73 + WAVE79
WAVE80 = (b"event=nano_filter80", b"OWNGUFO_PREFILL80", b"event=nano_q8_80", b"OWNGUFO_Q8_BASE80")
STRICT80 = STRICT79 + WAVE80
WAVE81 = (b"OWNGUFO_BASE81", b"fast81=", b"possible81=", b"skip81=", b"probe81=", b"guided81=")
STRICT81 = STRICT80 + WAVE81
WAVE82 = (b"event=nano_host82", b"OWNGUFO_NANO_CACHE82", b"Nano cache commitment exceeds host plan",
          b"event=nano_cache82", b"event=qwen_view82 crlf=1", b"event=qwen_dflash82 state_bytes=",
          b"event=qwen_vision82 images=", b"event=qwen_rows82 slots=", b"event=qwen_borrow82 hits=",
          b"event=qwen_verify82 sampled=", b"event=cache_registration82 result=fatal reason=unregister",
          b"event=cache_registration82 result=denied reason=address")
STRICT82 = STRICT81 + WAVE82
WAVE83 = (b"event=nano_lookup83 window=262144 beyond16k=1",
          b"event=nano_draft83 mode=single lead=512 rest=1024",
          b"event=nano_draft83 mode=batch lead=512 rest=1024",
          b"event=nano_penalty83 result=compact", b"event=nano_penalty83 result=full")
STRICT83 = STRICT82 + WAVE83
WAVE84 = (b"event=nano_decode84 action=", b"reads84=%zu selective84=%zu retained84=%zu")
STRICT84 = STRICT83 + WAVE84
WAVE85 = (b"event=nano_minp85 result=compact", b"event=nano_minp85 result=full", b"event=qwen_head85 target=bf16 draft=q8_0")
STRICT85 = STRICT84 + WAVE85
WAVE86 = (b"event=nano_verify86 source=", b"event=nano_mtp86 k=8 phase=launch",
          b"event=nano_mtp86 k=32 phase=launch", b"OWNGUFO_ARGMAX86")
STRICT86 = STRICT85 + WAVE86
WAVE87 = (b"event=nano_step87 source=", b"event=nano_lookup87 active=", b"event=nano_head87 rows=3",
          b"OWNGUFO_MTP87", b"OWNGUFO_DENSE87", b"OWNGUFO_PROFILE87")
STRICT87 = STRICT86 + WAVE87
WAVE88 = (b"event=nano_gpu88 rows=", b"event=nano_mtp88 ", b"event=nano_lookup88 active=",
          b"G89 Nano extended checkpoint admission", b"OWNGUFO_MX88", b"OWNGUFO_GPU88", b"OWNGUFO_MTP88", b"OWNGUFO_LOOKUP88")
STRICT88 = STRICT87 + WAVE88
INDEXED = {72: STRICT72, 73: STRICT73, 79: STRICT79, 80: STRICT80, 81: STRICT81, 82: STRICT82, 83: STRICT83, 84: STRICT84, 85: STRICT85, 86: STRICT86, 87: STRICT87, 88: STRICT88}
INDEX_LABELS = {72: NATIVE72, 73: NATIVE73, 79: NATIVE79, 80: NATIVE80, 81: NATIVE81, 82: NATIVE82, 83: NATIVE83, 84: NATIVE84, 85: NATIVE85, 86: NATIVE86, 87: NATIVE87, 88: NATIVE88}
STOCK_SHA = "6043a0498399fb8598be19f737b3fa43b45bbbe6f7170c997ef44885ae0e4910"
# Native assembly writes the verified native hash beside the adapter, never in the exchangeable engine folder.
def native_hash():
    try:
        value = Path(__file__).with_name("native68.sha256").read_text(encoding="ascii").strip()
    except FileNotFoundError:
        return None
    except (OSError, UnicodeError):
        raise ValueError("Unreadable native engine pin. Restore the complete native adapter.") from None
    if not re.fullmatch(r"[a-f0-9]{64}", value):
        raise ValueError("Invalid native engine pin. Restore the complete native adapter.")
    return value

G64 = "bf2a359093c3db5b4d6256697fcc03270db9202610b28eabe767d879e48e790b"
UP44 = "cd66ac8f4bc83663a0ea29a132589c8e6bec9e1fc8f443c2cf7106833f0f73a0"
FIXED = "af89140170e1c4faac77ef2759ae699a0d16d5edca372ed6830d0167c5c0a79b"
FIXED_LABEL = "Gufo-ci-c8fe0858"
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


def verify_hip71(home, generation=71):
    # The PR changes only the host runtime. Do not silently mix a G71
    # executable with an older runtime left over in the same folder.
    try:
        expected = Path(__file__).with_name("hip71.sha256").read_text(encoding="ascii").strip()
        with (home / "amdhip64_7.dll").open("rb") as f:
            actual = hashlib.file_digest(f, "sha256").hexdigest()
    except (OSError, UnicodeError):
        raise ValueError(f"Missing G{generation} HIP runtime or pin. Restore the complete G{generation} package.") from None
    if expected != actual:
        raise ValueError(f"Unmatched G{generation} HIP runtime. Restore the complete G{generation} package.")


# G87 adds nano_head87. Its prefix cannot stand in for the original
# nano_head event, even if both strings occur at the same indexed offset.
_HEAD_EVENT = re.compile(rb"event=nano_head(?![0-9])")


def marker_offset(binary, key, generation):
    if generation >= 87 and key == b"event=nano_head":
        hit = _HEAD_EVENT.search(binary)
        return hit.start() if hit else -1
    return binary.find(key)


def _at_marker(binary, offset, key, generation):
    if generation >= 87 and key == b"event=nano_head":
        return _HEAD_EVENT.match(binary, offset) is not None
    return binary[offset:offset + len(key)] == key


def marker_offsets(binary, generation=72):
    markers = INDEXED[generation]
    offsets = [marker_offset(binary, k, generation) for k in markers]
    if -1 in offsets:
        raise ValueError(f"Incomplete G{generation} engine markers")
    return " ".join(map(str, offsets))


def _matches(binary, digest, generation, markers):
    # The package builder already found every marker. Verify its position
    # directly after hashing the executable. No cache of trusted file data.
    # One 12-digit offset per fixed marker and one separating space.
    # 54 nine-digit offsets already exceed the former 512-byte ceiling.
    limit = max(512, 13 * len(markers) - 1)
    try:
        index = Path(__file__).with_name(f"native{generation}.index")
        with index.open("r", encoding="ascii") as f:
            raw = f.read(limit + 1)
    except FileNotFoundError:
        return False
    except (OSError, UnicodeError):
        raise ValueError(f"Unreadable G{generation} engine index") from None
    if digest != native_hash():
        # A stock engine in an exchangeable gufo folder has its own policy.
        return False
    fields = raw.split()
    if (len(raw) > limit or len(fields) != len(markers)
            or any(not re.fullmatch(r"[0-9]{1,12}", value) or
                   not _at_marker(binary, int(value), key, generation)
                   for key, value in zip(markers, fields))):
        raise ValueError(f"Invalid G{generation} engine index. Restore the complete G{generation} package.")
    return True


def identity(home):
    with (home / "gufo.exe").open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
        label = {STOCK_SHA: STOCK67, G64: "OwnGufo-G64", UP44: "Gufo-v0.44.0", FIXED: FIXED_LABEL, UP45: "Gufo-v0.45.0"}.get(digest, "external")
        if label == "external":
            if f.seek(0, 2):
                with mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as binary:
                    for generation in reversed(INDEXED):
                        markers = INDEXED[generation]
                        if not _matches(binary, digest, generation, markers):
                            continue
                        # Truncating an index cannot downgrade a newer engine.
                        if any(binary.find(key) >= 0 for key in STRICT88[len(markers):]):
                            raise ValueError(f"G{generation} engine index conflicts with newer engine markers")
                        if any(Path(__file__).with_name(f"native{n}.index").exists()
                               for n in INDEXED if n != generation):
                            raise ValueError(f"G{generation} engine index conflicts with another engine index")
                        verify_hip71(home, generation)
                        return INDEX_LABELS[generation], digest
                    marker = binary.find(NATIVE_MARKERS[0]) >= 0
                    if not marker and any(binary.find(key) >= 0 for key in NATIVE_MARKERS[1:] + WAVE73 + WAVE79 + WAVE80 + WAVE81 + WAVE82 + WAVE83 + WAVE84 + WAVE85 + WAVE86 + WAVE87 + WAVE88):
                        raise ValueError("Incomplete strict allocator markers")
                    if marker and any(binary.find(x) >= 0 for x in WAVE88):
                        raise ValueError("Missing or unmatched G88 engine index. Restore the complete G88 package.")
                    if marker and any(binary.find(x) >= 0 for x in WAVE87):
                        raise ValueError("Missing or unmatched G87 engine index. Restore the complete G87 package.")
                    if marker and any(binary.find(x) >= 0 for x in WAVE86):
                        raise ValueError("Missing or unmatched G86 engine index. Restore the complete G86 package.")
                    if marker and any(binary.find(x) >= 0 for x in WAVE85):
                        raise ValueError("Missing or unmatched G85 engine index. Restore the complete G85 package.")
                    if marker and any(binary.find(x) >= 0 for x in WAVE84):
                        raise ValueError("Missing or unmatched G84 engine index. Restore the complete G84 package.")
                    if marker and any(binary.find(x) >= 0 for x in WAVE83):
                        raise ValueError("Missing or unmatched G83 engine index. Restore the complete G83 package.")
                    if marker and any(binary.find(x) >= 0 for x in WAVE82):
                        raise ValueError("Missing or unmatched G82 engine index. Restore the complete G82 package.")
                    if marker and any(binary.find(x) >= 0 for x in WAVE81):
                        raise ValueError("Missing or unmatched G81 engine index. Restore the complete G81 package.")
                    if marker and any(binary.find(x) >= 0 for x in WAVE80):
                        raise ValueError("Missing or unmatched G80 engine index. Restore the complete G80 package.")
                    if marker and any(binary.find(x) >= 0 for x in WAVE79):
                        raise ValueError("Missing or unmatched G79 engine index. Restore the complete G79 package.")
                    if marker and digest != native_hash():
                        raise ValueError("Unmatched G68/G69/G70/G71/G72/G73/G79/G80/G81/G82/G83/G84/G85/G86/G87/G88 engine. Restore the matching adapter and gufo folders.")
                    if marker:
                        if not all(binary.find(x) >= 0 for x in NATIVE_MARKERS):
                            raise ValueError("Incomplete strict allocator markers")
                        extra = sum(binary.find(x) >= 0 for x in WAVE69)
                        if extra not in (0, len(WAVE69)):
                            raise ValueError("Incomplete G69 engine markers")
                        joint = sum(binary.find(x) >= 0 for x in WAVE70)
                        if joint and (not extra or joint != len(WAVE70)):
                            raise ValueError("Incomplete G70 engine markers")
                        counted = sum(binary.find(x) >= 0 for x in WAVE71)
                        if counted and (not joint or counted != len(WAVE71)):
                            raise ValueError("Incomplete G71 engine markers")
                        current = sum(binary.find(x) >= 0 for x in WAVE72)
                        if current and (not counted or current != len(WAVE72)):
                            raise ValueError("Incomplete G72 engine markers")
                        latest = sum(binary.find(x) >= 0 for x in WAVE73)
                        if latest and (not current or latest != len(WAVE73)):
                            raise ValueError("Incomplete G73 engine markers")
                        label = (NATIVE73 if latest else NATIVE72 if current else NATIVE71 if counted
                                 else NATIVE70 if joint else NATIVE69 if extra else NATIVE68)
    if label in CAPACITY:
        verify_hip71(home, {NATIVE71: 71, NATIVE72: 72, NATIVE73: 73}[label])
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

def queue_policy(label, profile, draft, choice, env):
    """Only modify the private child env, never guess from a version string."""
    tag, fix = {**dict.fromkeys((*PINNED, FIXED_LABEL), ("fixed","present")), "Gufo-v0.45.0": ("stock45","absent"),
                "Gufo-v0.44.0": ("stock44","absent"), "OwnGufo-G64": ("g64","unknown")
                }.get(label, ("external","unknown"))
    key = "GPU_MAX_HW_QUEUES"
    inherited = any(k.upper() == key for k in env)
    policy = "inherited" if inherited else "engine"
    affected = tag == "stock45" and profile == "gufo-nano" and draft == "mtp"
    if choice == "3":
        if not affected:
            raise ValueError("--nano-queues 3 requires the original Windows Gufo 0.45.0 with Nano MTP. Use auto.")
        if inherited:
            raise ValueError("--nano-queues 3 conflicts with an inherited GPU_MAX_HW_QUEUES. Use auto.")
        env[key] = "3"
        policy = "probe3"
    elif choice not in ("auto", "inherit"):
        raise ValueError("Invalid --nano-queues. Use auto.")
    return (f"event=queue_policy engine={tag} policy={policy} fix={fix}"
            f" affected={int(affected)} concurrency=unknown")


def verify_version(label, reported):
    # A main-branch CI build can report a development version, or no revision.
    expected = {"Gufo-v0.44.0": "0.44.0", "Gufo-v0.45.0": "0.45.0"}.get(label)
    if expected and reported != "unknown" and reported != expected:
        raise EngineMismatch("Engine version conflicts with the selected release. Replace the whole gufo folder.")
    return "match" if expected and reported != "unknown" else "unknown"


class EngineMismatch(RuntimeError):
    """A permanent mismatch after readiness, do not poll for six minutes."""
