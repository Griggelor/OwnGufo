"""Profiles from Gufo v0.44.0's Windows extension manifests. No model downloads."""
from dataclasses import dataclass
from pathlib import Path

from vision import PROJECTOR as MMPROJ, WIDTH, choose_projector

MODEL = "NemoChonk-Nano-95B-A7B-Preview-UD-Q4_K_XL-00001-of-00002.gguf"
SECOND = MODEL.replace("-00001-", "-00002-")
MTP = "mtp-NemoChonk-Nano-95B-A7B-Preview-Q8_0.gguf"



@dataclass(frozen=True)
class Profile:
    name: str
    first: str
    mtp: str | None
    dflash: str | None

    @property
    def quant(self):
        return "UD-Q8_K_XL" if "UD-Q8" in self.first else "UD-Q4_K_XL"


PROFILES = (
    Profile("gufo-nano", MODEL, MTP, None),
    Profile("gufo-flash-next", "Qwen3.8-Flash-Next-UD-Q4_K_XL-00001-of-00004.gguf",
            "mtp-Qwen3.8-Flash-Next-shared-Q8_0.gguf", "Qwen3.8-Flash-Next-DFlash2-Q4_K_M.gguf"),
    Profile("gufo-qwen4-q4", "Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf",
            "mtp-Qwen4-35B-A3B-Q8_0.gguf", "Qwen4-35B-A3B-DFlash2-Q4_K_M.gguf"),
    Profile("gufo-qwen4-q8", "Qwen4-35B-A3B-UD-Q8_K_XL-00001-of-00002.gguf",
            None, "Qwen4-35B-A3B-DFlash2-Q4_K_M.gguf"),
)


@dataclass(frozen=True)
class Components:
    model: Path
    draft: Path
    mmproj: Path | None
    profile: Profile
    mode: str
    projector_replaced: bool = False


def _file(path: Path, label: str) -> Path:
    path = path.expanduser().absolute()
    if not path.is_file() or path.suffix.lower() != ".gguf":
        raise ValueError(f"{label} must be an existing GGUF file.")
    return path


def _one(paths, label):
    # Keep logical filenames when a Hub snapshot points at content-addressed blobs.
    found = list({p.resolve(): p.absolute() for p in paths if p.is_file()}.values())
    if not found:
        raise ValueError(f"Missing {label}. Check the model components.")
    if len(found) != 1:
        raise ValueError(f"Ambiguous {label}. Select one explicitly.")
    return found[0]


def first_split(model):
    selected = Path(model).expanduser().absolute()
    if selected.is_dir():
        first = _one((base / p.first for p in PROFILES for base in (selected, selected / p.quant)),
                     "first GGUF split")
    else:
        first = _file(selected, "Model")
    profile = next((p for p in PROFILES if first.name.casefold() == p.first.casefold()), None)
    if not profile:
        if "qwen4" in first.name.casefold():
            raise ValueError("Select Qwen4-35B-A3B-UD-Q4_K_XL or UD-Q8_K_XL, split 00001-of-00002.gguf. Q8 requires DFlash2.")
        raise ValueError("Select the first supported Nano, Flash-Next or Qwen4 GGUF split.")
    return first, profile


def offload_count(model):
    """llama.cpp needs all GGUF blocks plus the output. Never count a separate MTP file."""
    first, profile = first_split(model)
    arch = b"nemochonk" if profile.name == "gufo-nano" else b"qwen4exp"
    with first.open("rb") as f:
        # Metadata only. Bound bytes, fields and variable-length array work.
        limit = min(first.stat().st_size, 64 << 20)

        def read(n):
            if n > limit - f.tell():
                raise ValueError
            data = f.read(n)
            if len(data) != n:
                raise ValueError
            return data

        def number(n=4):
            return int.from_bytes(read(n), "little")

        def skip(n):
            if n > limit - f.tell():
                raise ValueError
            f.seek(n, 1)

        if read(4) != b"GGUF" or number() not in (2, 3) or not number(8):
            raise ValueError
        fields = number(8)
        if fields > 65536:
            raise ValueError
        architecture = blocks = None
        strings_left = 1 << 20
        for _ in range(fields):
            length = number(8)
            if not 0 < length <= 65535:
                raise ValueError
            key, kind = read(length), number()
            if key == b"general.architecture":
                if architecture is not None or kind != 8 or number(8) != len(arch):
                    raise ValueError
                architecture = read(len(arch))
            elif key == arch + b".block_count":
                if blocks is not None or kind != 4:
                    raise ValueError
                blocks = number()
            else:
                count = 1
                if kind == 9:
                    kind, count = number(), number(8)
                if kind in WIDTH:
                    skip(WIDTH[kind] * count)
                elif kind == 8 and count <= strings_left:
                    strings_left -= count
                    for _ in range(count):
                        skip(number(8))
                else:
                    raise ValueError
        if architecture != arch or not blocks:
            raise ValueError
        return blocks + 1


