"""Exercise the actual G87 virtual last-row draw against the dense sampling API."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parents[1]
MODEL = Path("src/models/nemochonk_nano")


def part(text, left, right):
    start = text.index(left)
    return text[start:text.index(right, start)]


def generate(base, trial, folder):
    sampler = (base / "src/runtime/sampling/sampling.cpp").read_text()
    rust = (part(sampler, "[[nodiscard]] GufoSamplingConfig RowConfig", "/// The grammar queried") +
            part(sampler, "SamplingDistribution::SamplingDistribution(std::vector<Probability> entries,",
                 "TokenId SamplingDistribution::best_token()") +
            part(sampler, "TokenId SamplingDistribution::Sample(", "static SamplingDistribution DistributionWith") +
            part(sampler, "SamplingDistribution SamplerState::LinearDistribution(", "std::uint64_t NextRandom("))
    (folder / "rust.hpp").write_text(rust)
    hip = (base / MODEL / "hip/nemochonk_coupled.hpp").read_text()
    hpp = (base / MODEL / "nemochonk_coupled.hpp").read_text()
    cpp = (base / MODEL / "nemochonk_coupled.cpp").read_text()
    common = ("namespace hipk {\n" + part(hip, "inline constexpr int kNearCap", "/// What CollectNear") +
              part(hip, "struct NearRule {", "struct NearRules {") +
              part(hip, "struct NearRow {", "/// out[r]") + "}\n" +
              part(hpp, "struct FilteredRows {", "// ---- guided selection") +
              part(cpp, "float Slack(", "}  // namespace") +
              part(cpp, "std::optional<FilteredRows> MakeFilteredRows(", "// ---- guided selection"))
    (folder / "generated.hpp").write_text(common)
    fixture = (STUDIO / "lab94/decode/probe.cpp").read_text().split("#ifdef HOST_TIMING")[0]
    (folder / "fixture.hpp").write_text(fixture.replace("MakeListedRow(raw)", "MakeListedRow(raw, rule.linear86)"))
    methods = (STUDIO / "lab95/verify/probe.cpp").read_text().split("struct Cost {")[0]
    (folder / "fixture.cpp").write_text(methods.replace('#include "random.hpp"', ''))
    verifier = (base / "src/runtime/speculative/speculative_verifier.hpp").read_text()
    h = (trial / MODEL / "nemochonk_engine.hpp").read_text()
    source = (trial / MODEL / "nemochonk_speculative.cpp").read_text()
    body = (HERE / "sample.cpp").read_text()
    body = body.replace("// COST", part(h,"struct Cost79 {","  Cost79* solo79_"))
    body = body.replace("// BASE", part(verifier, "  [[nodiscard]] virtual sampling::TokenId SampleLastLogits(",
                                        "  [[nodiscard]] virtual sampling::TokenId SampleVerificationLogits("))
    body = body.replace("// METHOD", part(source, "sampling::TokenId NemoChonkTargetExecutor::SampleLastLogits(",
                                          "void NemoChonkTargetExecutor::SaveState("))
    (folder / "test.cpp").write_text(body)


def run(base, trial, rust):
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        generate(base, trial, tmp)
        sampler = base / "src/runtime/sampling/logit_sampler"
        cmd = [os.environ.get("CXX", "g++"), "-std=c++20", "-Wall", "-Wextra", "-Werror",
               "-ffp-contract=off", "-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
               "-no-pie", "-I", tmp, "-I", base, "-I", sampler / "include", tmp / "test.cpp", "-o", tmp / "test"]
        if rust:
            ffi, lib = tmp / "libgufo_ffi.rlib", tmp / "libgufo_logit_sampler.a"
            for name, kind, src, dest, extra in (
                    ("gufo_ffi", "rlib", base / "src/platform/ffi/src/lib.rs", ffi, []),
                    ("gufo_logit_sampler", "staticlib", sampler / "src/lib.rs", lib, ["--extern", f"gufo_ffi={ffi}"])):
                subprocess.run(["rustc", "--edition=2024", "-O", "--crate-name", name,
                                "--crate-type=" + kind, src, "-o", dest, *extra], check=True, timeout=120)
            cmd += ["-DREAL_RUST", lib, "-pthread", "-ldl", "-lm"]
        else:
            subprocess.run([*cmd, "-DREAL_RUST", "-fsyntax-only"], check=True, timeout=90)
        subprocess.run(cmd, check=True, timeout=90)
        subprocess.run([tmp/"test"], check=True, timeout=90)


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), "--rust" in sys.argv[3:])
