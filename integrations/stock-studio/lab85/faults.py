"""Falsify the dense oracle via deliberately incorrect host address calculations."""
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parent))
import held

INDEX = "min(t0 + tt, rows - 1)"


def run(root):
    code = held.generate(root, False)
    if code.count(INDEX) != 6:
        raise ValueError("unexpected row fetches")
    q = f"static_cast<std::size_t>({INDEX})"
    w = f"w[{INDEX}"
    faults = {
        "both": code.replace(INDEX, f"({INDEX}%7)"),
        "query": code.replace(q, q[:-1] + "%7)"),
        "weight": code.replace(w,w+"%7"),
        "columns": held.once(code, "held85[j<4?j:j+8]", "held85[j]"),
    }
    with tempfile.TemporaryDirectory() as work:
        exe = Path(work)/"fault"
        for name, mutant in faults.items():
            if mutant == code:
                raise ValueError("no mutation")
            subprocess.run(["g++","-std=c++20","-O3","-march=native","-ffp-contract=off",
                            "-fno-strict-aliasing","-x","c++","-","-o",exe],
                           input=mutant, text=True, check=True, timeout=180)
            got = subprocess.run([exe], capture_output=True, text=True, timeout=180)
            if got.returncode != 1 or got.stderr.strip() not in {
                    "FAIL held85 threshold drift","FAIL held85 split drift",
                    "FAIL held85 varied value","FAIL held85 dense IDs"}:
                raise ValueError((name, got.returncode, got.stderr))
            print(name, "detected", got.stderr.strip())


if __name__ == "__main__":
    run(Path(sys.argv[1]))
