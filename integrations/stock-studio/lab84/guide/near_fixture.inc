  GuidedStats stats{};
  const hipk::NearRow* input = nullptr;
  GuidedStats& guided_stats() { return stats; }
  const hipk::NearRow* Near(int, const float*, int, unsigned, float) { return input; }
};
