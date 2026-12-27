"""python3 -B checks/epilogue80_test.py CLEAN_GUFO

Compile G79 and G80's actual launch selection and F32 output expressions.
Synthetic accumulators replace WMMA. Neither HIP dispatch nor GPU math is tested.
"""
from pathlib import Path
import hashlib
import os
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from native79 import apply as previous

UNIT = "src/models/nemochonk_nano/hip/nemochonk_prefill.hip"


def between(src, first, last):
    i = src.index(first)
    return src[i:src.index(last, i)]


def change(src, old, new):
    if src.count(old) != 1:
        raise ValueError(f"epilogue source drift at {old}")
    return src.replace(old, new)


def extract(src, candidate):
    dispatch = between(src, "/// A partial token tile of na fragments", "template<int TMW, int NW>\nvoid LaunchQ8RegW(")
    dispatch, launches = re.subn(r"<<<[^;]*?>>>", "", dispatch)
    if launches < (4 if candidate else 2):
        raise ValueError("missing Q8 dispatch arms")
    kernel = between(src, "void GemmQ8RegWKernel(GemmArgs g)", "// ---- router")
    prefetch = between(kernel, "  constexpr int kLines =", "  if constexpr (XH)")
    # Observe the prefetch guard separately. The production loads themselves
    # run against a padded host allocation.
    prefetch = change(prefetch, "pref[i] = g.y", "++reads; pref[i] = g.y")
    store = kernel[kernel.index("  using Out = std::conditional_t<YH"):]
    store = change(store, 'asm volatile("" : "+v"(acc[m][j]));', '')
    # The half-output specialization is checked at the dispatch boundary only.
    store = store.replace(between(store, "      if constexpr (YH) {", "      } else {")
                          + "      } else {", "      {")
    if candidate:
        store = change(store, "old[e] + v[e]", "(fault == 1 ? 0.f : old[e]) + v[e]")
        store = change(store, "Add != 1 && ep == Epilogue::kRelu2",
                       "fault != 2 && Add != 1 && ep == Epilogue::kRelu2")
        prefetch = change(prefetch, "++reads;", "reads += fault != 3;")
        dispatch = change(dispatch, "const int full = g.rows / kBm",
                          "const int full = (g.rows + (fault == 4)) / kBm")
        dispatch = change(dispatch, "if (g.ep == static_cast<int>(Epilogue::kAdd))",
                                    "if (fault != 5 && g.ep == static_cast<int>(Epilogue::kAdd))")
        store = change(store, "if (col >= g.n)", "if (col >= g.n - (fault == 6))")
    return dispatch + "\ntemplate<int Add> void store(GemmArgs g, int tid, int r0, int count) {\n" + (
        "  constexpr int kBm=128, kBn=256, kThreads=256, t0=0, NA=8;\n"
        "  constexpr bool Conv=false, YH=false;\n"
        "  int hi=(tid%32)/16; float acc[8][2][8];\n"
        "  for (int m=0;m<8;++m) for (int j=0;j<2;++j) for (int e=0;e<8;++e)\n"
        "    acc[m][j][e]=input(16*m+2*e+hi,r0+(tid^(16*j)));\n"
    ) + prefetch + store


def main(root):
    raw = (root / UNIT).read_bytes()
    if hashlib.sha256(raw).hexdigest() != previous.FILES[UNIT][0]:
        raise ValueError("expected unmodified Gufo pin")
    src = previous.transform(UNIT, raw.decode())
    from native80 import apply as app
    new = app.transform(UNIT, raw.decode())
    hip = (root / UNIT).parent
    core = between(src, "template<typename F>\n__device__ __forceinline__ void FragmentRows", "\n}") + "\n}"
    core += between((hip / "nemochonk_activations.hpp").read_text(),
                    "__device__ inline float Relu2(", "\n}") + "\n}"
    core += between((hip / "nemochonk_kernels.hpp").read_text(), "enum class Epilogue :", "};") + "};"
    harness = Path(__file__).with_suffix(".inc").read_text()
    harness = harness.replace("// @common", core).replace("// @old", extract(src, False)).replace(
        "// @new", extract(new, True))
    with tempfile.TemporaryDirectory() as tmp:
        cpp, exe = Path(tmp)/"test.cpp", Path(tmp)/"test"
        cpp.write_text(harness)
        subprocess.run(["g++", "-std=c++20", "-O1", "-ffp-contract=off", "-fsanitize=undefined",
                        "-fno-sanitize-recover=all", str(cpp), "-o", str(exe)], check=True, timeout=90)
        for control, trace in ((None, "1"), ("1", "1"), ("0", "1"), (None, "0")):
            env = dict(os.environ, OWNGUFO_TRACE73=trace)
            env.pop("OWNGUFO_Q8_BASE80", None)
            if control is not None:
                env["OWNGUFO_Q8_BASE80"] = control
            split = int(control != "1")
            run = subprocess.run([str(exe), str(split)], env=env, check=True, timeout=45,
                                 text=True, stderr=subprocess.PIPE)
            wanted = [f"event=nano_q8_80 split={split} xh={xh} add={add} stage=submitted"
                      for xh in (0, 1) for add in (0, 1) if trace == "1"]
            if sorted(run.stderr.splitlines()) != sorted(wanted):
                raise AssertionError(run.stderr)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
