"""Probe the actual R2 and revised backing code, replacing only external dependencies."""
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parents[1]
BACKING = "src/runtime/hip/committed_backing.cpp"
WINDOWS = "src/platform/os/page_pin_windows.cpp"
HEADER = "src/platform/os/page_pin.hpp"
SHIM = (STUDIO / "lab88/alias/harness.cpp.in").read_text().split("#define _WIN32")[0]
SHIM = SHIM.replace("  registered = false;", """  if (fail_unregister) return 7;
  registered = false;""").replace("int hipHostUnregister", "bool fail_unregister;\nint hipHostUnregister")
SHIM = SHIM.replace("void VirtualFree(", "int VirtualFree(").replace("  extent = 0;", "  extent = 0; return 1;")
# PinHostPages and UnpinHostPages come from the actual Windows leaf.
SHIM = SHIM[:SHIM.index("int PinHostPages")] + SHIM[SHIM.index("void ReleaseCommittedPages"):]
SHIM = SHIM.replace("  assert(!registered && owned", "  if (registered) std::_Exit(91);\n  assert(!registered && owned")


def build(root, mode):
    source = (root / BACKING).read_text()
    fragment = source[source.index("namespace gufo::platform"):source.index("struct BackingState")]
    code = ("#include <cstdlib>\n#include <limits>\n" + SHIM +
            '\n#define _WIN32 1\n#include "' + WINDOWS + '"\n' +
            fragment.replace('#include "src/runtime/hip/strict_vram.hpp"', '') +
            "\n}}\n#undef _WIN32\n" + (HERE / "probe.cpp.in").read_text())
    exe = root / mode
    subprocess.run(["g++", "-std=c++20", "-pthread", "-fsanitize=undefined",
                    "-fno-sanitize-recover=all", "-I", str(root), "-x", "c++", "-",
                    "-o", str(exe)], input=code, text=True, timeout=30, check=True, cwd=root)
    return exe


def probe(exe, scenario, expected, marker=""):
    result = subprocess.run([exe, scenario], capture_output=True, timeout=5, text=True)
    if result.returncode != expected or marker not in result.stderr:
        raise AssertionError((scenario, expected, result.returncode, result.stderr))
    print(exe.name, scenario, result.returncode, marker)


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    (root / "windows.h").touch()
    for name in (BACKING, HEADER, WINDOWS):
        dst = root / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes((Path(sys.argv[1]) / name).read_bytes())
    # A quoted include in compiler stdin can otherwise load the surrounding
    # checkout instead of the transformed leaf. Reproduce that layout here.
    from contextlib import chdir
    outside = root / "outside"
    trap = outside / WINDOWS
    trap.parent.mkdir(parents=True)
    trap.write_text('#error "wrong checkout"\n')
    with chdir(outside):
        original = build(root, "R2")
    probe(original, "release", 91)
    probe(original, "collision", 92)
    overlay = runpy.run_path(str(STUDIO / "native82/registration3.py"))
    overlay["apply"](root)
    with chdir(outside):
        revised = build(root, "R3")
    probe(revised, "release", 82, "result=fatal reason=unregister phase=release hip_status=7 exit=82")
    probe(revised, "rollback", 82, "result=fatal reason=unregister phase=rollback hip_status=7 exit=82")
    probe(revised, "collision", 0, "result=denied reason=address")
    probe(revised, "suite", 0, "result=denied reason=register")
