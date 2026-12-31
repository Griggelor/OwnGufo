// One locked, sampled, single-lane step. No sampler, target list or history
// reference survives the callback. Proposal probabilities are the original
// doubles, not the float copy supplied to the rejection verifier.
struct Mtp88 {
  using Id = std::uint32_t;
  using Clock = std::chrono::steady_clock;
  enum Mode { Off, Observe, Worth, Next1, Next2, Next3 };
  static constexpr const char* names[] = {"off","observe","worth","next1","next2","next3"};
  static Mode Requested() {
    static const Mode value = [] {
      const auto* v = std::getenv("OWNGUFO_MTP88");
      if (v)
        for (Mode m : {Observe, Worth, Next1, Next2, Next3})
          if (std::string_view(v) == names[m]) return m;
      return Off;
    }();
    return value;
  }
  template<class Config>
  static bool Eligible(const Config& c) {
    return c.top_k == 0 && c.top_p == 1 && c.min_keep <= 1 &&
           !c.constraint && !c.reasoning_budget && !c.logprobs &&
           c.repeat_penalty == 1 && c.frequency_penalty == 0 &&
           c.presence_penalty >= 0 && c.temperature > 0 && c.min_p > 0;
  }
  static constexpr std::size_t K = 32;
  struct Row {
    std::array<Id,K> ids{};
    std::array<float,K> logits{};
    std::array<double,K> q{};
    Id picked{};
    const char* choice = "invalid";
    const char* target = "unreached";
    bool original = false, valid = false;
    int estimate = -1, reach = -1, overlap = -1, adjusted = -1, mass = -1;
    int generated = -1, repeated = -1, prompt_best = -1, changed = -1;
  };
  Mode mode;
  bool trace;
  int limit;
  const char* stop;
  int calls = 0, draws = 0, attempts = 0;
  float reach = 1;
  long long observer_ns = 0;
  std::array<Row,7> rows{};
  Mtp88(Mode m, bool profile, int depth, const char* end)
      : mode(m), trace(profile), limit(depth), stop(end) {
    // One evidence line even for the unprofiled comparison. The only other
    // possible effective mode in a process is the observation-only fallback.
    static const auto announce = [](Mode active, bool enabled) {
      return std::fprintf(stderr, "event=nano_mode88 mtp=%s trace=%d\n",
                          names[active], int(enabled));
    };
    if (m == Observe) {
      [[maybe_unused]] static const int observed = announce(m, profile);
    } else {
      [[maybe_unused]] static const int experiment = announce(m, profile);
    }
  }
  struct Timer {
    Mtp88& owner;
    Clock::time_point begin = owner.trace ? Clock::now() : Clock::time_point{};
    ~Timer() {
      if (owner.trace) owner.observer_ns += std::chrono::duration_cast<std::chrono::nanoseconds>(
          Clock::now() - begin).count();
    }
  };
  static int Scale(double x) {
    return x >= 0 && x <= 1.00000001 ? int(std::min(x, 1.0)*1000000+0.5) : -1;
  }
  // The caller supplies only an open lane. Never reopen after Stop.
  bool Next(bool original) {
    ++attempts;
    if (draws >= limit) return false;
    if (mode >= Next1) {
      if (draws >= int(mode)-int(Next1)+1) {
        stop = "fixed";
        return false;
      }
    } else if (!original) {
      stop = "next";
      return false;
    }
    rows[std::size_t(draws)].original = original;
    return true;
  }
  template<class Proposal, class Sampler>
  bool Offer(const Proposal* q, const std::int32_t* ids, const float* values,
             float p, bool worth, bool legacy, const Sampler& sampler,
             std::span<const std::int32_t> history, bool known) {
    Timer timer{*this};
    auto& r = rows[std::size_t(calls++)];
    // Blind timing runs need neither diagnostics nor a saved distribution.
    if (!trace && (mode != Worth || worth || legacy || !draws)) return false;
    r.reach = Scale(reach);
    if (!q) {
      stop = "invalid";
      return false;
    }
    r.estimate = Scale(p);
    r.q = q->p;
    double sum = 0;
    bool valid = r.estimate >= 0;
    for (std::size_t j=0; j<K; ++j) {
      r.ids[j] = static_cast<Id>(ids[j]);
      r.logits[j] = values[j];
      sum += r.q[j];
      if (ids[j] < 0 || !std::isfinite(values[j]) || !(r.q[j] >= 0 && r.q[j] <= 1) ||
          (j && (values[j] > values[j-1] || (r.q[j] > 0 && r.q[j-1] == 0))))
        valid = false;
      for (std::size_t k=0; k<j; ++k)
        if (ids[j] == ids[k]) valid = false;
    }
    r.valid = valid && std::abs(sum-1) <= 1e-8;
    if (trace && known && r.valid && sampler.config().presence_penalty > 0) {
      const auto penalties = sampler.penalties();
      const auto it = std::lower_bound(penalties.begin(), penalties.end(), r.ids[0],
          [](const auto& a, Id id) { return a.token < id; });
      const bool seen = it != penalties.end() && it->token == r.ids[0] && it->generated_count;
      bool earlier = false;
      for (int i=0; i<draws; ++i) earlier |= rows[std::size_t(i)].picked == r.ids[0];
      r.prompt_best = int(!seen && !earlier &&
          std::find(history.begin(), history.end(), ids[0]) != history.end());
    }
    const bool retain = mode == Worth && !worth && !legacy && draws > 0 &&
                        draws < limit && r.valid && reach*p > 0.20F;
    r.choice = worth ? "draw" : legacy ? "legacy" : retain ? "retain" : "discard";
    if (!worth && !legacy && !retain) stop = "worth";
    return retain;
  }
  void Draw(Id id, float p) {
    rows[std::size_t(draws++)].picked = id;
    reach *= p;
  }
  template<class Dist>
  static bool Normal(const Dist& dist) {
    double sum = 0;
    for (const auto& entry : dist.entries()) {
      if (!(entry.value >= 0 && entry.value <= 1)) return false;
      sum += entry.value;
    }
    return std::abs(sum-1) <= 1e-8;
  }
  // Called on the live post-accept history, before Sample or Uniform.
  template<class Target, class Sampler>
  void TargetRow(std::size_t d, const Target* t, const Sampler& sampler) {
    if (!trace || d >= std::size_t(calls)) return;
    Timer timer{*this};
    auto& r = rows[d];
    if (!t) { r.target = "full"; return; }
    if (!r.valid) { r.target = "invalid"; return; }
    if (!Normal(t->distribution)) { r.target = "badp"; return; }
    double base = 0, covered = 0;
    for (std::size_t j=0; j<K; ++j) {
      const double p = t->probability(r.ids[j]);
      covered += p;
      base += std::min(p, r.q[j]);
    }
    if (Scale(covered)<0 || Scale(base)<0) { r.target = "badp"; return; }
    r.overlap = Scale(base);
    r.mass = Scale(covered);
    r.target = "base";
    if (!Eligible(sampler.config())) return;
    // The compact overload applies the same penalties by global ID, then
    // temperature, filters and normalization. Returned tokens are LOCAL.
    const auto alt = sampler.Distribution(r.logits, r.ids);
    if (!Normal(alt)) { r.target = "badq"; return; }
    double adjusted = 0;
    r.generated = r.repeated = 0;
    const auto penalties = sampler.penalties();
    for (std::size_t j=0; j<K; ++j) {
      adjusted += std::min(t->probability(r.ids[j]), alt.probability(static_cast<Id>(j)));
      const auto it = std::lower_bound(penalties.begin(), penalties.end(), r.ids[j],
          [](const auto& a, Id id) { return a.token < id; });
      if (it != penalties.end() && it->token == r.ids[j] && it->generated_count)
        ++r.generated;
      for (std::size_t i=0; i<d; ++i)
        if (rows[i].picked == r.ids[j]) { ++r.repeated; break; }
    }
    r.changed = int(alt.best_token() != 0);
    r.adjusted = Scale(adjusted);
    r.target = "paired";
  }
  void Report(std::size_t proposed, std::size_t accepted,
              std::size_t emitted, bool eos, bool aborted = false) const {
    if (!trace) return;
    char data[1536] = "-";
    std::size_t used = 0;
    for (int i=0; i<calls; ++i) {
      const auto& r = rows[std::size_t(i)];
      const int n = std::snprintf(data+used, sizeof(data)-used,
          "%s%d,%s,%d,%d,%d,%s,%d,%d,%d,%d,%d,%d,%d",
          i ? "|" : "", int(r.original), r.choice, int(r.valid), r.estimate,
          r.reach, r.target, r.overlap, r.adjusted, r.mass, r.generated,
          r.repeated, r.prompt_best, r.changed);
      if (n <= 0 || std::size_t(n) >= sizeof(data)-used) return;
      used += std::size_t(n);
    }
    std::fprintf(stderr, "event=nano_mtp88 mode=%s stop=%s limit=%d attempts=%d "
        "calls=%d proposed=%zu accepted=%zu emitted=%zu eos=%d observer_ns=%lld rows=%s\n",
        names[mode], aborted ? "abort" : stop, limit, attempts, calls,
        proposed, accepted, emitted, int(eos), observer_ns, data);
  }
};

