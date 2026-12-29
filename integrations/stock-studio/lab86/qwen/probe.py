"""Reproduce the two Gufo upload walks with CPU storage. No model or HIP required."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
DIR = Path("src/families/qwen/qwen4exp_engine/rocm")
BASE = "4da5cd873eee8af0baa9ff267770fa9ea1119518"
PR = "c887aed93682f3b84e4b3d00aef66142ed498e41"
PINS = {
    BASE: {
        "device_model.cpp": "a589eb8155535f58c6adfd5ed6c3b790e22c7f3d092ec069bef54bf5d89b75da",
        "kernels_small_gemm.hip.cpp": "dcf5c7397f355bdab7bb7e5d7dbd81c1c3d0f03977fa8e3b2ea8eb56d419a847",
        "kernels.hpp": "d94c11039bf47dc0633608178cae22d5344a287236a8b84159528346af63000d",
    },
    PR: {
        "device_model.cpp": "0cf9484d6a06a269d66ae2eceeae1527941a17ff282bf73f6d7833c2fdd58744",
        "kernels_small_gemm.hip.cpp": "298364867a089c6cd1b76a0593daeaf8344606cde3f2fa565e72ee766f56df70",
        "kernels.hpp": "2ec37b55ede6b90c6a6bb6fc644714900292375f148059e179f046046a3f8a9b",
        "c11_weights.cpp": "ed8838e15e66b82ca8283154a935d7c49b9b5d0a5f4501ffa47914831511d1c6",
        "c11_weights.hpp": "01371d48eafb3618a5df6da74cb8d31273903e3145bd9b97511f211c16263a93",
    },
}


def read(root, rev, filename, git):
    rel = DIR / filename
    raw = (subprocess.check_output(["git", "-C", root, "show", f"{rev}:{rel.as_posix()}"],
                                   timeout=30) if git else (root / rel).read_bytes())
    raw = raw.replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != PINS[rev][filename]:
        raise ValueError(f"source differs: {rev} {rel}")
    return raw.decode("utf-8")


def extract(src, start, end):
    i = src.index(start)
    return src[i:src.index(end, i)]


def generate(tmp, root, rev, git):
    files = {f: read(root, rev, f, git) for f in PINS[rev]}
    dev = files["device_model.cpp"]
    start = "  DeviceTensor HalfProjection(" if rev == BASE else "  static std::size_t C11Bytes("
    constants = extract(files["kernels.hpp"], "inline constexpr std::size_t kC12BlockBytes",
                        "/// SmallGemm of an F16")
    code = (extract(dev, "constexpr std::size_t kTailMargin =", "\n") + "\n" + constants
            + extract(files["kernels_small_gemm.hip.cpp"], "bool EncodeC12(", "bool SmallGemmC12(")
            + "struct Upload : Storage {\n"
            + extract(dev, start, "  DeviceTensor UploadWidened(") + "};\n")
    (tmp / ("base.inc" if rev == BASE else "pr.inc")).write_text(code, encoding="utf-8")
    if rev == PR:
        (tmp / DIR).mkdir(parents=True)
        for f in ("c11_weights.cpp", "c11_weights.hpp"):
            (tmp / DIR / f).write_text(files[f], encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path, help="Local Git repository with both commits or Gufo base tree")
    parser.add_argument("candidate", nargs="?", type=Path, help="Gufo PR tree when using two trees")
    parser.add_argument("--sanitize", action="store_true")
    parser.add_argument("--cxx", default="g++")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        generate(tmp, args.base, BASE, args.candidate is None)
        generate(tmp, args.candidate or args.base, PR, args.candidate is None)
        flags = ["-fsanitize=address,undefined", "-fno-sanitize-recover=all"] if args.sanitize else []
        exe = tmp / "probe.exe"
        subprocess.run([args.cxx, "-std=c++20", "-pthread", "-O2", "-Wall", "-Wextra",
                        *flags, "-I", tmp, HERE / "probe.cpp", tmp / DIR / "c11_weights.cpp",
                        "-o", exe], check=True, timeout=120)
        subprocess.run([exe], check=True, timeout=90)


if __name__ == "__main__":
    main()
