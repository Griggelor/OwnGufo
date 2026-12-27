"""python3 -B checks/edges80_test.py CLEAN_GUFO

Compile the direct Nano host dispatch from the pinned G79 overlay. Filter
outcomes are injected at the API boundary. No HIP, scores or GPU timings.
"""
from pathlib import Path
import hashlib
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from native79 import apply as app


def section(text, start, end):
    a = text.index(start)
    return text[a:text.index(end, a)]


def harness(root):
    def source(name):
        raw = (root / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != app.FILES[name][0]:
            raise ValueError(f"expected unmodified Gufo pin: {name}")
        return app.transform(name, raw.decode())

    engine, kernel = map(source, (app.index.ENGINE, app.index.KERNEL))
    limits = section(engine, "constexpr int kFilterPromptFrom", "/// Rows row0..")
    route = section(engine, "    const auto run_dense =", "\n  }\n  if (sc.experts_held)")
    top = section(kernel, "void TopK(hipStream_t", "std::size_t TopKScratchBytes(")
    # Keep host branches and launch order. Replace only the five GPU calls.
    top, n = re.subn(r"(TopK\w*Kernel)<<<.*?>>>\(.*?\);", r'trace += "\1 ";', top, flags=re.S)
    if n != 5:
        raise ValueError("TopK launch set changed")
    constants = section(kernel, "constexpr int kMaxKeys =", ";") + ";"
    # Runtime fault switches affect only this temporary translation unit.
    change = app.index.change
    top = change(top, "pos0 >= 16384", "pos0 >= 16384 + (fault == 1)")
    route = change(route, "p0 >= kFilterPromptFrom", "p0 >= kFilterPromptFrom + (fault == 2)")
    limits = change(limits, "p0 >= 65536", "p0 >= 65536 + (fault == 3)")
    limits = change(limits, "constexpr bool FilterDecode", "bool FilterDecode")
    limits = change(limits, "rows > 2", "rows > 2 - (fault == 4)")
    route = change(route, "run_dense(r0, r0 + nr);", "if (fault != 5) run_dense(r0, r0 + nr);")
    return (ROOT / "checks/edges80_cpu.inc").read_text().replace(
        "// @limits", limits).replace("// @top", constants + "\n" + top).replace("// @route", route)


def main(root):
    with tempfile.TemporaryDirectory() as tmp:
        cpp, exe = Path(tmp) / "edges.cpp", Path(tmp) / "edges"
        cpp.write_text(harness(root))
        subprocess.run(["g++", "-std=c++20", "-O1", "-fsanitize=undefined",
                        "-fno-sanitize-recover=all", str(cpp), "-o", str(exe)], check=True, timeout=60)
        for fault, expected in enumerate(("", "p=16384", "p=49152", "p=65536", "B=2", "rejected=1")):
            run = subprocess.run([str(exe), str(fault)], cwd=tmp, capture_output=True,
                                 text=True, timeout=10)
            if (run.returncode != (1 if fault else 0) or expected not in run.stderr
                    or (fault and not run.stderr.startswith("route mismatch "))):
                raise AssertionError((fault, run.returncode, run.stderr))
    print("G80 direct host routing PASS (5 mutations detected). GPU selection parity untested.")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
