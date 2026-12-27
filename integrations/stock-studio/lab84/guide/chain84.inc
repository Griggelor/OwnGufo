// Snapshot taken AFTER the current token has been accepted. An optional
// span distinguishes unknown from a known, possibly empty, exact stop set.
struct Plan84 {
  bool enabled = false;
  std::optional<unsigned> forced, opener;
  std::span<const unsigned> stops{};
  unsigned vocab = 0;

  static Plan84 prepare(const GuidedDrafting& guide,
                        std::optional<std::span<const unsigned>> exact) {
    const auto& state = guide.state;
    const auto& config = state.config();
    const auto& budget = config.reasoning_budget;
    if (!exact || state.HasConstraint() || !budget || budget->tokens ||
        budget->forced.size() != 1 || guide.rule.coupled || config.logprobs ||
        config.temperature != 0.0F || config.penalties_enabled())
      return {};
    return {true, state.ForcedToken(), budget->opener, *exact, guide.rule.vocab};
  }

  // First group only. Stateful stop callbacks and grammar are ineligible.
  // Never query or mutate the live sampler in the simulated device loop.
  int group(auto& engine, int token, int step, int limit) const {
    int reach = 1;
    for (int i = step;; ++i) {
      auto& row = engine.slots.at(i);
      row = engine.head(token, i);
      ++engine.computed;
      if (!enabled || step || i >= 2 || i + 2 >= limit)
        break;
      // No constraint, no forced ID: all valid candidates are allowed.
      // Filtering or a potential change of phase invalidates lookahead.
      mtp83::Row r{};
      for (int k = 0; k < 8; ++k) {
        if (row.ids[k] < 0 || static_cast<unsigned>(row.ids[k]) >= vocab)
          return engine.computed;
        r.ids[k] = row.ids[k];
        r.scores[k] = row.logits[k];
      }
      if (!mtp83::valid(r))
        break;
      const bool close = !i && forced.has_value();
      const unsigned next = close ? *forced : static_cast<unsigned>(r.ids[0]);
      if (next >= vocab || std::ranges::find(stops, next) != stops.end())
        break;
      // The first forced close has exact probabilities (1,0) and consumes
      // the sole forced token. Reuse a conservative first-step bound.
      reach *= close ? 82 : mtp83::floor_pct(r, i != 0);
      if (reach < (i ? 4000 : 45) || opener == next)
        break;
      token = static_cast<int>(next);
    }
    return engine.computed;
  }
};
