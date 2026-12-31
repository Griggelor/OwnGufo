"""Apply the G88 overlays to the exact G87 inputs in a private staging tree."""
from pathlib import Path
import hashlib
import json
import sys
import tempfile

HERE = Path(__file__).resolve().parent
BASE = Path("src/models/nemochonk_nano")


def apply(root):
    sys.path.insert(0, str(HERE))
    try:
        import mtp, lookup, gpu, scratch
    finally:
        sys.path.pop(0)
    pins = json.loads((HERE / "sources.json").read_bytes())
    original = {}
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        for name, pair in pins.items():
            src = root / BASE / name
            data = src.read_bytes()
            # G87 preserves CRLF on HIP files from the Windows checkout.
            canonical = data.replace(b"\r\n", b"\n")
            if src.is_symlink() or hashlib.sha256(canonical).hexdigest() != pair[0]:
                raise ValueError(f"G88 wrong G87 input {name}")
            original[src] = data
            target = stage / BASE / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(canonical)
        for module in (mtp, lookup, gpu, scratch):
            module.apply(stage)
        for name, pair in pins.items():
            if hashlib.sha256((stage / BASE / name).read_bytes()).hexdigest() != pair[1]:
                raise ValueError(f"G88 output mismatch {name}")
        changed = []
        try:
            for name in pins:
                dest = root / BASE / name
                changed.append(dest)
                dest.write_bytes((stage / BASE / name).read_bytes())
        except OSError:
            for dest in changed:
                dest.write_bytes(original[dest])
            raise
    print("G88 overlays verified", len(pins), "files")


if __name__ == "__main__":
    apply(Path(sys.argv[1]))
