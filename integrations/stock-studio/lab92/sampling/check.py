"""Compile the G83 selection functions against the pinned Rust sampler."""
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(sys.argv[1]).resolve() / "src"
model = root / "models/nemochonk_nano"
src = (model / "nemochonk_coupled.cpp").read_text()
hpp = (model / "nemochonk_coupled.hpp").read_text()
hip = (model / "hip/nemochonk_coupled.hpp").read_text()
sampler = root / "runtime/sampling/logit_sampler"
here = Path(__file__).resolve().parent


def between(text, a, b):
    i = text.index(a)
    return text[i:text.index(b, i)]


def run(*args):
    subprocess.run(args, check=True, timeout=100)


with tempfile.TemporaryDirectory() as work:
    path = Path(work)
    code = ("namespace hipk {\n" + between(hip, "inline constexpr int kNearCap", "/// What CollectNear") +
            between(hip, "struct NearRow {", "/// out[r]") + "}\n" +
            between(hpp, "struct FilteredRows {", "/// The sampler's distribution over a listed row.") +
            between(src, "float Slack(", "}  // namespace") +
            between(src, "std::optional<FilteredRows> MakeFilteredRows(", "// ---- guided selection"))
    (path / "generated.hpp").write_text(code)
    cmd = ["g++", "-std=c++20", "-O2", "-ffp-contract=off", "-I", path, "-I", sampler/"include",
           here/"probe.cpp", "-o", path/"test"]
    if "--syntax" in sys.argv:
        run(*cmd, "-fsyntax-only")
    else:
        ffi = path / "libgufo_ffi.rlib"
        lib = path / "libgufo_logit_sampler.a"
        run("rustc", "--edition=2024", "-O", "--crate-name", "gufo_ffi", "--crate-type=rlib",
            root/"platform/ffi/src/lib.rs", "-o", ffi)
        run("rustc", "--edition=2024", "-O", "--crate-name", "gufo_logit_sampler", "--crate-type=staticlib",
            sampler/"src/lib.rs", "--extern", f"gufo_ffi={ffi}", "-o", lib)
        run(*cmd, lib, "-pthread", "-ldl", "-lm")
        run(path / "test")
