  // Lab only. Pending token is NOT in history. Fold four groups to
  // skip 32 impossible ends at once, then refine only nonempty groups.
  static_assert(kLookupMinMatch == 8);
  if (best_len == Limit81) return {best_len, best_end};
  // Pick a different interior token when possible. A repeated tail
  // otherwise tells us little about the interior of a near-uniform run.
  std::size_t offset = 1;
  while (offset < 6 && static_cast<sampling::TokenId>(history[n - 1 - offset]) == current)
    ++offset;
  const auto tail = _mm256_set1_epi32(std::bit_cast<std::int32_t>(current));
  const auto pivot = _mm256_set1_epi32(history[n - 1 - offset]);
  const auto head = _mm256_set1_epi32(history[n - 8]);
  const auto load = [](const std::int32_t* q) {
    return _mm256_loadu_si256(reinterpret_cast<const __m256i*>(q));
  };
  const auto refine = [=](const std::int32_t* p, __m256i a) {
    const auto b = _mm256_cmpeq_epi32(load(p - offset), pivot);
    const auto c = _mm256_cmpeq_epi32(load(p - 7), head);
    const auto candidates = _mm256_and_si256(a, _mm256_and_si256(b, c));
    return static_cast<unsigned>(_mm256_movemask_ps(_mm256_castsi256_ps(candidates)));
  };
  // p - 7 >= history.data() + lo, last load ends at history[end - 1].
  while (end >= first + 31 && best_len < Limit81) {
    const auto* p = history.data() + end - 32;
    const auto a = _mm256_cmpeq_epi32(load(p), tail);
    const auto b = _mm256_cmpeq_epi32(load(p + 8), tail);
    const auto c = _mm256_cmpeq_epi32(load(p + 16), tail);
    const auto d = _mm256_cmpeq_epi32(load(p + 24), tail);
    const auto any = _mm256_or_si256(_mm256_or_si256(a, b), _mm256_or_si256(c, d));
    if (!_mm256_movemask_epi8(any)) {
      end -= 32;
      continue;
    }
    unsigned hits = refine(p, a) | (refine(p + 8, b) << 8) |
                    (refine(p + 16, c) << 16) | (refine(p + 24, d) << 24);
    while (hits && best_len < Limit81) {
      const auto bit = std::bit_width(hits) - 1u;
      consider(end - 31 + bit);
      hits ^= 1u << bit;
    }
    end -= 32;
  }
