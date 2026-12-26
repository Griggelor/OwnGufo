// The last token is still pending. Search the immutable history in place,
// as though it had already been appended. Only materialize the result.
std::vector<sampling::TokenId> LookupDrafts(
    std::span<const std::int32_t> history, sampling::TokenId current,
    std::size_t depth, std::size_t long_depth) {
  const std::size_t n = history.size() + 1;
  if (depth == 0 || depth > history.size() ||
      history.size() - depth < kLookupMinMatch)
    return {};
  const std::size_t lo = n > kLookupWindow ? n - kLookupWindow : 0;
  std::size_t best_len = 0, best_end = 0;
  for (std::size_t i = n - depth; i >= lo + kLookupMinMatch; --i) {
    if (static_cast<sampling::TokenId>(history[i - 1]) != current)
      continue;
    std::size_t len = 1;
    const auto limit = std::min(kLookupMaxMatch, i - lo);
    while (len < limit && history[i - 1 - len] == history[n - 1 - len])
      ++len;
    if (len >= kLookupMinMatch && len > best_len) {
      best_len = len;
      best_end = i;
      if (len == kLookupMaxMatch)
        break;
    }
  }
  if (!best_len)
    return {};
  const auto take =
      std::min(best_len >= kLookupLong ? long_depth : depth, n - best_end);
  std::vector<sampling::TokenId> out;
  out.reserve(take);
  for (std::size_t i = best_end; i < best_end + take; ++i)
    out.push_back(i == history.size() ? current
                                      : static_cast<sampling::TokenId>(history[i]));
  return out;
}
