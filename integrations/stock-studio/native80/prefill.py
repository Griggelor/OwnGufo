"""Group Nano prefill decisions and make Top-K failure detection row-local."""

BASE = "src/models/nemochonk_nano/"
ENGINE = BASE + "nemochonk_engine.cpp"
HEADER = BASE + "hip/nemochonk_kernels.hpp"
KERNEL = BASE + "hip/nemochonk_kernels.hip"


def once(src, old, new):
    if src.count(old) != 1:
        raise ValueError(f"G80 filter source drift: {old[:70]}")
    return src.replace(old, new)


CONTRACT = """// Slots at the tail of the existing 64 KiB header, outside both the
// thresholds and all 512 x 16 split counts. A deferred caller must copy
// the submitted slots and check them before consuming sel/count or reusing
// scratch for anything except another deferred group on the same stream.
inline constexpr int kFilterSlots80 = 128;
inline constexpr int kFilterStart80 = 16384 - kFilterSlots80;
struct FilterSlot80 {
  int index;
  hipError_t error{hipSuccess};
};

"""

STATS = """  struct Filter80 {
    bool enabled{};
    std::size_t groups{}, submitted{}, checks{}, overflows{}, rejected{};
  } filter80;
  // Engine-owned destination also survives a failing HIP wait.
  std::uint32_t overflow80[hipk::kFilterSlots80]{};
"""

LOOP = """      auto& f = sc.filter80;
      const bool strict80 = ::gufo::hip::strict68::Enabled();
      const int width80 = f.enabled ? hipk::kFilterSlots80 : 1;
      for (int base = 0; base < rows; base += width80 * fchunk) {
        const int end = std::min(rows, base + width80 * fchunk);
        int slots[hipk::kFilterSlots80];
        int used = 0;
        for (int r0 = base; r0 < end; r0 += fchunk) {
          const int nr = std::min(fchunk, end - r0);
          const int kv = p0 + r0 + nr;
          const float* iq =
              sc.iq + static_cast<std::size_t>(r0) * C::kIdxDim * C::kIdxHeads;
          ++f.groups;
          hipk::FilterSlot80 task{used};
          const bool ok = hipk::IndexerTopKFiltered(
              st, iq, sc.iw + r0 * C::kIdxHeads, w_scale, m.idx, kv, p0 + r0,
              nr, C::kIdxTopK, sc.score, sc.score_floats,
              sc.sel + static_cast<std::size_t>(r0) * C::kIdxTopK,
              sc.count + r0, strict80 ? &task : nullptr);
          if (task.error != hipSuccess) {
            const auto drain = hipStreamSynchronize(st);
            Check(drain, "Nano filter drain");
            Check(task.error, "Nano filter launch");
          }
          // Compact accepted groups only. A capacity rejection writes no slot.
          slots[(r0 - base) / fchunk] = ok ? used++ : -1;
        }
        if (strict80 && used > 0) {
          // No throwing code between submission and drain. Never convert a
          // device error to a numerical overflow and silently retry dense.
          const auto copy = hipMemcpyAsync(
              sc.overflow80, sc.score + hipk::kFilterStart80,
              sizeof(sc.overflow80[0]) * used, hipMemcpyDeviceToHost, st);
          const auto wait = hipStreamSynchronize(st);
          Check(copy, "Nano filter flags");
          Check(wait, "Nano filter wait");
          ++f.checks;
          f.submitted += static_cast<std::size_t>(used);
        }
        // Output rows are disjoint. Only now may dense reuse the entire
        // scratch, including the header. Preserve original group boundaries.
        for (int r0 = base; r0 < end; r0 += fchunk) {
          const int nr = std::min(fchunk, end - r0);
          const int slot = slots[(r0 - base) / fchunk];
          if (slot < 0 || (strict80 && sc.overflow80[slot] != 0u)) {
            if (slot < 0)
              ++f.rejected;
            else
              ++f.overflows;
            sc.fallback_rows += static_cast<std::size_t>(nr);
            run_dense(r0, r0 + nr);
          } else {
            sc.filtered_rows += static_cast<std::size_t>(nr);
          }
        }
      }
"""


