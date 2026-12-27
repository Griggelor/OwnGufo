"""Linux only. Require three intentional defects to fail at the expected assertions."""
import argparse
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import guide85

FAULTS = [
    ("sign", "bits & kSign85 ? bits : bits ^ 0x7fffffffu",
     "bits & kSign85 ? bits ^ kSign85 : ~bits", "order85()"),
    ("bucket", "std::sort(begin, limit);", "", "order85()"),
    ("whole", "PickNear85(g, *row, kWholeWindow, pos, state, stats)",
     "std::optional<int>{}", "select85::cases()"),
]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("clean", type=Path)
    code = guide85.source(cli.parse_args().clean)
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "mutant"
        for name, old, new, location in FAULTS:
            mutant = guide85.ref.app.once(code, old, new)
            subprocess.run([os.environ.get("CXX", "g++"), "-std=c++20", "-O1", "-ffp-contract=off",
                            "-I", str(guide85.ROOT / "lab83"), "-x", "c++", "-", "-o", str(exe)],
                           input=mutant, text=True, check=True, timeout=120)
            run = subprocess.run([exe], capture_output=True, text=True, timeout=120,
                                 env=dict(os.environ, OWNGUFO_BASE81="0", LC_ALL="C"))
            if (run.returncode != -signal.SIGABRT or location not in run.stderr
                    or "Assertion" not in run.stderr or "a == b" not in run.stderr):
                raise RuntimeError(f"unexpected {name} result {run.returncode}: {run.stderr}")
            print(f"{name} rejected by {location}")
