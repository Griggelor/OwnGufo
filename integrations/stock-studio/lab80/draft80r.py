"""Greedy CPU scheduling experiment. Run with the unmodified Gufo 4da5cd87 root."""
from pathlib import Path
import argparse
import hashlib
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent


def read(folder, ext, digest):
    raw = (folder / "src/models/nemochonk_nano" / ("nemochonk_coupled." + ext)).read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"unreviewed {ext} input")
    return raw.decode("utf-8")


def part(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


def generate(folder):
    h = read(folder, "hpp", "1bb3103d0b2a4baaab2e01492b13fc86836a70daf38f97bab80530e62711d526")
    c = read(folder, "cpp", "908aea148386efc4f13c2e9225ad1782122283bb40bec2870dfd75bef8114fad")
    defs = [
        part(h, "struct CoupledDraft {", "[[nodiscard]] CoupledDraft CoupledDraftPick"),
        part(h, "inline constexpr std::size_t kGuidedForcedMin", "/// The drafts of several sessions"),
        part(h, "struct NemoChonkTreeStep {", "[[nodiscard]] NemoChonkTreeStep Run"),
        part(c, "constexpr float kPassCost", "/// The same of the likeliest"),
        part(c, "float Logit(float", "}  // namespace"),
        part(c, "float DraftAcceptance(float", "float SampledDraftAcceptance"),
        part(c, "VerifyPlanner::VerifyPlanner(", "namespace {"),
        part(c, "CoupledDraft GreedyDraftPick(", "BatchVerifyPlanner::BatchVerifyPlanner("),
    ]
    step = part(c, "NemoChonkTreeStep RunNemoChonkTreeStep(", "}  // namespace gufo::models")
    source = (ROOT / "draft80r.cpp").read_text(encoding="utf-8")
    return source.replace("// @definitions", "\n".join(defs)).replace("// @step", step)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("upstream", type=Path)
    cli.add_argument("--sanitize", action="store_true")
    args = cli.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "probe"
        flags = ["-O3"]
        if args.sanitize:
            flags = ["-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie"]
        subprocess.run(["g++", "-std=c++20", "-Wall", "-Wextra", "-Werror", "-ffp-contract=off",
                        *flags, "-x", "c++", "-", "-o", str(exe)], input=generate(args.upstream),
                       text=True, check=True)
        subprocess.run([exe], check=True)
