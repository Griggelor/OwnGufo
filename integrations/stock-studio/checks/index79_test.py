"""python3 -B checks/index79_test.py CLEAN_GUFO

Run the integrated G79 dispatch, tiled staging and candidate iterator on CPU.
HIP execution, WMMA rounding, ballot/atomic compaction and speed need a GPU.
"""
from pathlib import Path
import hashlib
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from native79 import apply as app


def cut(s, begin, end):
    a = s.index(begin)
    return s[a:s.index(end, a)]


def harness(engine, kernel, common):
    dispatch = cut(kernel, "template<bool kFiltered, int kTile>", "void IndexerScoresLanes(")
    dispatch += cut(kernel, "bool IndexerTopKDecodeFiltered(", "void Attention(")
    dispatch = re.sub(r'<<<.*?>>>', '', dispatch, flags=re.S)
    stages = cut(kernel, "template<int kRows79>\n__device__", "/// grid (lanes, key tiles)")
    stages += cut(kernel, "template<int kRows79>\n__global__ __launch_bounds__(256, 4) void IndexerScoreDecodeMmaFilterKernel(",
                  "/// Stage 3: exact Top-2048")
    # Simulate the F16 fragment layout independently of wave scheduling.
    # Record passing keys before ballot compaction. Other lanes can only
    # trigger extra emit iterations, which still require the local pass.
    stages = stages.replace("__builtin_amdgcn_wmma_f32_16x16x16_f16_w32(a, b[st], acc)",
                            "mma(qs, a, b[st], acc, h, st, ln, hi)")
    begin = stages.index("            const std::uint32_t mask =")
    end = stages.index("          }\n        }\n        k0 = next_k0;", begin)
    stages = stages[:begin] + "            if (pass) selected[t_local][key] = k_ord;\n" + stages[end:]
    stages = stages.replace("  __syncthreads();\n  if (tid < rows)", "  return;\n  if (tid < rows)")
    dense = cut(engine, "    const auto run_dense =", "    if (sc.prefill && p0 >= kFilterPromptFrom)")
    iterator = cut(kernel, "  uint2 e[kBatch];\n  const auto load", "  SelectTop12(for_each, k, s);")
    # Change one production expression at a time in this temporary build.
    dense = app.index.change(dense, "C::kIdxTopK) - start, 0, nr)",
                             "C::kIdxTopK) - start + corrupt_prefix, 0, nr)")
    stages = app.index.change(stages, "qs[ln & (kRows79 - 1)]",
                              "qs[ln & (corrupt_tile ? 0 : kRows79 - 1)]", 2)
    iterator = app.index.change(iterator, "if (total_n <= kBatch * kTopKThreads)",
                                "if (corrupt_candidate || total_n <= kBatch * kTopKThreads)")
    return (ROOT / "checks/index79_cpu.inc").read_text().replace(
        "// @tree", cut(common, "__device__ inline bool TreeMasked(", "/// Input t = -3")).replace(
        "// @dense", dense).replace("// @stages", stages).replace(
        "// @dispatch", dispatch).replace("// @iterator", iterator)


def main(root):
    def read(name):
        data = (root / name).read_bytes()
        assert hashlib.sha256(data).hexdigest() == app.FILES[name][0], name
        return data.decode()

    path = app.index.KERNEL
    base = app.previous.transform(path, read(path))
    kernel = app.transform(path, read(path))
    engine = app.transform(app.index.ENGINE, read(app.index.ENGINE))
    misc = read(path.replace("_kernels", "_mega_misc"))
    common = (root / path.replace("_kernels.hip", "_kernels_common.hpp")).read_text()
    assert hashlib.sha256(common.encode()).hexdigest() == "d7339306e55b959eb3c55d673a61bc2c0a859079a9b89b7ec3cd778f59a0066d"
    assert "if (n <= kTopKKeys)" in cut(misc, "void TopKSmallRow(", "  const float* sr = score")
    assert "if (n <= k)" in cut(kernel, "void TopKKernel(", "  constexpr int kHeld = 4;")
    assert "stage=submitted identity_rows=%zu" in engine
    assert "sc.identity_rows = sc.dense_rows = sc.filtered_rows = sc.fallback_rows = 0;" in engine
    assert "IndexerScoreDecodeBlock<8>(0," in kernel
    for start, end in (("void IndexerScoreDecodeSampleKernel(", "/// Decode Stage 2:"),
                       ("void TopK(hipStream_t", "bool IndexerTopKDecodeFiltered("),
                       ("void SelectTop12(", "/// SelectRest from"),
                       ("const bool ok = (key < n_kv) && (t_local < rows)", "/// Stage 3:")):
        assert cut(base, start, end) == cut(kernel, start, end)
    for symbol in ("hipStreamSynchronize(", "hipMemcpyAsync(", "hipMalloc(", "hipEventRecord("):
        assert base.count(symbol) == kernel.count(symbol)
    for bad in (base.replace("float total[4]", "float totals[4]"), kernel):
        try:
            app.index.transform(path, bad)
        except ValueError:
            continue
        raise AssertionError("source drift accepted")
    code = harness(engine, kernel, common)
    with tempfile.TemporaryDirectory() as tmp:
        cpp, exe = Path(tmp) / "index.cpp", Path(tmp) / "index"
        cpp.write_text(code)
        subprocess.run(["g++", "-std=c++20", "-O1", "-fno-strict-aliasing", "-fsanitize=undefined",
                        "-fno-sanitize-recover=all", str(cpp), "-o", str(exe)], check=True)
        for arg in ("ok", "prefix", "tile", "candidate"):
            result = subprocess.run([str(exe), arg], capture_output=True, text=True, cwd=tmp, timeout=30)
            if arg != "ok":
                assert result.returncode and "Assertion" in result.stderr, result.stderr
                continue
            assert not result.returncode, result.stderr
            trace = re.findall(r"event=nano_index79 mode=(\w+) tile=(\d) rows=(\d) stage=submitted", result.stderr)
            assert trace == [("dense", "2", "1"), ("dense", "4", "3"), ("filtered", "4", "3"),
                             ("dense", "8", "5"), ("filtered", "8", "5")], trace
    print("G79 indexer CPU dispatch, query packing, masks, prefix, candidate iteration and three mutations PASS")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
