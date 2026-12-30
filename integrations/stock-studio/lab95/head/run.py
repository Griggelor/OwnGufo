"""Execute both CollectNear kernels with identical scrambled blocks on the host."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from verify.run import generate, MODEL, section


def run(root):
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        generate(root, tmp)
        simulator = (HERE.parent / "mtp/probe.cpp").read_text()
        common = simulator[:simulator.index("static unsigned __float_as_uint")]
        common = common.replace("int x;", "int x, y;").replace("threads = 1024", "threads = 256")
        scheduler = section(simulator, "static void start(int t)", "static constexpr int n = 2048;")
        scheduler = scheduler.replace("assert(sync == 5);", "assert(sync == expected_sync);")
        scheduler = scheduler.replace("assert(sync < 5);", "assert(sync < expected_sync);")
        (tmp/"lanes.inc").write_text(common)
        (tmp/"schedule.inc").write_text(scheduler)
        h = (root/MODEL/"hip/nemochonk_coupled.hpp").read_text()
        old, new = [(p/MODEL/"hip/nemochonk_coupled.hip").read_text() for p in (root, tmp)]
        begin = "__global__ __launch_bounds__(kThreads) void CollectNearKernel("
        a, b = [section(text, begin, "/// The logits rows of a launch.") for text in (old, new)]
        assert old.replace(a, b) == new and a != b
        source = (section(h, "inline constexpr int kCoupledMaxRows", "\n") + "\n" +
                  section(h, "inline constexpr int kNearCap", "/// out[r]") +
                  section(new, "constexpr int kWave", "/// (score, id) pairs") +
                  section(new, "__device__ inline float SumBlock", "__device__ inline void PickBlock") +
                  section(new, "__device__ inline void Load", "}  // namespace") +
                  section(new, "struct CoupledScratch {", "std::size_t CoupledScratchBytes") +
                  a.replace("CollectNearKernel", "Original") + b)
        (tmp/"kernel.inc").write_text(source)
        cmd = [os.environ.get("CXX", "g++"), "-std=c++20", "-O2", "-fno-strict-aliasing",
               "-Wall", "-Wextra", "-Werror", "-Wno-unknown-pragmas", "-I", tmp,
               HERE/"probe.cpp", "-o", tmp/"probe"]
        subprocess.run(cmd, check=True, timeout=60)
        subprocess.run([tmp/"probe"], check=True, timeout=120)


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
