"""Inject incorrect packed addresses into the CPU fallback comparison."""
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compact


def main(root):
    code = compact.generate(root, False)
    item = "map[1 + min(t0 + tt, rows - 1)]"
    with tempfile.TemporaryDirectory() as work:
        for i, pattern in enumerate(("size_t>({})", "w[{} *", "pos0 + {};")):
            before = pattern.format(item)
            bad = compact.once(code, before, pattern.format("min(t0 + tt, rows - 1)"))
            path = Path(work) / f"bad{i}"
            subprocess.run(["g++", "-std=c++20", "-O2", "-fno-strict-aliasing", "-ffp-contract=off",
                            "-x", "c++", "-", "-o", path], input=bad, text=True, check=True, timeout=120)
            result = subprocess.run([path], capture_output=True, timeout=60)
            if result.returncode != 1 or result.stderr.strip() != b"FAIL compact83 mapped score":
                raise ValueError(f"mutation {i} escaped or failed for another reason")
            print(("query", "weight", "position")[i], "drift detected", flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