def engine(src):
    marker = "  std::size_t identity_rows{};"
    src = once(src, marker, STATS + marker)
    marker = "  if (sc.prefill)\n    sc.identity_rows = sc.dense_rows = sc.filtered_rows = sc.fallback_rows = 0;"
    src = once(src, marker, """  if (sc.prefill) {
    sc.identity_rows = sc.dense_rows = sc.filtered_rows = sc.fallback_rows = 0;
    sc.filter80 = {};
    if (::gufo::hip::strict68::Enabled()) {
      const char* mode = std::getenv("OWNGUFO_PREFILL80");
      sc.filter80.enabled = !mode || std::strcmp(mode, "0") != 0;
    }
  }""")
    start = src.index("      for (int r0 = 0; r0 < rows; r0 += fchunk) {")
    stop = src.index("    } else if (!sc.prefill && FilterDecode", start)
    src = once(src, src[start:stop], LOOP)
    marker = "                 sc.identity_rows);"
    return once(src, marker, marker + r"""
  if (sc.prefill && ::gufo::hip::strict68::Enabled()) {
    const auto& f = sc.filter80;
    std::fprintf(stderr,
                 "event=nano_filter80 rows=%d enabled=%d groups=%zu "
                 "submitted=%zu checks=%zu overflows=%zu rejected=%zu stage=checked\n",
                 rows, f.enabled ? 1 : 0, f.groups, f.submitted, f.checks,
                 f.overflows, f.rejected);
  }""")


def candidates(src):
    # Stage 2 already counts ALL candidates, even when the stores are
    # truncated. Stage 3 reads those immutable counts after stream ordering.
    # Never branch around a block barrier on another block's mutable flag.
    store = "\n                else\n                  *overflow = 1u;"
    if src.count(store) != 2:
        raise ValueError("G80 candidate store drift")
    src = src.replace(store, "")
    for ending in (") {", ", int tree_mode) {"):
        marker = "std::uint32_t* __restrict__ overflow" + ending
        src = once(src, marker, marker + "\n  (void)overflow;  // Stage 3 checks the full split counts.")
    src = once(src, "  if (*overflow != 0u || longest > per_split",
               "  // All waves decide from this row alone. Only publish failures.\n"
               "  if (longest > per_split")
    src = once(src, "      *overflow = 1u;", "      atomicOr(overflow, 1u);")
    # A truncated 20-bit bound can decode to NaN (even for -infinity).
    # Allow unordered values through the coarse gate. The exact OrderedKey
    # test below remains authoritative for every candidate.
    for total, offset in (("total0", ""), ("total1", "16 + "), ("total", "")):
        expr = total + "[e] >= lbf[" + offset + "2 * e + hi]"
        src = once(src, expr, "!(" + expr.replace(">=", "<") + ")")
    return src


def transform(name, src):
    if name == ENGINE:
        return engine(src)
    if name not in (HEADER, KERNEL):
        return src
    if name == KERNEL:
        src = candidates(src)
    start = src.index("bool IndexerTopKFiltered(")
    stop = src.index("bool IndexerTopKDecodeFiltered(", start)
    old = src[start:stop]
    part = once(old, "std::int32_t* count)", "std::int32_t* count, FilterSlot80* task80" +
                (" = nullptr" if name == HEADER else "") + ")")
    if name == HEADER:
        marker = "/// Exact sampled-threshold filtered IndexerScoresMma"
        src = once(src, marker, CONTRACT + marker)
        part = """/// With task80 true means submitted only. Check task80->error first. The caller must
/// recompute this group densely on a nonzero device flag.
""" + part
    else:
        part = once(part, "  auto* overflow = hdr + 16383;", """  static_assert(sizeof(float) == sizeof(std::uint32_t));
  static_assert(1024 + 512 * kFilterSplits <= kFilterStart80);
  static_assert(kFilterStart80 + kFilterSlots80 == kHdr);
  const int slot80 = task80 ? task80->index : -1;
  if (task80 && (slot80 < 0 || slot80 >= kFilterSlots80 || rows > 512))
    return false;
  auto* overflow = hdr + (slot80 < 0 ? 16383 : kFilterStart80 + slot80);""")
        # A later successful launch may hide an earlier submission failure.
        for anchor in ("sample_scores, sample);", "k, lb, split_count, overflow);",
                       "per_split, split_count,\n      overflow);",
                       "overflow, k, n_kv, sel, count);"):
            part = once(part, anchor, anchor + """
  if (task80 && (task80->error = hipPeekAtLastError()) != hipSuccess)
    return false;""")
        part = once(part, "  std::uint32_t h_ov = 0u;", """  if (slot80 >= 0)
    return true;
  std::uint32_t h_ov = 0u;""")
    return once(src, old, part)
