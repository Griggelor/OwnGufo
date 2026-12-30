"""Run from any directory with the unmodified G82R3 root as argument."""
import hashlib
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parents[1] / "native83/qwen.py"
Q = runpy.run_path(str(SCRIPT))
EXPECTED = "d4c3021689faa354a15dab630d7dd8c4af100a0b424942a7ad27c227c3141fc3"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def verify(root, sanitize=False):
    source = (root / Q["SOURCE"]).read_bytes().replace(b"\r\n", b"\n")
    with tempfile.TemporaryDirectory() as temp:
        scratch = Path(temp)
        target = scratch / Q["SOURCE"]
        target.parent.mkdir(parents=True)
        for sep in (b"\n", b"\r\n"):
            target.write_bytes(source.replace(b"\n", sep))
            subprocess.run([sys.executable, "-IB", SCRIPT, temp], check=True, timeout=10)
            data = target.read_bytes()
            lf = data.replace(b"\r\n", b"\n")
            require(data == lf.replace(b"\n", sep), "line endings")
            require(hashlib.sha256(lf).hexdigest() == EXPECTED, "output pin")
        for bad in (data, source + b"\n", source[:-1]):
            target.write_bytes(bad)
            try:
                Q["apply"](scratch)
            except ValueError as exc:
                require("input mismatch" in str(exc), "failure reason")
            else:
                raise RuntimeError("modified tree accepted")
            require(target.read_bytes() == bad, "invalid source changed")
        s = lf.decode()
        kernel = s[s.index("template<int K, int T>\n__launch_bounds__(256) static", s.index("// G83:")):
                   s.index("template<int K, int T = 1>", s.index("// G83:"))]
        dispatch = s[s.index("  // Full QKV,"):s.index("  switch (tokens)", s.index("  // Full QKV,"))]
        require(s.replace(Q["KERNEL"], "").replace(dispatch, "").encode() == source, "fallback changed")
        (scratch / "dispatch.inc").write_text(dispatch)
        for mutant in (False, True):
            body = kernel.replace("float(dot)", "float(dot + 1)") if mutant else kernel
            (scratch / "device.inc").write_text(body)
            exe = scratch / "check"
            extra = ["-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie"] if sanitize else []
            subprocess.run(["g++", *extra, "-std=c++20", "-O2", "-ffp-contract=off",
                            "-Wall", "-Wextra", "-Wno-unknown-pragmas", "-Werror",
                            "-I", temp, HERE / "check.cpp", "-o", exe], check=True, timeout=90)
            run = subprocess.run([exe], capture_output=True, text=True, timeout=90)
            if mutant:
                require(run.returncode == 3 and "mismatch K=" in run.stderr, "mutation undetected")
                print("dot + 1 rejected")
            else:
                require(run.returncode == 0, f"{run.returncode} {run.stdout} {run.stderr}")
                print(run.stdout, end="")


if __name__ == "__main__":
    verify(Path(sys.argv[1]), "--sanitize" in sys.argv[2:])
