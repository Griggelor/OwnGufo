"""Reproduce the installed Nano scratch lifetime and pass plan with a fake HIP heap."""
from pathlib import Path
import re
import sys
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent


def part(text, start, end):
    return text[text.index(start):text.index(end, text.index(start))]


def local(name):
    return (HERE / name).read_text(encoding="utf-8")


def flash(root: Path):
    q = root / "src/families/qwen"
    engine = q / "qwen4exp_engine"
    config = (q / "qwen4exp_model/config.hpp").read_text(encoding="utf-8")
    kernels = (engine / "rocm/kernels.hpp").read_text(encoding="utf-8")
    model = (engine / "rocm/device_model.hpp").read_text(encoding="utf-8")
    executor = (engine / "rocm/executor.cpp").read_text(encoding="utf-8")
    draft = (engine / "dflash2.cpp").read_text(encoding="utf-8")
    dh = (engine / "dflash2.hpp").read_text(encoding="utf-8")
    repl = {
        "GEOMETRY": part(config, "struct Geometry {", "  [[nodiscard]] bool IsPleLayer") + "};",
        "HEADS": part(model, "struct MixerHeads {", "struct DeviceLayer {"),
        "GDN": part(kernels, "struct RollbackRows {", "/// Rollback inputs"),
        "ENSURE": part(executor, "bool Executor::EnsureRollback(", "bool Executor::AllocateGdnRing("),
        "ROLLBACK": part(executor, "std::size_t Executor::RollbackBytes(", "std::size_t Executor::DemandMappedBytes("),
        "TABLE": re.search(r"static constexpr std::size_t kTableRows = [0-9]+;", dh).group(),
        "WINDOWROW": part(dh, "[[nodiscard]] std::size_t WindowRowBytes()", "  [[nodiscard]] std::size_t WindowBytes()"),
        "WINDOW": part(dh, "static constexpr int kLayers", "  /// What a target feature"),
        "DRAFT": part(draft, "std::size_t Dflash2::StateBytes()", "bool Dflash2::HasSubset()"),
    }
    value = local("flash.cpp")
    for key, code in repl.items():
        value = value.replace("// " + key, code)
    return value


