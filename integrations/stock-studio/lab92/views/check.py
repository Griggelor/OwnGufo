"""Offline byte-token tests. Inputs are local Gufo trees, never modified."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "lab87/copy"))
import compare

PINS = json.loads((HERE / "sources.json").read_text())
SRC = "src/runtime/speculative/"
TEST = "tests/runtime/speculative/prompt_views_test.cpp"


def verify(root, name):
    for path, digest in PINS[name]["files"].items():
        raw = (root / path).read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(f"{name} {path}: expected Gufo {PINS[name]['commit']}")


def instrument(code):
    # Rebind exactly three containers per side. Counts requested storage,
    # including hash buckets and nodes. Never change selection or reserve().
    for old, new in (("std::vector<std::int32_t> tok;", "Tracked<std::int32_t> tok;"),
                     ("std::vector<std::uint32_t> prev;", "Tracked<std::uint32_t> prev;"),
                     ("std::unordered_map<std::uint64_t, std::uint32_t> last;", "TrackedMap last;")):
        code = compare.once(code, old, new)
    return code


def prepare(tmp, roots):
    compare.generate(roots["lab87"], tmp, False)
    old = (tmp / "after.inc").read_text(encoding="utf-8")
    (tmp / "lab87.inc").write_text(instrument(old), encoding="utf-8")
    for name in ("base", "pr"):
        path = roots[name] / SRC
        code = ""
        for file in ("prompt_lookup.hpp", "prompt_views.hpp", "prompt_views.cpp"):
            code += (path / file).read_text(encoding="utf-8") + "\n"
        for file in ("prompt_lookup.hpp", "prompt_views.hpp"):
            code = compare.once(code, '#include "' + SRC + file + '"', "")
        code = code.replace("gufo::speculative", name + "::speculative")
        code = code.replace("GUFO_CORE_SPECULATIVE_PROMPT_LOOKUP_HPP_", name.upper() + "_LOOKUP_HPP_")
        (tmp / (name + ".inc")).write_text(instrument(code), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name, info in PINS.items():
        parser.add_argument(name, type=Path, help=info["commit"])
    parser.add_argument("--sanitize", action="store_true")
    parser.add_argument("--cross", action="store_true", help="check the PR tests reject its base")
    args = parser.parse_args()
    roots = {name: getattr(args, name).resolve() for name in PINS}
    for name, root in roots.items():
        verify(root, name)
    flags = (["-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie"]
             if args.sanitize else ["-O3"])
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        exe = tmp / "check"

        def build(folder, *files):
            subprocess.run([os.environ.get("CXX", "g++"), "-std=c++20", "-pthread", "-Wall",
                            "-Wextra", "-Werror", *flags, "-I", folder, *files, "-o", exe],
                           check=True, timeout=160)

        for name in ("base", "pr"):
            root = roots[name]
            build(root, root / SRC / "prompt_views.cpp", root / TEST)
            subprocess.run([exe], check=True, timeout=60)
        if args.cross:
            root = roots["base"]
            build(root, root / SRC / "prompt_views.cpp", roots["pr"] / TEST)
            bad = subprocess.run([exe], text=True, capture_output=True, timeout=60)
            if bad.returncode != 1 or "FAIL: crlf: most of a rewrite that keeps" not in bad.stderr:
                raise RuntimeError("negative control inconclusive: " + bad.stderr)
            print("cross: expected CRLF failure confirmed", flush=True)
        prepare(tmp, roots)
        build(tmp, HERE / "views.cpp")
        subprocess.run([exe], check=True, timeout=120)


if __name__ == "__main__":
    main()
