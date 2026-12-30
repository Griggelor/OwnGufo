"""Install in a scratch tree, run the real MTP kernel with CPU wave emulation."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from native86 import mtp


def run(root):
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        hip = tmp / mtp.BASE
        hip.mkdir(parents=True)
        for key in mtp.PINS:
            text = (root / mtp.BASE / key).read_text(encoding="utf-8")
            (hip / key).write_bytes(text.replace("\n", "\r\n").encode())

        def reject():
            before = [(hip / key).read_bytes() for key in mtp.PINS]
            try:
                mtp.apply(tmp)
            except ValueError:
                assert before == [(hip / key).read_bytes() for key in mtp.PINS]
            else:
                raise AssertionError("MTP86 drift accepted")

        for key in mtp.PINS:
            path = hip / key
            clean = path.read_bytes()
            path.write_bytes(clean + b"\n")
            reject()
            path.write_bytes(clean)
        subprocess.run([sys.executable, "-IB", mtp.__file__, tmp], check=True, timeout=15)
        reject()
        body = (hip / "nemochonk_mega_spec.hip").read_text()
        model = root / mtp.BASE.parent
        engine = (model / "nemochonk_engine.cpp").read_text()
        assert engine.count("hipk::TopRowMapSmall(") == 2
        assert "*std::max_element(top_k.begin(), top_k.end())" in engine
        for file, value in (("engine", "kShortlist = 2048;"), ("coupled", "kCoupledDraftTop = 8;"),
                            ("speculative", "kSampledCandidates = 32;")):
            assert value in (model / f"nemochonk_{file}.hpp").read_text()
        kernel = body[body.index("constexpr int kWave"):body.index("/// One wave: each lane keeps")]
        (tmp / "kernel.inc").write_text(kernel)
        dispatch = body[body.index("bool TopRowMapSmall("):body.index("void PickedValues(")]
        for launch, kind in (("DraftTop86<8>", 8), ("DraftTop86<32>", 32),
                             ("TopRowMapSmallKernel", 1)):
            a = dispatch.index(launch + "<<<")
            b = dispatch.index(";", a)
            dispatch = dispatch[:a] + f"selected = {kind}" + dispatch[b:]
        (tmp / "dispatch.cpp").write_text("""
#include <cassert>
#include <initializer_list>
#include <cstdio>
#include <cstdint>
using hipStream_t = void*;
constexpr int kTopSmallN = 2048, kTopSmallK = 8;
int selected;
""" + dispatch + """
int main() {
  for (int rows : {-1, 0, 1, 8})
    for (int n : {-1, 0, 1, 2047, 2048, 2049})
      for (int k = -1; k <= 65; ++k) {
        selected = 0;
        bool ok = TopRowMapSmall(nullptr, nullptr, n, k, nullptr, nullptr, nullptr, rows, 64);
        int expected = 0;
        if (rows > 0 && n > 0 && n <= 2048 && k > 0 && k <= 8) expected = 1;
        if (rows > 0 && n == 2048 && (k == 8 || k == 32)) expected = k;
        assert(ok == (expected != 0) && selected == expected);
      }
}
""")
        for path in (tmp / "dispatch.cpp", HERE / "probe.cpp"):
            cmd = [os.environ.get("CXX", "g++"), "-std=c++20", "-O2", "-Wall", "-Werror",
                   "-Wno-unknown-pragmas", "-I", tmp, path, "-o", tmp / "test"]
            subprocess.run(cmd, check=True, timeout=60)
            result = subprocess.run([tmp / "test"], check=True, timeout=60,
                                    text=True, stderr=subprocess.PIPE)
            if path.name == "dispatch.cpp":
                assert result.stderr.splitlines() == [
                    f"event=nano_mtp86 k={k} phase=launch" for k in (8, 32)]
        # Corrupt tie preference in the actual kernel. Require the oracle to notice.
        assert kernel.count("| ~static_cast<std::uint32_t>(i)") == 1
        mutated = kernel.replace("| ~static_cast<std::uint32_t>(i)",
                                 "| static_cast<std::uint32_t>(i)")
        mutated = mutated.replace("~static_cast<std::uint32_t>(a)", "static_cast<std::uint32_t>(a)")
        (tmp / "kernel.inc").write_text(mutated)
        subprocess.run(cmd, check=True, timeout=60)
        result = subprocess.run([tmp / "test"], cwd=tmp, capture_output=True, timeout=60)
        assert result.returncode == 86 and b"MTP86 token mismatch" in result.stderr
        print("MTP86: 1608 dispatch cases, tie-order mutation rejected")


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
