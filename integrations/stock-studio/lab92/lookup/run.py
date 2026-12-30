"""Compile the live G82R3 and G83 lookup paths in one C++20 program."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parents[1]
sys.path.insert(0, str(STUDIO))
from checks.lookup73_test import HEADER
from native83 import lookup


def sources(root):
    original = (root / lookup.SOURCE).read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / lookup.SOURCE
        path.parent.mkdir(parents=True)
        path.write_bytes(original.replace("\n", "\r\n").encode())
        subprocess.run([sys.executable, "-B", lookup.__file__, d], check=True, timeout=10)
        candidate = path.read_text(encoding="utf-8")
        for bad in (candidate, original.replace("kLookupWindow = 16384", "kLookupWindow = 42"),
                    original.replace("hit = LookupDrafts(hist,", "hit = Unknown(hist,")):
            path.write_bytes(bad.encode())
            try:
                lookup.apply(Path(d))
            except ValueError:
                assert path.read_bytes() == bad.encode()
            else:
                raise AssertionError("incorrect input accepted")
    return original, candidate


def compile_unit(original, candidate, scalar):
    base = lookup.fragment(original)
    unit = HEADER + "#include <optional>\n"
    if scalar:
        unit += "#undef __SSE2__\n#undef _M_X64\n"
    else:
        unit += '#if !defined(__SSE2__) && !defined(_M_X64)\n#error SSE2 required\n#endif\n'
    unit += "namespace r3 {\n" + base + "\n}\n"
    unit += "namespace wide {\n" + base.replace("16384", "262144") + "\n}\n"
    unit += lookup.fragment(candidate) + "\n"
    harness = (HERE / "probe.cpp").read_text(encoding="utf-8")
    for marker, start, end in (
            ("// TREE", "  // Defer to the wider lookup", "  const auto max_rows"),
            ("// DRAFT", "  if (hit.empty() && hist.size() == current_pos)", "  if (hit.empty())\n")):
        i = candidate.index(start)
        harness = harness.replace(marker, candidate[i:candidate.index(end, i)])
    return unit + harness


def run(root, sanitize=False, bench=False):
    original, candidate = sources(root)
    with tempfile.TemporaryDirectory() as d:
        exe = Path(d) / "probe"
        flags = (["-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie"]
                 if sanitize else ["-O3"])
        for scalar in (False, True):
            unit = compile_unit(original, candidate, scalar)
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++20", "-Wall", "-Wextra",
                            "-Werror", "-I", str(HERE), *flags, "-x", "c++", "-", "-o", str(exe)], text=True,
                           input=unit, check=True, timeout=90)
            print("scalar" if scalar else "SSE2", flush=True)
            result = subprocess.run([exe, *(["bench"] if bench and not scalar else [])],
                                    stderr=subprocess.PIPE, text=True, timeout=120)
            if result.returncode:
                raise RuntimeError(result.stderr)
            assert result.stderr.splitlines() == ["event=nano_lookup hit=1",
                                                 "event=nano_lookup83 window=262144 beyond16k=1"]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("r3", type=Path)
    opt = cli.add_mutually_exclusive_group()
    opt.add_argument("--bench", action="store_true")
    opt.add_argument("--sanitize", action="store_true")
    args = cli.parse_args()
    run(args.r3, args.sanitize, args.bench)
