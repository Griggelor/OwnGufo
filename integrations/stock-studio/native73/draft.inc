// Per slot. The verifier retains the final say for every proposed token.
// Two complete hits can buy a wider short match in unmodified greedy mode.
// An interruption, a miss or a partial acceptance cancels the credit.
struct NanoFeedback73 {
  enum class Source { Tree, Mtp, Lookup, Guided };
  Source source = Source::Tree;
  bool eligible = false;
  bool expanded = false;
  unsigned streak = 0;
  using Clock = std::chrono::steady_clock;
  Clock::time_point start{};
  static bool Measure() {
    static const bool active = [] {
      const auto* v = std::getenv("OWNGUFO_TRACE73");
      return v && std::string_view(v) == "1";
    }();
    return active;
  }
  void Start(bool greedy) {
    source = Source::Tree;
    eligible = greedy;
    expanded = false;
    if (!greedy) streak = 0;
    if (Measure()) start = Clock::now();
  }
  bool* Expansion() {
    return eligible && streak >= 2 ? &expanded : nullptr;
  }
  void Finish(std::size_t proposed, std::size_t accepted) {
    if (eligible && source == Source::Lookup && proposed >= 3 && accepted == proposed) {
      if (streak < 2) ++streak;
    } else {
      streak = 0;
    }
    eligible = false;
    if (proposed && Measure()) {
      const auto us = std::chrono::duration_cast<std::chrono::microseconds>(
          Clock::now() - start).count();
      const char* label = source == Source::Tree ? "tree" : source == Source::Mtp ? "mtp" :
                          source == Source::Lookup ? "lookup" : "guided";
      std::fprintf(stderr, "event=nano_drafts source=%s proposed=%zu accepted=%zu us=%lld expanded=%d\n",
                   label, proposed, accepted, static_cast<long long>(us), int(expanded));
    }
  }
};
