"""Build the row-ownership experiment against the actual, patched R2 sources."""
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def read(path, digest):
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"source mismatch {path}")
    return data.decode("utf8")


def main():
    if len(sys.argv) != 2 or not __debug__:
        raise SystemExit("python3 -I -B check.py G82R2_PATCHED_GUFO")
    root = Path(sys.argv[1]) / "src/families/qwen/qwen4exp_engine"
    engine = read(root / "engine.cpp", "da6610fc192588000a836039dadb89697ff3c14bd96c59d40752426c8edbec6f")
    draft = read(root / "dflash2.cpp", "8cf277d594ed4b9c2dacd927c744974992de4f5e2d413fbd71585885717c2722")
    with tempfile.TemporaryDirectory() as d:
        path = Path(d)
        (path/"methods.inc").write_text(
            draft[draft.index("void Dflash2::StoreContext("):draft.index("void Dflash2::Encode(")] +
            engine[engine.index("void Session::D2Commit("):engine.index("void Session::D2CheckpointWindow(")])
        subprocess.run(["g++", "-std=c++20", "-Wall", "-Wextra", "-Werror", "-O1",
                        "-fsanitize=undefined,address", "-fno-sanitize-recover=all", "-no-pie",
                        "-I", d, "-x", "c++", HERE/"row.cpp.in", "-o", path/"test"], check=True)
        subprocess.run([path/"test"], check=True)
    # Sensitivity only. No timing samples. Upper bound for unchanged tokens,
    # same verification cost, free handoff and fully hidden drafter.
    table = read(HERE.parent.parent/"lab88/width/gufo.inc",
                 "1564fa6c786ee4addb81a956edd6662a9dc82b38d7aeabc6ccf86acb82152913")
    base = [float(x) for x in re.search(r"\.one = \{(.*?)\}", table)[1].split(",")]
    cost = float(re.search(r"\.draft = ([\d.]+),", table)[1])
    assert len(base) == 9 and cost == 1.6
    for context in (0, 123644, 130000, 262112):
        for rows in (2, 4, 8):
            verify = base[rows] + min(context, 262144)/4096 * (0.1+0.02*(rows-1))
            ceiling = 100*cost/verify
            assert 0 < ceiling < 12.5
            print(f"{context:6d} positions rows={rows} verify={verify:.4f} ms "
                  f"ideal gain={ceiling:.2f}%")


if __name__ == "__main__":
    main()
