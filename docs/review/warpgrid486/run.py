"""Compile the G89 DFlash2 policy and vocabulary on the host. No model needed."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

here = Path(__file__).resolve().parent
root = Path(sys.argv[1]).resolve()
traits = (root / "src/models/qwen4_35b_a3b/traits.cpp").read_text(encoding="utf-8")
start = "constexpr qwen4exp::Dflash2PolicyTable kDflash2Policy{"
if traits.count(start) != 1:
    raise ValueError("unexpected Qwen4 policy")
i = traits.index(start)
table = traits[i:traits.index("\n};", i) + 3]
with tempfile.TemporaryDirectory() as work:
    tmp = Path(work)
    (tmp / "policy_table.inc").write_text(
        "namespace qwen4exp = gufo::models::qwen4exp;\n" + table + "\n", encoding="utf-8")
    exe = tmp / "probe"
    subprocess.run([os.environ.get("CXX", "g++"), "-std=c++20", "-Wall", "-Wextra",
                    "-Werror", "-O2", "-I", root, "-I", root / "include", "-I", tmp,
                    here / "probe.cpp", "-o", exe], timeout=120, check=True)
    subprocess.run([exe], timeout=15, check=True)

    fixture = here.parents[2] / "integrations/stock-studio/lab98/mtp"
    sys.path.insert(0, str(fixture))
    import host

    synthetic = (fixture / "synthetic.hpp").read_text(encoding="utf-8")
    for a, b in (("ids[i] = 41-i;", "ids[i] = injected-i;"),
                 ("std::size_t{64}", "std::size_t{262144}")):
        if synthetic.count(a) != 1:
            raise ValueError("unexpected lab98 fixture")
        synthetic = synthetic.replace(a, b)
    (tmp / "synthetic.hpp").write_text("int injected;\n" + synthetic, encoding="utf-8")
    unit = host.extract(root)
    if unit.count('#include "cases.cpp"') != 1:
        raise ValueError("unexpected lab98 harness")
    (tmp / "nano.cpp").write_text(unit.replace('#include "cases.cpp"',
        (here / "nano.cpp").read_text(encoding="utf-8")), encoding="utf-8")
    subprocess.run([os.environ.get("CXX", "g++"), "-std=c++20", "-Wall", "-Wextra",
                    "-Werror", "-O2", "-I", fixture, tmp / "nano.cpp", "-o", tmp / "nano"],
                   timeout=120, check=True)
    subprocess.run([tmp / "nano"], env=dict(os.environ, OWNGUFO_MTP88="disabled"),
                   timeout=15, check=True)
