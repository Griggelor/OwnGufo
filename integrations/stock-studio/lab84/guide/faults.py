"""Mutate private generated translation units. Require an actual assertion failure (Linux)."""
import argparse
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import guide84


def test(clean):
    text = guide84.source(clean)
    faults = [
        ("tie", "if (candidate < first)", "if (candidate.score > first.score)"),
        ("repeat", "i != best && candidate < runner", "i != best && candidate.id != first.id && candidate < runner"),
        ("opener", " || opener == next", ""),
        ("stop", "std::ranges::find(stops, next) != stops.end()", "!next"),
        ("cut64", "*exact, guide.rule.vocab", "exact->first(std::min<size_t>(64, exact->size())), guide.rule.vocab"),
        ("budget", "const bool close = !i && forced.has_value();", "const bool close = false;"),
        ("grammar", "state.HasConstraint() || !budget", "!budget"),
    ]
    with tempfile.TemporaryDirectory() as work:
        exe = Path(work) / "mutant"
        for label, old, new in faults:
            mutant = guide84.app.once(text, old, new)
            subprocess.run([os.environ.get("CXX", "g++"), "-std=c++20", "-O0", "-ffp-contract=off",
                            "-I", str(guide84.ROOT / "lab83"), "-x", "c++", "-", "-o", str(exe)],
                           input=mutant, text=True, check=True, timeout=120)
            result = subprocess.run([exe], capture_output=True, text=True, timeout=30, cwd=work)
            if result.returncode != -signal.SIGABRT or "Assertion" not in result.stderr:
                raise RuntimeError(f"{label} not caught by assertion: {result.returncode}")
            print(f"{label}: detected")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("clean", type=Path)
    test(cli.parse_args().clean)
