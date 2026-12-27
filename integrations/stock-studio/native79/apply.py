"""OwnGufo G79, cumulative overlay for gufo-org/gufo 4da5cd87."""
import argparse
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def module(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


previous = module(HERE.parent / "native73/apply.py")
index, mtp = (module(HERE / n) for n in ("index.py", "mtp.py"))
QWEN = "src/families/qwen/qwen4exp_engine/rocm/kernels.hip.cpp"
EXTRA = json.loads((HERE / "pins.json").read_text())
FILES = {**previous.FILES, **EXTRA}
HEADER = previous.HEADER


def reduction(src):
    # gufo-org/gufo#2632. Restrict source-ordered RMS reduction to the two
    # paths of HcCombineKernel. No changes to the other BlockSum users.
    start = src.index("__global__ void HcCombineKernel(")
    stop = src.index("\n}", start)
    kernel = src[start:stop]
    old = "ss = BlockSum(ss, shared);"
    if kernel.count(old) != 2:
        raise ValueError("Qwen4 combine branches changed")
    return src[:start] + kernel.replace(old, "ss = BlockSum<true>(ss, shared);") + src[stop:]


def transform(name, raw):
    if name == QWEN:
        return reduction(raw)
    src = previous.transform(name, raw) if name in previous.FILES else raw
    return mtp.transform(name, index.transform(name, src))


def apply(root):
    # The G68 entrypoint validates all input hashes and builds all new texts
    # before writing the first file. Extend its manifest only for this run.
    base = previous.prev.prev.base
    old_files, old_transform = base.FILES, base.transform
    try:
        base.FILES, base.transform = FILES, transform
        previous.apply(root)
    finally:
        base.FILES, base.transform = old_files, old_transform
    print("G79 Nano index, speculative verification and Qwen4 RMS installed")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    apply(cli.parse_args().root)
