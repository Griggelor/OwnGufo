"""OwnGufo G80, cumulative overlay for gufo-org/gufo 4da5cd87."""
import argparse
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent


def module(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


previous = module(HERE.parent / "native79/apply.py")
prefill = module(HERE / "prefill.py")
epilogue = module(HERE / "epilogue.py")
FILES = previous.FILES
HEADER = previous.HEADER


def transform(name, raw):
    src = previous.transform(name, raw)
    if name == epilogue.UNIT:
        return epilogue.specialize(src)
    return prefill.transform(name, src)


def apply(root):
    # Use G79's full manifest and our cumulative transform in G68's
    # hash-checked writer. Pass through G73 without reinstalling G79.
    base = previous.previous.prev.prev.base
    old_files, old_transform = base.FILES, base.transform
    try:
        base.FILES, base.transform = FILES, transform
        previous.previous.apply(root)
    finally:
        base.FILES, base.transform = old_files, old_transform
    print("G80 grouped Nano prefill overflow checks and full Q8 specialization installed over G79")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    apply(cli.parse_args().root)
