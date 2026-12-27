"""G79 Nano overlay on the G73 sources. Keep TopK and WMMA order intact."""

ENGINE = "src/models/nemochonk_nano/nemochonk_engine.cpp"
KERNEL = "src/models/nemochonk_nano/hip/nemochonk_kernels.hip"


def change(src, old, new, n=1):
    if src.count(old) != n:
        raise ValueError(f"G79 indexer source drift: {old[:70]}")
    return src.replace(old, new)


def prefill(src):
    src = change(src, "  std::size_t saved_bytes{}, dense_rows{}",
                 "  std::size_t identity_rows{};\n  std::size_t saved_bytes{}, dense_rows{}")
    src = change(src, "    sc.dense_rows = sc.filtered_rows = sc.fallback_rows = 0;",
                 "    sc.identity_rows = sc.dense_rows = sc.filtered_rows = sc.fallback_rows = 0;")
    src = change(src, """        if (sc.prefill)
          hipk::IndexerScoresMma(st, iq, sc.iw + r0 * C::kIdxHeads, w_scale,
                                 m.idx, kv, p0 + r0, nr, sc.score,
                                 static_cast<int>(ld));
        else""", """        if (sc.prefill) {
          // TopKSmallRow and TopKKernel write [0,n) without reading
          // scores for n <= k. Leave their row numbers and pointers intact.
          const int start = p0 + r0;
          const int skip = ::gufo::hip::strict68::Enabled()
                               ? std::clamp(static_cast<int>(C::kIdxTopK) - start, 0, nr)
                               : 0;
          sc.identity_rows += static_cast<std::size_t>(skip);
          if (skip < nr)
            hipk::IndexerScoresMma(
                st, iq + skip * C::kIdxDim * C::kIdxHeads,
                sc.iw + (r0 + skip) * C::kIdxHeads, w_scale, m.idx, kv,
                start + skip, nr - skip,
                sc.score + static_cast<std::size_t>(skip) * ld,
                static_cast<int>(ld));
        } else""")
    src = change(src, r'capacity_rows=%d stage=submitted\n',
                 r'capacity_rows=%d stage=submitted identity_rows=%zu\n')
    return change(src, "sc.fallback_rows, sc.saved_bytes, sc.rows);",
                  "sc.fallback_rows, sc.saved_bytes, sc.rows,\n                 sc.identity_rows);")


def specialize(src, begin, end, filtered=False):
    """Narrow the staged rows and the output loop, never the dot product."""
    a = src.index(begin)
    b = src.index(end, a)
    body = src[a:b]
    for old, new, n in (
        ("qs[8]", "qs[kRows79]", 1), ("ws[8]", "ws[kRows79]", 1),
        ("i < 8 * (kIdxHeads", "i < kRows79 * (kIdxHeads", 1),
        ("tid < 8 * kIdxHeads", "tid < kRows79 * kIdxHeads", 1),
        ("qs[ln & 7]", "qs[ln & (kRows79 - 1)]", 1),
        ("float total[4]", "float total[kRows79 / 2]", 1),
        ("e < 4;", "e < kRows79 / 2;", 3 if filtered else 2),
    ):
        body = change(body, old, new, n)
    if filtered:
        for name in ("lbs", "lbf", "lds_cnt"):
            body = change(body, name + "[8]", name + "[kRows79]")
        body = change(body, "if (tid < 8)", "if (tid < kRows79)")
    else:
        body = change(body, "bx * 8;", "bx * kRows79;")
        body = change(body, "min(t0 + 7,", "min(t0 + kRows79 - 1,")
    return src[:a] + "template<int kRows79>\n" + body + src[b:]


TRACE = r'''// One record per direct kernel shape per process, after submission.
// No event, host copy or wait. Completion belongs to the enclosing pass.
template<bool kFiltered, int kTile>
static void TraceIndex79(int rows) {
  if (rows > 8 || !::gufo::hip::strict68::Enabled())
    return;
  static const int once = std::fprintf(
      stderr, "event=nano_index79 mode=%s tile=%d rows=%d stage=submitted\n",
      kFiltered ? "filtered" : "dense", kTile, rows);
  (void)once;
}

'''


def kernels(src):
    src = specialize(src, "__device__ __forceinline__ void IndexerScoreDecodeBlock(",
                     "__global__ __launch_bounds__(256, 4) void IndexerScoreDecodeMmaKernel(")
    src = change(src, "__global__ __launch_bounds__(256, 4) void IndexerScoreDecodeMmaKernel(",
                 "template<int kRows79>\n__global__ __launch_bounds__(256, 4) void IndexerScoreDecodeMmaKernel(")
    src = change(src, "  IndexerScoreDecodeBlock(static_cast<int>(blockIdx.x),",
                 "  IndexerScoreDecodeBlock<kRows79>(static_cast<int>(blockIdx.x),")
    src = change(src, "  IndexerScoreDecodeBlock(0,", "  IndexerScoreDecodeBlock<8>(0,")
    src = specialize(src, "__global__ __launch_bounds__(256, 4) void IndexerScoreDecodeMmaFilterKernel(",
                     "/// Stage 3: exact Top-2048", True)
    src = change(src, "void IndexerScores(hipStream_t s,", TRACE + "void IndexerScores(hipStream_t s,")
    dense = """  IndexerScoreDecodeMmaKernel<<<
      dim3(Blocks(rows, 8), Blocks(n_kv, kIdxTileKeys)), 256, 0, s>>>(
      q, w, w_scale, keys, n_kv, pos0, rows, score, ld, tree_mode);"""
    filtered = """  IndexerScoreDecodeMmaFilterKernel<<<dim3(1, kDecodeFilterSplits), 256, 0,
                                      s>>>(q, w, w_scale, keys, n_kv, pos0,
                                           rows, lb, cand, per_split,
                                           split_count, overflow, tree_mode);"""
    for launch, mode, tiles in ((dense, "false", (2, 4, 8)), (filtered, "true", (4, 8))):
        branches = []
        for tile in tiles:
            # One WMMA with the same 16x16x16 geometry. Only unused A rows
            # are different. Each half-wave consumes one row of a pair.
            code = launch.replace("<<<", f"<{tile}><<<").replace("Blocks(rows, 8)", f"Blocks(rows, {tile})")
            cond = f"if (rows <= {tile} && ::gufo::hip::strict68::Enabled()) " if tile != 8 else ""
            branches.append(cond + "{\n" + "\n".join("  " + line for line in code.splitlines())
                            + f"\n    TraceIndex79<{mode}, {tile}>(rows);\n  }}")
        src = change(src, launch, "  " + " else ".join(branches))
    # For long lists the very first for_each() overwrites the initial
    # register batch before any consumer can read it. For short lists
    # every pass reuses the initial batch, so retain that load.
    return change(src, """  load(0);
  const auto for_each = [&](auto&& f) {
    for (int base = 0; base < total_n; base += kBatch * kTopKThreads) {""",
                  """  if (total_n <= kBatch * kTopKThreads)
    load(0);
  const auto for_each = [&](auto&& f) {
    for (int base = 0; base < total_n; base += kBatch * kTopKThreads) {""")


def transform(name, src):
    if name == ENGINE:
        return prefill(src)
    if name == KERNEL:
        return kernels(src)
    return src
