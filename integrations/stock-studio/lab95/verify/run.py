"""Probe the G86 candidate and verification paths against full G85 sampling."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parents[1]
MODEL = Path("src/models/nemochonk_nano")
sys.dont_write_bytecode = True
sys.path.insert(0, str(STUDIO))


def section(text, a, b):
    i = text.index(a)
    return text[i:text.index(b, i)]


def generate(root, tmp):
    from native86 import lookup, verify
    model = tmp / MODEL
    model.mkdir(parents=True)
    (model / "hip").mkdir()
    for name in verify.PINS:
        path = MODEL / name
        (tmp / path).write_bytes((root / path).read_text().replace("\n", "\r\n").encode())
    lookup.apply(tmp)
    src = model / "nemochonk_coupled.cpp"
    clean = src.read_bytes()
    src.write_bytes(clean + b"\n")

    def reject():
        before = {p: p.read_bytes() for p in model.rglob("*") if p.is_file()}
        try:
            verify.apply(tmp)
        except ValueError:
            assert before == {p: p.read_bytes() for p in model.rglob("*") if p.is_file()}
        else:
            raise AssertionError("verify overlay accepted unexpected source")

    reject()
    src.write_bytes(clean)
    verify.apply(tmp)
    reject()
    hip = (root / MODEL / "hip/nemochonk_coupled.hpp").read_text()
    hpp = (model / "nemochonk_coupled.hpp").read_text()
    cpp = src.read_text()
    spec = (model / "nemochonk_speculative.cpp").read_text()
    sampler = (root / "src/runtime/sampling/sampling.cpp").read_text()
    rust = (section(sampler, "[[nodiscard]] GufoSamplingConfig RowConfig", "/// The grammar queried") +
            section(sampler, "SamplingDistribution::SamplingDistribution(std::vector<Probability> entries,",
                    "TokenId SamplingDistribution::best_token()") +
            section(sampler, "TokenId SamplingDistribution::Sample(", "static SamplingDistribution DistributionWith") +
            section(sampler, "SamplingDistribution SamplerState::LinearDistribution(", "std::uint64_t NextRandom("))
    (tmp / "rust.hpp").write_text(rust)
    code = ("namespace hipk {\n" + section(hip, "inline constexpr int kNearCap", "/// What CollectNear") +
            section(hip, "struct NearRule {", "struct NearRules {") +
            section(hip, "struct NearRow {", "/// out[r]") + "}\n" +
            section(hpp, "struct FilteredRows {", "// ---- guided selection") +
            section(cpp, "float Slack(", "}  // namespace") +
            section(cpp, "std::optional<FilteredRows> MakeFilteredRows(", "// ---- guided selection"))
    (tmp / "generated.hpp").write_text(code)
    h85 = (root / MODEL / "nemochonk_coupled.hpp").read_text()
    c85 = clean.decode()
    original = (section(h85, "struct FilteredRows {", "// ---- guided selection") +
                section(c85, "float Slack(", "}  // namespace") +
                section(c85, "std::optional<FilteredRows> MakeFilteredRows(", "// ---- guided selection"))
    (tmp / "original.hpp").write_text(original)
    # Share G85's request fixture and randomized full-distribution oracle only.
    old = (STUDIO / "lab94/decode/probe.cpp").read_text()
    preamble = old[:old.index("#ifdef HOST_TIMING")]
    preamble = preamble.replace("MakeListedRow(raw)", "MakeListedRow(raw, rule.linear86)")
    (tmp / "fixture.hpp").write_text(preamble)
    random = old[old.index("  std::mt19937 random(8501);"):]
    (tmp / "random.hpp").write_text("void random_rows(sampling::SamplingConfig base) {\n"
                                    "  using namespace sampling;\n" + random)
    winners = section(spec, "static bool Winners86(", "\n}") + "\n}\n"
    methods = section(spec, "void NemoChonkTargetExecutor::ListRows(",
                      "std::size_t NemoChonkTargetExecutor::VocabularySize()")
    engine = (model / "nemochonk_engine.cpp").read_text()
    wait = section(engine, "void Engine::CheckedCompletion86(", "void Engine::Settle()")
    verifier = (root / "src/runtime/speculative/speculative_verifier.hpp").read_text()
    base = section(verifier, "  [[nodiscard]] virtual sampling::TokenId SampleVerificationLogits(",
                   "  [[nodiscard]] virtual VerificationChunkResult ForwardVerificationChunk(")
    (tmp / "base.hpp").write_text(base)
    chunk = section(spec, "speculative::VerificationChunkResult\nNemoChonkTargetExecutor::ForwardVerificationChunk(",
                    "speculative::TargetVerificationBatch\nNemoChonkTargetExecutor::ForwardVerificationBatch(")
    (tmp / "methods.hpp").write_text(wait + winners + methods + chunk)
    assert "Winners86(e, listed_, rows, VocabularySize(), result.predictions)" in spec
    assert "MakeListedRow(*near++, x->filtered_->linear86)" in spec
    assert "f->linear86" in (model / "nemochonk_runner.cpp").read_text()


def run(root, sanitize=False, rust=False, timing=False):
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        generate(root, tmp)
        sampler = root / "src/runtime/sampling/logit_sampler"
        flags = (["-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie"]
                 if sanitize else ["-O3"])
        cmd = [os.environ.get("CXX", "g++"), "-std=c++20", "-Wall", "-Wextra", "-Werror",
               "-ffp-contract=off", *flags, "-I", tmp, "-I", root, "-I", sampler / "include",
               HERE / ("order.cpp" if timing else "probe.cpp"), "-o", tmp / "test"]
        if rust:
            ffi, lib = tmp / "libgufo_ffi.rlib", tmp / "libgufo_logit_sampler.a"
            for name, kind, src, dest, extra in (
                    ("gufo_ffi", "rlib", root / "src/platform/ffi/src/lib.rs", ffi, []),
                    ("gufo_logit_sampler", "staticlib", sampler / "src/lib.rs", lib, ["--extern", f"gufo_ffi={ffi}"])):
                subprocess.run(["rustc", "--edition=2024", "-O", "--crate-name", name,
                                "--crate-type=" + kind, src, "-o", dest, *extra], check=True, timeout=120)
            cmd += ["-DREAL_RUST", lib, "-pthread", "-ldl", "-lm"]
        else:
            subprocess.run([*cmd, "-DREAL_RUST", "-fsyntax-only"], check=True, timeout=90)
        subprocess.run(cmd, check=True, timeout=90)
        if timing:
            subprocess.run([tmp/"test"], check=True, timeout=90)
            return
        for forced in ("0", "1"):
            subprocess.run([tmp / "test"], check=True, timeout=90,
                           env={**os.environ, "OWNGUFO_ARGMAX86": forced})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("g85", type=Path)
    cli.add_argument("--sanitize", action="store_true")
    cli.add_argument("--rust", action="store_true")
    cli.add_argument("--timing", action="store_true")
    args = cli.parse_args()
    if args.sanitize and args.timing:
        cli.error("Use an unsanitized build for timing")
    run(args.g85.resolve(), args.sanitize, args.rust, args.timing)
