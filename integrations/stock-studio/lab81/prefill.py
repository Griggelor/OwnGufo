"""python3 -B lab81/prefill.py CLEAN_GUFO [--hip | --emit-hip FILE]

Build a temporary G80 prefill operator test. CPU mode keeps the actual sampling,
tiling, staging, score epilogues and causal predicate. It substitutes scalar
FP16 inputs / FP32 arithmetic, local stores and host selection for wave ops.
--hip requires hipcc and gfx1151. It runs the unmodified four device kernels.
--emit-hip writes a standalone HIP translation unit, requiring no project
includes or additional defines. It neither compiles nor launches anything.
"""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from native80 import apply as app


def cut(src, start, end):
    i = src.index(start)
    return src[i:src.index(end, i)]


def cpu_stage(src, filter_stage):
    # First sweep initializes the simulated LDS. No reinitialization of
    # counters during the per-lane scoring sweep.
    src = app.prefill.once(src, "  for (int i = tid;", "  if (staging) {\n  for (int i = tid;")
    src = src.replace("  __syncthreads();", "  return; }", 1)
    if filter_stage:
        src = app.prefill.once(src, "key <= pos0 + t", "key <= pos0 + t + int(expose_future)")
        src = src[:src.index("  __syncthreads();")] + """
  if (tid == 255)
    for (int r=0;r<rows;++r) split_count[r*16+split]=lds_cnt[r];
}
"""
        a = src.index("            const std::uint32_t mask =")
        b = src.index("          };", a)
        src = src[:a] + """
            if (pass) {
              unsigned pos = lds_cnt[t_local]++;
              if (pos < unsigned(per_split))
                cand[(t*kFilterSplits+split)*per_split+pos]={k_ord,unsigned(key)};
            }
""" + src[b:]
    pattern = r"__builtin_amdgcn_wmma_f32_16x16x16_f16_w32\(a([01]), (b[01]?)\[st\], (acc\w+)\)"
    src, n = re.subn(pattern, r"scalar(qs, 16*\1+hi, h, st, \2[st], \3)", src)
    if n != (4 if filter_stage else 2):
        raise ValueError("WMMA drift")
    # Fixture invariants: heads 2/3 are zero and active inputs fit in
    # one 16-element fragment. Elide only those zero terms on the CPU.
    return src.replace("h < kIdxHeads;", "h < 2;").replace("st < kIdxDim / 16;", "st < 1;")


def generate(root, hip):
    name = app.prefill.KERNEL
    data = (root / name).read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != app.FILES[name][0]:
        raise ValueError("expected clean Gufo 4da5cd87 HIP input")
    src = app.transform(name, data.decode())
    sample = cut(src, "__global__ __launch_bounds__(256, 3) void IndexerScoreMmaSampleKernel(",
                 "/// Stage 1b:")
    filt = cut(src, "constexpr int kFilterSplits =", "/// Decode Stage 1a:")
    ordered = cut(src, "__device__ inline std::uint32_t OrderedKey(", "constexpr int kTopKThreads")
    if hip:
        body = cut(src, "__device__ inline std::uint32_t OrderedKey(", "/// SelectRest from")
        body += sample + cut(src, "/// Stage 1b:", "constexpr int kFilterSplits =") + filt
        body += cut(src, "/// Stage 3: exact Top-2048", "/// grid (heads, rows)")
    else:
        body = ordered + cpu_stage(sample, False) + cpu_stage(filt, True)
    template = (HERE / "prefill.inc").read_text(encoding="utf-8")
    return ("#define DEVICE_TEST 1\n" if hip else "") + app.prefill.once(template, "// @device", body)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--hip", action="store_true")
    mode.add_argument("--emit-hip", type=Path, metavar="FILE")
    args = parser.parse_args()
    if args.emit_hip is not None:
        data = generate(args.root, True).encode("utf-8")
        args.emit_hip.parent.mkdir(parents=True, exist_ok=True)
        with args.emit_hip.open("xb") as out:
            out.write(data)
        print(f"Generated HIP source, bytes={len(data)} sha256={hashlib.sha256(data).hexdigest()}")
        return
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / ("probe.hip" if args.hip else "probe.cpp")
        exe = Path(tmp) / ("probe.exe" if sys.platform == "win32" else "probe")
        src.write_text(generate(args.root, args.hip), encoding="utf-8")
        flags = (["hipcc", "--offload-arch=gfx1151"] if args.hip else
                 ["g++", "-fno-strict-aliasing", "-fsanitize=undefined", "-fno-sanitize-recover=all"])
        subprocess.run([*flags, "-std=c++20", "-O2", "-ffp-contract=off", str(src), "-o", str(exe)],
                       check=True, timeout=180)
        subprocess.run([str(exe)], check=True, timeout=180)


if __name__ == "__main__":
    main()