def source(base: Path, root: Path):
    model = root / "src/models/nemochonk_nano"
    hip = root / "src/runtime/hip"
    cpp = (model / "nemochonk_engine.cpp").read_text(encoding="utf-8")
    header = (model / "nemochonk_engine.hpp").read_text(encoding="utf-8")
    pre = (model / "hip/nemochonk_prefill.hip").read_text(encoding="utf-8")
    ph = (model / "hip/nemochonk_prefill.hpp").read_text(encoding="utf-8")

    def runtime(name):
        return re.sub('^#include .*|^#pragma once', '', (hip / name).read_text(encoding="utf-8"),
                      flags=re.MULTILINE)

    def const(src, key):
        return re.search(rf"(?:inline )?constexpr int {key} = [^;]+;", src).group()

    assert 'decode_scratch_ = scratch(kMaxBatchRows, false, {}, nullptr, stream);' in cpp
    assert 'if (mtp_loaded_ && follow)' in cpp and 'MtpFollow(s, sc, pos0, rows);' in cpp
    assert 'const int head_rows = mtp_loaded_ ? rows : logit_rows;' in cpp
    assert 'if (sc.final_ranges >= 0 && il + 1 == static_cast<int>(blocks_.size()) &&' in cpp
    assert 'o16 != nullptr && b.kind.ffn == Ffn::kDense)' in cpp
    assert 'static constexpr std::size_t kWideAlign = 256;' in header
    assert 'constexpr int kNw = 8, kKc = 64;' in pre
    assert 'const int parts = g.n / kUnitRows;' in pre and '(u % parts) * kUnitRows' in pre
    assert 'const int full = c / bm, rem = c % bm, rf = (rem + 15) / 16;' in pre
    before = (base / "src/models/nemochonk_nano/nemochonk_engine.cpp").read_text(encoding="utf-8")
    real = part(before, 'struct Engine::Scratch {', 'Session::~Session()')
    fixed = part(cpp, 'struct Engine::Scratch {', 'Session::~Session()')
    return '\n'.join([
        local("fake.cpp"),
        '#include "src/runtime/hip/heap_placement.hpp"',
        '#include "src/models/nemochonk_nano/nemochonk_config.hpp"',
        '#include "src/models/nemochonk_nano/nemochonk_pass_plan.hpp"',
        runtime("strict_vram.hpp"),
        'bool gufo::hip::strict68::Gate::Check(const char*, Bytes, bool, bool) { return allow; }',
        '#define ENGINE_ENABLE_HIP 1', runtime("managed_alloc.hpp"),
        runtime("buffer_sink.hpp"), runtime("buffer_sink.cpp"),
        'namespace gufo::models::nemochonk {',
        part(header, 'struct Fused {', '/// Prefill yield:'),
        'namespace hipk { struct GdpReplay {}; constexpr int kFilterSlots80=128, kUsed=10, kExperts=512;',
        part(ph, 'enum class ActPrecision', '/// The fold mode'),
        part(ph, '[[nodiscard]] constexpr int ActStride', '/// Writes w.d'),
        const(ph, 'kMoePassTokens'), const(pre, 'kGroupTokens'), const(pre, 'kMoeMaxTiles'),
        const(pre, 'kMoeRegWNa'), const(pre, 'kMoeUpSplitTokens'),
        part(pre, 'std::size_t MoeGemmScratchBytes()', 'void MoeUpGemm('),
        '}', part(cpp, 'constexpr int kLdE =', '// Weight prefetches'),
        part(cpp, 'constexpr hipk::ActPrecision kPrefillPrecision', '/// Q and P of'),
        part(cpp, 'template<class T>\nT* Take(hip::BufferSink&', 'constexpr std::size_t kScreenInputBytes'),
        'struct Lane {}; struct Engine { struct Scratch; bool mtp_loaded_{};',
        'static constexpr int kMaxPassCheckpoints=8, kMaxVerifyBatch=16, kMaxDecodeBatch=16;',
        'static ' + const(header, 'kMaxBatchRows'), 'static ' + const(header, 'kPassRows'),
        'void FinalRows(Scratch&, int, int) const; };',
        fixed, "struct Baseline : Engine { struct Scratch; };",
        real.replace('struct Engine::Scratch {', 'struct Baseline::Scratch {'),
        part(cpp, 'void Engine::FinalRows(', 'void Engine::FinishRows('),
        const(cpp, 'kFilterPromptFrom'),
        "namespace hipk { bool canReuse(ActPrecision p, int rows) {",
        part(pre, 'const bool reuse = p != ActPrecision::kF16x2', '  for (int t0'),
        'return reuse; }}',
        '}', flash(root), local("tiles.cpp"),
        local("cancel.cpp").replace("// CANCEL", part(cpp, "    if (cancellable) {",
                   "    if (groups > 1 && next_group < groups &&")).replace("// PREFILL",
                   part(cpp, "void Engine::Prefill(Session&", "bool Engine::WideFits()")
                   .replace("Engine::Prefill(", "Monitor::Prefill(")),
        local("cases.cpp"), local("passes.cpp").replace("// RECOVERY",
                    part(cpp, "      const auto recover84 =", "      const int width80 =")),
    ])


def validate(base: Path, root: Path):
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "host.cpp"
        path.write_text(source(base, root), encoding="utf-8")
        binary = Path(temp) / "host"
        subprocess.run(["g++", "-std=c++20", "-Wall", "-Wextra", "-Werror", "-O0", "-I", str(root),
                        str(path), "-o", str(binary)], check=True, timeout=90)
        result = subprocess.run([str(binary)], env={"OWNGUFO_STRICT_VRAM":"1"},
                                text=True, capture_output=True, timeout=30)
        if result.returncode:
            raise RuntimeError(result.stderr[:2500])
        print(result.stdout.strip())


if __name__ == "__main__":
    validate(Path(sys.argv[1]), Path(sys.argv[2]))
