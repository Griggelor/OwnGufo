"""Compile the integrated G87 host functions with controlled device boundaries."""
from pathlib import Path
import os
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
import profile87


def part(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


def run(root):
    base = root / "src/models/nemochonk_nano"
    def source(name):
        return (base / ("nemochonk_" + name)).read_text()
    h, c, s = map(source, ("engine.hpp", "engine.cpp", "speculative.cpp"))
    unit = (HERE / "probe.cpp").read_text()
    for name, value in {
        "COST":part(h, "struct Cost79 {", "  Cost79* solo79_"),
        "EVENT":part(c, "void Engine::Mark87(", "void Engine::Verify(Session&"),
        "BEGIN":part(s, "void NemoChonkTargetExecutor::BeginPass(", "std::span<const float> NemoChonkTargetExecutor::HostRow"),
        "FORWARD":part(s, "sampling::TokenId NemoChonkTargetExecutor::ForwardToken(", "void NemoChonkTargetExecutor::SaveState("),
    }.items():
        assert unit.count("// " + name) == 1
        unit = unit.replace("// " + name, value)
    assert 'Synchronize("draft pick");\n  if (n == 1 && solo79_ && Cost79::Fast81()) solo79_->carry87 = 1;' in c
    assert "frontier87_.reset();" in source("speculative.hpp")
    with tempfile.TemporaryDirectory() as d:
        exe = Path(d) / "probe"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++20", "-Wall", "-Wextra", "-Werror",
                        "-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                        "-no-pie", "-x", "c++", "-", "-o", str(exe)], input=unit, text=True, check=True)
        for dense in ("0", "1"):
            for mtp in ("0", "1", "yes"):
                env = dict(os.environ, OWNGUFO_DENSE87=dense, OWNGUFO_MTP87=mtp)
                proc = subprocess.run([exe, dense, mtp], env=env, text=True, capture_output=True, timeout=30)
                assert not proc.returncode, proc.stderr
                result = {}
                for line in proc.stderr.splitlines():
                    assert profile87.observe(re.findall(r"(\w+)=(\S+)", line), result), line
                assert not result.get("invalid"), result
                t = result["total"]
                assert t["trunk_us"] == 2000 and t["head_us"] == 250 and t["timed"] == 1
                assert t["calls"] == t["wait_saved"] == t["steps"] == 1
                assert t["compact"] == int(dense == "0") and t["full"] == int(dense == "1")
    print("G87 verifier PASS: 6 processes, single-use, overflow, draw, carry, pending, event errors, p bounds")


if __name__ == "__main__":
    run(Path(sys.argv[1]))
