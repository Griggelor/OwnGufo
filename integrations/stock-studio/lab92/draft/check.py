"""Run extracted G83 production kernel bodies with a cooperative CPU block."""
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def section(text, start, end):
    return text[text.index(start):text.index(end, text.index(start))]


def check(root, mutate=False):
    model = root / "src/models/nemochonk_nano"
    hip = model / "hip"
    constants = (hip / "nemochonk_draft_head.hpp").read_text()
    shared = (hip / "nemochonk_sign_keep.hpp").read_text()
    single = (hip / "nemochonk_draft_head.hip").read_text()
    batch = (hip / "nemochonk_mega_batch.hip").read_text()
    engine = (model / "nemochonk_engine.cpp").read_text()
    assert "counter.TakeBuffers(sink, stream, &sink);" in engine
    assert "static_cast<void*>(sign_spread_)" in engine
    assert 'sign_spread_ = Take<float>(sink, hipk::kSignDims, "sign head");' in engine
    assert "mtp_bytes_ += hipk::kSignDims * sizeof(float);" in engine
    assert "static_assert(kMaxVerifyRows >= 2)" in engine
    assert "static_assert(kShortlist == 16 * (Config::kVocab / hipk::kSignChunk));" in engine
    assert "mtp_hidden_, mtp_hidden_ + C::kEmbd" in engine
    assert "energy.size() * sizeof(float)" in engine
    code = "\n".join([
        section(constants, "inline constexpr int kSignDims", "struct SignMatrix"),
        section(shared, "__device__ __forceinline__ float SignEntry", "}  // namespace"),
        section(single, "constexpr int kWave =", "/// One wave per gathered row"),
        section(batch, "constexpr int kSThreads =", "}  // namespace"),
    ])
    with tempfile.TemporaryDirectory() as work:
        path = Path(work)
        if mutate:
            assert code.count(">= 16 ? cut") == 1
            code = code.replace(">= 16 ? cut", ">= 15 ? cut")
        (path / "generated.hpp").write_text(code)
        preparation = section(engine, "std::vector<std::int32_t> dims(C::kEmbd);", "  Check(\n      hipMemcpyAsync(sign_spread_")
        (path / "preparation.hpp").write_text(preparation)
        subprocess.run(["c++", "-std=c++20", "-O2", "-fno-strict-aliasing", "-ffp-contract=off",
                        "-I", path, HERE / "probe.cpp", "-o", path / "probe"], check=True, timeout=60)
        result = subprocess.run([path / "probe"], capture_output=True, timeout=120, text=True)
        if mutate:
            assert result.returncode == 2 and "lane 0 position" in result.stderr, result
            print("G83 draft mutant detected:", result.stderr.strip())
        else:
            assert result.returncode == 0, result
            print(result.stdout.strip())


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    check(Path(sys.argv[1]).resolve(), "--mutate" in sys.argv[2:])
