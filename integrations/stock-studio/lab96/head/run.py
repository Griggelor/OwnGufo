"""Probe the overlay from a G86 tree without modifying it. Linux + C++20."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parents[1]
sys.path.insert(0, str(STUDIO))
sys.dont_write_bytecode = True
from native87 import head


def cut(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


def generate(root, tmp):
    model = tmp / head.BASE
    (model / "hip").mkdir(parents=True)
    for name in head.PINS:
        src = (root / head.BASE / name).read_text()
        (model / name).write_bytes(src.replace("\n", "\r\n").encode())

    def reject():
        snapshot = {p: p.read_bytes() for p in model.rglob("*") if p.is_file()}
        try:
            head.apply(tmp)
        except ValueError:
            assert all(p.read_bytes() == data for p, data in snapshot.items())
            return
        raise AssertionError("source drift accepted")

    common = model / head.COMMON
    original = common.read_bytes()
    common.write_bytes(original + b"\n")
    reject()
    common.write_bytes(original)
    head.apply(tmp)
    reject()
    for name in head.PINS:
        assert b"\n" not in (model / name).read_bytes().replace(b"\r\n", b"")
    sim = (STUDIO / "lab95/mtp/probe.cpp").read_text()
    lanes = sim[:sim.index("static unsigned __float_as_uint")]
    lanes = lanes.replace("threads = 1024", "threads = 256").replace("int x;", "int x, y;")
    scheduler = cut(sim, "static void start(int t)", "static constexpr int n = 2048;")
    scheduler = scheduler.replace("sync == 5", "sync == 12").replace("sync < 5", "sync < 12")
    (tmp / "lanes.inc").write_text(lanes)
    (tmp / "schedule.inc").write_text(scheduler)
    src = common.read_text()
    h = (model / head.HEADER).read_text()
    unit = (model / head.UNIT).read_text()
    engine = (model / head.ENGINE).read_text()
    (tmp / "types.inc").write_text(
        cut(h, "struct Q8Matrix {", "/// Rows [row0") +
        cut(h, "[[nodiscard]] constexpr int Q8RowStride", "/// Repacked MXFP4") +
        cut(h, "enum class Epilogue", "/// Same for a dense") +
        cut(h, "inline constexpr int kQ8TailCols", "[[nodiscard]] inline bool HasQ8TailRoom"))
    kernel = (cut(src, "constexpr int kWave", "template<int kGroup>") +
              cut(src, "__device__ inline float Relu2", "__device__ inline float Silu") +
              cut(src, "constexpr int kGemvWaves", "/// Keeps v's two") +
              cut(src, "template<int kTokens, int kRows, int kWaves, bool kExact", "constexpr int kEmbd") +
              cut(unit, "template<int kTokens, int kRows = kGemvRowsPerWave", "/// grid (blocks, regions)"))
    # GCC ignores HIP's unroll pragma, the sole reader of kUnroll.
    kernel = kernel.replace("constexpr int kUnroll", "[[maybe_unused]] constexpr int kUnroll")
    (tmp / "kernel.inc").write_text(kernel.replace("fmaf(", "counted_fma("))
    dispatch = cut(unit, "void GemvQ8(", "void GemvDense(")
    assert dispatch.count("<<<grid, kGemvWaves * kWave, 0, s>>>") == 2
    dispatch = dispatch.replace("<<<grid, kGemvWaves * kWave, 0, s>>>(", "(grid, s, ")
    (tmp / "dispatch.inc").write_text(
        cut(unit, "unsigned Blocks(std::size_t", "}  // namespace") +
        dispatch.replace("GemvQ8Kernel<", "Recorded<"))
    (tmp / "engine.inc").write_text(cut(engine, "void Engine::Head(", "void Engine::MmRead("))


def run(root):
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        generate(root, tmp)
        exe = tmp / "probe"
        subprocess.run([os.environ.get("CXX", "g++"), "-std=c++20", "-O2",
                        "-fno-strict-aliasing", "-Wall", "-Wextra", "-Werror",
                        "-Wno-unknown-pragmas", "-I", tmp, HERE / "probe.cpp", "-o", exe],
                       check=True, timeout=90)
        for value in (None, "0", "01", "1"):
            env = dict(os.environ, OWNGUFO_TRACE73="1")
            env.pop("MUTATE_HEAD87", None)
            if value is None:
                env.pop("OWNGUFO_HEAD87", None)
            else:
                env["OWNGUFO_HEAD87"] = value
            result = subprocess.run([exe, str(int(value == "1"))], env=env, text=True,
                                    stderr=subprocess.PIPE, timeout=60)
            if result.returncode:
                raise RuntimeError(result.stderr)
            messages = [s for s in result.stderr.splitlines() if "nano_head87" in s]
            assert messages == [f"event=nano_head87 rows=3 tokens={3 if value=='1' else 4} "
                                f"exact={int(value=='1')} stage=submitted"], result.stderr


        # Deliberately corrupt one selected result. The independent oracle must object.
        import resource
        env["MUTATE_HEAD87"] = "1"
        resource.setrlimit(resource.RLIMIT_CORE, (0, resource.getrlimit(resource.RLIMIT_CORE)[1]))
        mutant = subprocess.run([exe, "1"], env=env, text=True, stderr=subprocess.PIPE, timeout=60)
        if mutant.returncode == 0 or "std::bit_cast<unsigned>(ref)" not in mutant.stderr:
            raise AssertionError(f"mutation check failed: {mutant.stderr}")
        print("Rejected corrupted third token as expected")


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
