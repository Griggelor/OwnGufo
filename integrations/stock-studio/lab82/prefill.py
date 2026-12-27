"""Generate or run the isolated G82 prefill replay on a clean Gufo 4da5cd87 tree."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from lab81.prefill import app, cpu_stage, cut

once = app.prefill.once


def stage(src, filtering=False):
    """Reuse the G81 barrier/ballot simulation. Restore both 16-row halves,
    four heads and all key fragments. Each synthetic query is one-hot.
    """
    s = cpu_stage(src, filtering).replace("h < 2;", "h < kIdxHeads;")
    s = s.replace("st < 1;", "st < kIdxDim / 16;")
    # Keep every fragment load. Elide only dot products against zero queries.
    s = once(s, "for (int st = 0; st < kIdxDim / 16; ++st) {\n"
             + ("            " if filtering else "        ") + "const v16h a0",
             "for (int st = axis[h]/16; st <= axis[h]/16; ++st) {\n"
             + ("            " if filtering else "        ") + "const v16h a0")
    if filtering:
        s = once(s, "r<rows;++r) split_count[r*16+split]",
                 "r<32 && t0+r<rows;++r) split_count[(t0+r)*16+split]")
    return s.replace("scalar(qs,", "scalar(qs, rows-t0,")


def generate(root, hip):
    name = app.prefill.KERNEL
    data = (root / name).read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != app.FILES[name][0]:
        raise ValueError("expected clean Gufo 4da5cd87 HIP input")
    src = app.transform(name, data.decode())
    base = (HERE.parent / "lab81/prefill.inc").read_text(encoding="utf-8")
    header = cut(base, "#include <algorithm>", "// The fixture uses")
    header = once(header, "cap=8704;  // 17 full tiles per split", "header_words=16384;")
    scalar, replay = (HERE / "prefill.inc").read_text(encoding="utf-8").split("// @kernels")
    header += scalar
    header += cut(base, "template<class T> struct Buffer", "struct Trial {")
    dense = cut(src, "__global__ __launch_bounds__(256, 3) void IndexerScoreMmaKernel(",
                "__device__ inline std::uint32_t OrderedKey(")
    sample = cut(src, "__global__ __launch_bounds__(256, 3) void IndexerScoreMmaSampleKernel(",
                 "/// Stage 1b:")
    filt = cut(src, "constexpr int kFilterSplits =", "/// Decode Stage 1a:")
    ordered = "__device__ inline std::uint32_t OrderedKey("
    if hip:
        header = "#define DEVICE_TEST 1\n" + header
        body = dense + cut(src, ordered, "/// Decode Stage 1a:")
        body += cut(src, "/// Stage 3: exact Top-2048", "/// grid (heads, rows)")
        body += cut(src, "unsigned Blocks(std::size_t n,", "}  // namespace")
        body += app.prefill.CONTRACT
        body += cut(src, "bool IndexerTopKFiltered(", "bool IndexerTopKDecodeFiltered(")
    else:
        body = cut(src, ordered, "constexpr int kTopKThreads")
        body += stage(dense) + stage(sample) + stage(filt, True)
    return header + body + replay


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--hip", action="store_true")
    mode.add_argument("--emit-hip", type=Path, metavar="FILE")
    mode.add_argument("--sanitize", action="store_true")
    args = parser.parse_args()
    data = generate(args.root, args.hip or args.emit_hip is not None).encode()
    if args.emit_hip is not None:
        args.emit_hip.parent.mkdir(parents=True, exist_ok=True)
        with args.emit_hip.open("xb") as out:
            out.write(data)
        print(f"Generated HIP source, bytes={len(data)} sha256={hashlib.sha256(data).hexdigest()}")
        return
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / ("probe.hip" if args.hip else "probe.cpp")
        exe = Path(tmp) / ("probe.exe" if sys.platform == "win32" else "probe")
        src.write_bytes(data)
        flags = (["hipcc", "--offload-arch=gfx1151"] if args.hip else
                 ["g++", "-fno-strict-aliasing"])
        if args.sanitize:
            flags += ["-fsanitize=address,undefined", "-fno-sanitize-recover=all"]
        subprocess.run([*flags, "-std=c++20", "-O2", "-ffp-contract=off", str(src), "-o", str(exe)],
                       check=True, timeout=180)
        run = [str(exe)]
        if args.hip:
            subprocess.run([*run, "--check-install"], check=True, timeout=30)
            run.append("--run-gfx1151")
        subprocess.run(run, check=True, timeout=300)


if __name__ == "__main__":
    main()
