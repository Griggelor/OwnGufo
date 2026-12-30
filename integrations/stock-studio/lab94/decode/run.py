"""Apply G85 to pinned G84 inputs, exercise the native selector with real sampling types."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from native85 import decode


def section(text, a, b):
    i = text.index(a)
    return text[i:text.index(b, i)]


def generate(root, tmp):
    paths = {k: decode.BASE / ("nemochonk_" + k) for k in decode.PINS}
    (tmp / decode.BASE).mkdir(parents=True)
    for p in paths.values():
        (tmp / p).write_bytes((root / p).read_text(encoding="utf-8").replace("\n", "\r\n").encode())
    last = tmp / paths["speculative.hpp"]
    clean = last.read_bytes()
    last.write_bytes(clean + b"\n")

    def reject():
        before = [(tmp / p).read_bytes() for p in paths.values()]
        try:
            decode.apply(tmp)
        except ValueError:
            assert before == [(tmp / p).read_bytes() for p in paths.values()]
        else:
            raise AssertionError("drift accepted")

    reject()
    last.write_bytes(clean)
    subprocess.run([sys.executable, "-B", decode.__file__, tmp], check=True, timeout=15)
    reject()
    model = root / decode.BASE
    hip = (model / "hip/nemochonk_coupled.hpp").read_text(encoding="utf-8")
    src = (tmp / paths["coupled.cpp"]).read_text()
    hpp = (tmp / paths["coupled.hpp"]).read_text()
    for k in ("speculative.cpp", "speculative.hpp"):
        assert (tmp / paths[k]).read_text().replace(
            "std::optional<ListedDraw85>", "std::optional<sampling::SamplingDistribution>"
        ) == (root / paths[k]).read_text()
    runner = (model / "nemochonk_runner.cpp").read_text()
    assert "ListRule83(working.config())" in runner and "ListedTarget83(sampler, *f, listed)" in runner
    sampler = (root / "src/runtime/sampling/sampling.cpp").read_text()
    rust = (section(sampler, "[[nodiscard]] GufoSamplingConfig RowConfig", "/// The grammar queried") +
            section(sampler, "SamplingDistribution::SamplingDistribution(std::vector<Probability> entries,",
                    "TokenId SamplingDistribution::best_token()") +
            section(sampler, "TokenId SamplingDistribution::Sample(", "static SamplingDistribution DistributionWith") +
            section(sampler, "SamplingDistribution SamplerState::LinearDistribution(", "std::uint64_t NextRandom("))
    (tmp / "rust.hpp").write_text(rust)
    old = (root / paths["coupled.cpp"]).read_text()
    code = ("namespace hipk {\n" + section(hip, "inline constexpr int kNearCap", "/// What CollectNear") +
            section(hip, "struct NearRow {", "/// out[r]") + "}\n" +
            section(hpp, "struct FilteredRows {", "// ---- guided selection") +
            section(src, "float Slack(", "}  // namespace") +
            section(src, "std::optional<FilteredRows> MakeFilteredRows(", "// ---- guided selection") +
            section(old, "std::optional<FilteredRows> ListRule83(", "std::optional<sampling::SamplingDistribution> ListedTarget83(")
            .replace("ListRule83(", "BaselineRule("))
    (tmp / "generated.hpp").write_text(code)


def run(root, sanitize=False, rust=False, timing=False):
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        generate(root, tmp)
        sampler = root / "src/runtime/sampling/logit_sampler"
        flags = (["-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie"]
                 if sanitize else ["-O3"])
        cmd = [os.environ.get("CXX", "g++"), "-std=c++20", "-Wall", "-Wextra", "-Werror",
               "-ffp-contract=off", *flags, "-I", tmp, "-I", root, "-I", sampler / "include",
               HERE / "probe.cpp", "-o", tmp / "test"]
        if timing:
            if sanitize:
                raise ValueError("unsanitized timing only")
            cmd.append("-DHOST_TIMING")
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
        p = subprocess.run([tmp / "test"], capture_output=True, text=True, timeout=65)
        if p.returncode:
            raise RuntimeError(p.stderr[-2000:])
        for result in ("compact", "full"):
            assert p.stderr.splitlines().count("event=nano_minp85 result=" + result) == 1
        print(p.stdout, end="")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("g84", type=Path)
    cli.add_argument("--sanitize", action="store_true")
    cli.add_argument("--rust", action="store_true")
    cli.add_argument("--timing", action="store_true")
    args = cli.parse_args()
    run(args.g84.resolve(), args.sanitize, args.rust, args.timing)
