    // Scoped to the runner's locked solo step. Evidence for possible future
    // device batching only. Never affects the draft or verification policy.
    bool top_ready81 = false, skip81 = false, lookup81 = false;
    bool greedy81 = false, guided81 = false;
    int reach81 = 1, saved81 = 0;
    static bool Fast81() {
      static const bool enabled = [] {
        const auto* v = std::getenv("OWNGUFO_BASE81");
        return !v || std::string_view(v) != "1";
      }();
      return enabled;
    }
    void Observe81(int step, const std::int32_t* ids, const float* x, int n) {
      if (!trace || step < 0 || step > 2 || n != 8) return;
      if (step == 0) greedy81 = true;
      if (!greedy81 || saved81 != (step ? step-1 : 0)) return;
      // The next actual call proves that the previous row was not a
      // stop token and that the planner requested it within the budget.
      if (step > 0) {
        if (reach81 < (step == 1 ? 45 : 4000)) return;
        ++saved81;
      }
      if (step == 2) return;
      for (int j = 0; j < n; ++j) {
        if (ids[j] < 0 || !std::isfinite(x[j]) || (j && x[j-1] < x[j])) {
          reach81 = 0;
          return;
        }
      }
      const float gap = x[0] - x[1];
      const int floor = gap >= 7 ? (step ? 75 : 82) :
                        x[0] - x[2] < 9 ? 0 :
                        gap >= 3 ? (step ? 73 : 80) :
                        gap >= 1.5F ? (step ? 55 : 64) : (step ? 35 : 45);
      reach81 *= floor;
    }
