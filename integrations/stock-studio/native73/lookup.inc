// Treat current as the pending last token. Build a disposable 16-bit index
// per block from the live history. No state survives a rollback or slot reuse.
std::vector<sampling::TokenId> LookupDrafts(
    std::span<const std::int32_t> history, sampling::TokenId current,
    std::size_t depth, std::size_t long_depth, bool* expansion = nullptr) {
  if (expansion) *expansion = false;
  const std::size_t n = history.size() + 1;
  if (depth == 0 || depth > history.size() ||
      history.size() - depth < kLookupMinMatch)
    return {};
  const std::size_t lo = n > kLookupWindow ? n - kLookupWindow : 0;
  const std::size_t first = lo + kLookupMinMatch;
  std::size_t best_len = 0, best_end = 0;
  // Candidate ends are exclusive. Verify newest first so ties never replace.
  const auto consider = [&](std::size_t end) {
    std::size_t len = 1;
    const auto limit = std::min(kLookupMaxMatch, end - lo);
    while (len < limit && history[end - 1 - len] == history[n - 1 - len])
      ++len;
    if (len >= kLookupMinMatch && len > best_len) {
      best_len = len;
      best_end = end;
    }
  };
  std::size_t end = n - depth;
#if defined(__SSE2__) || defined(_M_X64)
  // A full-length repetition at the newest end needs no block setup.
  if (end >= lo + kLookupMaxMatch &&
      static_cast<sampling::TokenId>(history[end - 1]) == current &&
      std::equal(history.data() + end - kLookupMaxMatch, history.data() + end - 1,
                 history.data() + n - kLookupMaxMatch)) {
    best_end = end;
    best_len = kLookupMaxMatch;
  }
  const auto mask16 = [](const std::int32_t* p, __m128i key) {
    const auto eq = [key](const std::int32_t* q) {
      return _mm_cmpeq_epi32(_mm_loadu_si128(reinterpret_cast<const __m128i*>(q)), key);
    };
    const auto low = _mm_packs_epi32(eq(p), eq(p + 4));
    const auto high = _mm_packs_epi32(eq(p + 8), eq(p + 12));
    return static_cast<unsigned>(_mm_movemask_epi8(_mm_packs_epi16(low, high)));
  };
  const auto tail = _mm_set1_epi32(std::bit_cast<std::int32_t>(current));
  const auto head = _mm_set1_epi32(history[n - kLookupMinMatch]);
  // Bits 0..15 represent ends [end-15,end]. Both comparisons are necessary
  // for any match, including overlapping matches that draft current itself.
  while (end >= first + 15 && best_len < kLookupMaxMatch) {
    unsigned hits = mask16(history.data() + end - 16, tail);
    if (hits)
      hits &= mask16(history.data() + end - 15 - kLookupMinMatch, head);
    while (hits && best_len < kLookupMaxMatch) {
      const auto bit = std::bit_width(hits) - 1u;
      consider(end - 15 + bit);
      hits ^= 1u << bit;
    }
    end -= 16;
  }
#endif
  for (; end >= first && best_len < kLookupMaxMatch; --end) {
    if (static_cast<sampling::TokenId>(history[end - 1]) == current)
      consider(end);
  }
  if (!best_len)
    return {};
  const auto take =
      std::min((best_len >= kLookupLong || expansion) ? long_depth : depth, n - best_end);
  if (expansion) *expansion = best_len < kLookupLong && take > depth;
  std::vector<sampling::TokenId> out;
  out.reserve(take);
  for (std::size_t i = best_end; i < best_end + take; ++i)
    out.push_back(i == history.size() ? current
                                      : static_cast<sampling::TokenId>(history[i]));
  return out;
}
