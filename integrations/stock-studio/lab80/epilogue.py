"""Generate isolated Windows compiler experiments. Never part of the Studio overlay."""
from pathlib import Path
import argparse
import subprocess
import sys
import hashlib

UNIT = "src/models/nemochonk_nano/hip/nemochonk_prefill.hip"
CASES = ("base", "fence", "nocache", "fence_nocache", "split", "split_fence", "relax")


def one(src, a, b):
    if src.count(a) != 1:
        raise ValueError(f"experiment drift at {a}")
    return src.replace(a,b)


def variant(src, case):
    if case not in CASES:
        raise ValueError(case)
    if "fence" in case:
        inst = 'asm volatile("" : "+v"(acc[m][j]));'
        src = one(src, inst, 'asm volatile("" : "+v"(acc[m][j]) :: "memory");')
    if "nocache" in case:
        src = one(src, "if (!Conv && !YH && g.ep == ", "if (!Full && !Conv && !YH && g.ep == ")
    if case == "relax":
        src = one(src, "Full ? kRegWWaves : 4))) void GemmQ8RegWKernel",
                   "Full && !Conv && !YH ? 4 : (Full ? kRegWWaves : 4)))) void GemmQ8RegWKernel")
    if "split" in case:
        start = src.index("template<int TMW, int NW, int NA, bool Full, bool XH = false, bool Conv = false,")
        stop = src.index("// ---- router",start)
        kernel = src[start:stop]
        new = one(kernel, "bool YH = false>", "bool YH = false, int Add = -1>")
        new = one(new, "!YH && g.ep == static_cast<int>(Epilogue::kAdd)",
                  "!YH && (Add == 1 || (Add < 0 && g.ep == static_cast<int>(Epilogue::kAdd)))")
        new = one(new, "if (ep == Epilogue::kAdd)",
                  "if (Add == 1 || (Add < 0 && ep == Epilogue::kAdd))")
        new = one(new, "v[e] = ep == Epilogue::kRelu2 ?", "v[e] = Add != 1 && ep == Epilogue::kRelu2 ?")
        src = one(src,kernel,new)
        launch = """    GemmQ8RegWKernel<TMW, NW, TMW, true, XH, Conv, YH>
        <<<full * Blocks(g.n, kBn), NW * kWave, 0, s>>>(a);"""
        def call(idx):
            return launch.replace("Conv, YH>", f"Conv, YH, {idx}>")
        src = one(src, launch, """    if constexpr (!Conv && !YH) {
      if (g.ep == static_cast<int>(Epilogue::kAdd)) {
""" + call(1) + """
      } else {
""" + call(0) + """
      }
    } else {
""" + launch + """
    }""")
    return src


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("case", choices=CASES)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    # Production now contains the winning candidate and a reference path.
    # Start experiments from the pre-specialization kernel, never nest edits.
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    from native80 import apply as app
    data = subprocess.check_output(["git","show","HEAD:"+UNIT])
    if hashlib.sha256(data).hexdigest() != app.FILES[UNIT][0]:
        raise ValueError("unrecognized original prefill source")
    if Path(UNIT).read_text(encoding="utf-8") != app.transform(UNIT,data.decode()):
        raise ValueError("unrecognized active prefill overlay")
    base = app.previous.transform(UNIT, data.decode())
    if args.output.resolve() == Path(UNIT).resolve():
        raise ValueError("use a separate file")
    args.output.write_text(variant(base,args.case), encoding="utf-8", newline="\n")
