"""Use the existing synthetic dense sampler and execute the installed G88 selectors."""
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parents[1]


def validate(root):
    sample = runpy.run_path(str(STUDIO / "lab96/verify/sample.py"))
    part = sample["part"]
    model = root / sample["MODEL"]
    engine = (model / "nemochonk_engine.hpp").read_text()
    source = (model / "nemochonk_speculative.cpp").read_text()
    verifier = (root / "src/runtime/speculative/speculative_verifier.hpp").read_text()
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        sample["generate"](root, root, tmp)
        test = tmp / "test.cpp"
        code = test.read_text()
        # Real target methods, synthetic full-logit source, request history and Rust boundary.
        probe = part(engine, "struct Mtp88 {", "class Engine {")
        code = code.replace("struct Engine {", probe + "struct Engine {")
        base = part(verifier, "  [[nodiscard]] virtual sampling::TokenId SampleVerificationLogits(",
                    "  [[nodiscard]] virtual VerificationChunkResult ForwardVerificationChunk(")
        code = code.replace("struct ISpeculativeTargetExecutor {", """
struct SampledVerificationResult { TokenId token; bool accepted; };
namespace speculative { using ::SampledVerificationResult; }
struct ISpeculativeTargetExecutor {
  std::span<const float> CopyVerificationLogits(std::size_t) { return CopyLastLogits(); }
""" + base)
        code = code.replace("  TokenId SampleLastLogits", """
  std::vector<ListedRow> listed_;
  std::optional<ListedDraw85> ListedDistribution(std::size_t, const sampling::SamplerState&) const;
  TokenId SampleVerificationLogits(std::size_t, sampling::SamplerState&) override;
  SampledVerificationResult VerifySampledToken(std::size_t, TokenId, std::span<const TokenId>,
      std::span<const float>, double, sampling::SamplerState&) override;
  TokenId SampleLastLogits""")
        methods = part(source, "std::optional<ListedDraw85>\nNemoChonkTargetExecutor::ListedDistribution(",
                       "std::size_t NemoChonkTargetExecutor::VocabularySize()")
        code = code.replace("int main() {", methods + "\nvoid single() {")
        code = code.replace("G87 virtual sample", "G88 virtual sample")
        code = code.replace("    ISpeculativeTargetExecutor& dispatch = x;", """
    if (i%2) observe(x);
    ISpeculativeTargetExecutor& dispatch = x;""")
        code = code.replace("void single() {", '#include "cases.cpp"\nvoid single() {')
        test.write_text(code + "\nint main() { single(); verify(); }\n")
        exe = tmp / "test"
        subprocess.run(["g++", "-std=c++20", "-Wall", "-Wextra", "-Werror", "-O1",
                        "-ffp-contract=off", "-fsanitize=address,undefined",
                        "-fno-sanitize-recover=all", "-no-pie", "-I", str(HERE),
                        "-I", str(root), "-I", str(root / "src/runtime/sampling/logit_sampler/include"),
                        str(test), "-o", str(exe)], check=True, timeout=120)
        subprocess.run([str(exe)], check=True, timeout=90)


if __name__ == "__main__":
    validate(Path(sys.argv[1]).resolve())