def _component_dirs(first, profile):
    folder = first.parent
    root = folder.parent if folder.name.casefold() == profile.quant.casefold() else folder
    return list(dict.fromkeys([folder, root, root / "MTP", root / "mmproj", root / "vision",
                               root / "DFlash2", root / "dflash"]))

def flash_mtp_option(parts):
    """Only for offline comparison when the default resolver selected DFlash2."""
    if parts.profile.name != "gufo-flash-next" or parts.mode != "dflash2":
        return None
    dirs = _component_dirs(parts.model, parts.profile)
    paths = [d / parts.profile.mtp for d in dirs]
    if not any(p.is_file() for p in paths):
        return None
    mtp = _one(paths, "MTP model")
    return resolve(str(parts.model), mtp_model=str(mtp), studio=True)


def resolve(model: str, mtp_model: str | None = None, mmproj: str | None = None,
            dflash_model: str | None = None, *, studio: bool = False, no_mmproj_auto: bool = False) -> Components:
    """Only search the selected repository. Never borrow another model's projector."""
    first, profile = first_split(model)
    shards = [first]
    for i in range(2, int(profile.first[-10:-5]) + 1):
        shards.append(_file(first.with_name(profile.first.replace("-00001-", f"-{i:05d}-")),
                            "Second" if i == 2 else f"Split {i}"))

    dirs = _component_dirs(first, profile)

    def sidecar(explicit, name, label):
        return _file(Path(explicit), label) if explicit is not None else _one((d / name for d in dirs), label)

    if mtp_model and dflash_model:
        raise ValueError("Choose only one draft source.")
    if (mtp_model and not profile.mtp) or (dflash_model and not profile.dflash):
        raise ValueError("Draft type not supported by this Gufo profile.")
    use_dflash = bool(dflash_model or (profile.dflash and not mtp_model and
                      (not profile.mtp or any((d / profile.dflash).is_file() for d in dirs))))
    if use_dflash:
        draft = sidecar(dflash_model, profile.dflash, "DFlash2 model")
    else:
        draft = sidecar(mtp_model, profile.mtp, "MTP model")
    supplied = _file(Path(mmproj), "vision projector") if mmproj is not None else None
    if no_mmproj_auto and supplied is None:
        if not studio or profile.name != "gufo-nano":
            raise ValueError("Text-only --no-mmproj-auto requires a Nano model in Studio mode.")
        projector, replaced = None, False
    else:
        projector, replaced = choose_projector(supplied, dirs, profile.name == "gufo-nano", studio)
    parts = Components(first, draft, projector, profile, "dflash2" if use_dflash else "mtp", replaced)
    paths = [*shards, parts.draft]
    if parts.mmproj is not None:
        paths.append(parts.mmproj)
    if len({p.resolve() for p in paths}) != len(paths):
        raise ValueError("Model components must be distinct files.")
    for path in paths:
        with path.open("rb") as f:
            if f.read(4) != b"GGUF":
                raise ValueError("Bad GGUF header. Check the selected model components.")
    return parts


def command(exe, parts: Components, port: int, alias: str, context: int) -> list[str]:
    """Build an argv vector without a shell or public network listener."""
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("Port must be an integer from 1 to 65535.")
    if type(context) is not int or context <= 0:
        raise ValueError("Context must be a positive integer.")
    if not isinstance(alias, str) or not alias.strip():
        raise ValueError("A nonempty served model alias is required.")
    if not str(exe).strip():
        raise ValueError("A Gufo executable is required.")
    # Clap reads a separate leading dash as an option, even after the
    # adapter parsed --alias=... correctly. Keep such names attached.
    served = ["--served-model-name=" + alias] if alias.startswith("-") else ["--served-model-name", alias]
    return [str(exe), "serve", "--host", "127.0.0.1", "--port", str(port),
            "llm", "--model", str(parts.model), *served,
            "--sessions", "1", "--context", str(context), "--speculative", parts.mode,
            "--dflash-model" if parts.mode == "dflash2" else "--mtp-model",
            str(parts.draft), *([] if parts.mmproj is None else ["--mmproj", str(parts.mmproj)])]
