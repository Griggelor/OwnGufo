// Host-only candidate replacing PickNear in GuidedPredict / GuidedSelect.
// Only the unperturbed greedy rank has a prefix knowable without Gumbel.
// Resolve the first rank without sorting. On denial continue in original
// order, retaining duplicates. An AllowsToken exception is never retried.
std::optional<std::int32_t> PickNear84(
    const Guided& g, const hipk::NearRow& row, float window, std::uint32_t pos,
    const sampling::SamplerState& state, CoupledPicker::GuidedStats& stats) {
  if (g.coupled || row.count < 1 || row.count > hipk::kNearCap)
    return PickNear(g, row, window, pos, state, stats);
  CheckFinite(row);
  const auto n = static_cast<std::size_t>(row.count);
  // Scored breaks ties by id, unlike draft TopRowMapSmall. Do not rely on
  // a unique maximum or on the order in which the device listed candidates.
  std::size_t best = 0;
  Scored first{row.values[0], row.ids[0]};
  for (std::size_t i = 0; i < n; ++i) {
    if (!std::isfinite(row.values[i]))
      return PickNear(g, row, window, pos, state, stats);
    const Scored candidate{row.values[i], row.ids[i]};
    if (candidate < first) {
      first = candidate;
      best = i;
    }
  }
  const auto ask = [&](std::int32_t id) {
    ++stats.queries;
    return state.AllowsToken(static_cast<sampling::TokenId>(id));
  };
  if (ask(row.ids[best]))
    return row.ids[best];
  if (n == 1)
    return std::nullopt;
  // A second maximum scan avoids sorting when only rank one is refused.
  // Skip one position, never all occurrences of its ID.
  std::size_t second = best ? 0 : 1;
  Scored runner{row.values[second], row.ids[second]};
  for (std::size_t i = 0; i < n; ++i) {
    const Scored candidate{row.values[i], row.ids[i]};
    if (i != best && candidate < runner) {
      runner = candidate;
      second = i;
    }
  }
  if (ask(row.ids[second]))
    return row.ids[second];
  if (n == 2)
    return std::nullopt;
  std::array<Scored, 16> small;
  std::vector<Scored> large;
  if (n > small.size())
    large.resize(n);
  auto* order = n <= small.size() ? small.data() : large.data();
  std::size_t stored = 0;
  for (std::size_t i = 0; i < n; ++i)
    if (i != best && i != second)
      order[stored++] = {row.values[i], row.ids[i]};
  std::sort(order, order + stored);
  for (std::size_t i = 0; i < stored; ++i)
    if (ask(order[i].id))
      return order[i].id;
  return std::nullopt;
}
