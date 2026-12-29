"""Compile a host-only rollback probe from the pinned Nano sources."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "lab86/copy"))
from run import MODEL, PINS, lines, read

COMMON = "hip/nemochonk_kernels_common.hpp"
FUSED = "hip/nemochonk_kernels.hip"
PINS2652 = {
    **PINS,
    COMMON: "d7339306e55b959eb3c55d673a61bc2c0a859079a9b89b7ec3cd778f59a0066d",
    FUSED: "5a106e82d7c98d2c6968bf707ffb54ab4cfb99810ef0de7ac201ed8fcdbc936d",
}


PINS2664 = {
    "nemochonk_engine.cpp": "19bb84d125b750942d93fe9324fdbbef0634f3c933f615e27735a550d9c0c42a",
    "nemochonk_engine.hpp": "63a809c6c8cad5b91616bd8df2e16a9d5b674da2769cb6352b6273335bf0c668",
    "hip/nemochonk_kernels.hpp": "006b6a2347f9d62af44ad01f6e42761e2855b294df382e355a44023c5f635dfb",
    COMMON: PINS2652[COMMON],
    FUSED: "fda0676a8df4307847282bb798f9973eef46117fd452d420dc1d6c173e29652d",
    "nemochonk_batch.hpp": "f9fe23da9b27366b3f158f4dae23a7d2d0272472d9bd64eb3c622b1cb2a7d453",
}


def generate(root, tmp, revision):
    newer = revision == "2664"
    pins = PINS2664 if newer else PINS2652

    def get(f):
        return read(root / MODEL / f, pins[f])

    def part(s, *pairs):
        return "".join(lines(s, start, end) for start, end in pairs)

    h, c = get("nemochonk_engine.hpp"), get("nemochonk_engine.cpp")
    k, m, f = get("hip/nemochonk_kernels.hpp"), get(COMMON), get(FUSED)
    # Copy vector loads without introducing host float4 aliasing assumptions.
    math = part(m, (499, 505), (528, 536), (652, 694))
    math = math.replace("const float4* kr = reinterpret_cast<const float4*>(", "const float* kr = (")
    math = math.replace("k[step][i] = kr[i];",
                        "std::memcpy(&k[step][i], kr + 4*i, sizeof(float4));")
    launch = part(f, (381, 390)).split("void GdpDecode")[1]
    start = 3537 if newer else 3539
    launch = ("void GdpDecode" + launch + "capture(replay); }\n"
              + part(f, (start, start+10), (start+14, start+19)).replace("<<<blocks, kWave, 0, s>>>", ""))
    if newer:
        batch = part(get("nemochonk_batch.hpp"), (25, 66))
        session = part(h, (145, 148), (150, 150), (205, 205), (208, 208), (223, 240), (244, 244))
        engine = part(h, (289, 289), (292, 292), (459, 459), (475, 476), (484, 493),
                      (514, 516), (532, 543), (677, 681), (691, 696), (944, 945), (953, 965))
        scratch = part(c, (585, 591))
        impl = part(c, (113, 117), (131, 161), (827, 849), (855, 860), (3802, 3886), (3920, 3996))
        before = part(c, (3112, 3112), (3117, 3122))
        after = part(c, (3210, 3211))
        lanes = part(c, (3565, 3567), (3569, 3608), (3634, 3638))
    else:
        batch = ""
        session = part(h, (139, 142), (144, 144), (197, 197), (200, 200), (215, 232))
        engine = part(h, (277, 277), (280, 280), (436, 436), (448, 449), (455, 460),
                      (481, 483), (499, 510), (637, 645), (655, 660), (859, 860), (868, 880))
        scratch = part(c, (568, 574))
        impl = part(c, (110, 114), (128, 158), (810, 832), (838, 843), (3445, 3518), (3550, 3626))
        before = part(c, (2797, 2797), (2802, 2807))
        after = part(c, (2884, 2885))
        lanes = part(c, (3239, 3274))
    inc = {
        "hip": part(k, (139, 184), (317, 324)) + math + launch,
        "batch": batch,
        "session": session,
        "engine": engine,
        "scratch": scratch,
        "impl": impl + '  throw std::logic_error("branch outside probe");\n}\n',
        "pass": before + "  observe(s, sc.replay[0]);\n" + after,
        "lanes": lanes + "  for (size_t i=0; i<lanes.size(); ++i) observe(*lanes[i].s, sc.replay[i]);\n}\n",
    }
    for name, body in inc.items():
        (tmp / (name + ".inc")).write_text(body, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Gufo checkout matching --revision")
    parser.add_argument("--revision", choices=("2652", "2664"), default="2652")
    parser.add_argument("--sanitize", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        generate(args.source, tmp, args.revision)
        flags = ["-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                 "-fno-omit-frame-pointer", "-no-pie"] if args.sanitize else ["-O3"]
        exe = tmp / "probe"
        subprocess.run([os.environ.get("CXX", "g++"), "-std=c++20", "-Wall", "-Wextra",
                        "-Werror", "-Wno-unknown-pragmas", "-Wno-unused-parameter",
                        *flags, "-DREVISION=" + args.revision, "-I", d, str(HERE / "probe.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True)


if __name__ == "__main__":
    main()
