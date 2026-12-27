// For finite binary32 values, rising unsigned keys give descending scores.
// Merge signed zero. The low word orders IDs as signed int32_t.
constexpr std::uint32_t kSign85 = 0x80000000u;
std::uint64_t Rank85(float score, std::int32_t id) {
  static_assert(std::numeric_limits<float>::is_iec559 && sizeof(float) == 4);
  const auto bits = std::bit_cast<std::uint32_t>(score == 0 ? 0.F : score);
  const auto rank = bits & kSign85 ? bits : bits ^ 0x7fffffffu;
  return (std::uint64_t{rank} << 32) | (std::uint32_t(id) ^ kSign85);
}

std::int32_t Id85(std::uint64_t key) {
  return std::bit_cast<std::int32_t>(std::uint32_t(key) ^ kSign85);
}

// Called only after two denials in uncoupled mode. Exclude positions,
// not keys. No allocation, no writes to the original (mapped) NearRow.
template <class Ask>
std::optional<std::int32_t> Tail85(const hipk::NearRow& row, std::size_t best,
                                   std::size_t second, Ask ask) {
  std::array<std::uint64_t, hipk::kNearCap> keys;
  auto* end = keys.data();
  for (std::size_t i = 0; i < std::size_t(row.count); ++i)
    if (i != best && i != second)
      *end++ = Rank85(row.values[i], row.ids[i]);
  const bool sorted = std::is_sorted(keys.data(), end);
  if (!sorted && row.count > 192) {
    // All bits above the highest difference agree. One distribution on
    // the next seven bits creates monotonically ordered, disjoint ranges.
    std::uint64_t diff = 0;
    for (auto* p = keys.data(); p != end; ++p)
      diff |= *p ^ keys[0];
    const int shift = std::max(0, 57 - std::countl_zero(diff));
    const auto bucket = [shift](std::uint64_t k) { return (k >> shift) & 127; };
    std::array<unsigned, 128> offsets{};
    for (auto* p = keys.data(); p != end; ++p)
      ++offsets[bucket(*p)];
    unsigned total = 0;
    for (auto& b : offsets) {
      const auto count = b;
      b = total;
      total += count;
    }
    std::array<std::uint64_t, hipk::kNearCap> scratch;
    for (auto* p = keys.data(); p != end; ++p)
      scratch[offsets[bucket(*p)]++] = *p;
    auto* begin = scratch.data();
    for (auto stop : offsets) {
      auto* limit = scratch.data() + stop;
      std::sort(begin, limit);
      for (; begin != limit; ++begin)
        if (ask(Id85(*begin)))
          return Id85(*begin);
    }
    return std::nullopt;
  }
  if (!sorted)
    std::sort(keys.data(), end);
  for (auto* p = keys.data(); p != end; ++p)
    if (ask(Id85(*p)))
      return Id85(*p);
  return std::nullopt;
}
