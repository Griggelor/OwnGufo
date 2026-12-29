// MIT, Copyright (c) 2026 gufo contributors, see ../../../../LICENSE.
// gufo-org/gufo 4da5cd873eee8af0baa9ff267770fa9ea1119518. Verbatim excerpts.
// BEGIN table
struct Dflash2PolicyTable {
  /// One session's verification pass over 1..8 rows ([0] unused).
  std::array<double, 9> one;
  /// Passes of several sessions: `s` sessions of one row each ([s], s =
  /// 1..8; [0] unused), then each further row at up to 3, 4 and more
  /// sessions.
  std::array<double, 9> base;
  std::array<double, 3> slope;
  /// What a pass of several sessions adds each time its rows pass a multiple
  /// of eight, where its launches split.
  double step = 0;
  /// The drafter's pass over one session's block, and each further
  /// session's.
  double draft;
  double draft_per_session;
  /// P(accepted | the drafter's top probability) per calibration bin (tenths
  /// below 0.9, then up to 0.95, 0.98, 0.99, 0.998 and above), measured with
  /// every draft verified: greedy, and at the model's sampling defaults.
  std::array<double, 14> greedy_prior;
  std::array<double, 14> sampled_prior;
  /// A session's width maximises its long-run rate (ChooseDflash2WidthAtRate)
  /// rather than each cycle's emitted tokens per cost (ChooseDflash2Width).
  bool long_run_rate = false;
};
constexpr qwen4exp::Dflash2PolicyTable kDflash2Policy{
    .one = {0.0, 15.4, 17.3, 19.1, 20.8, 22.7, 24.5, 26.0, 28.1},
    .base = {0.0, 15.4, 19.3, 23.3, 26.9, 30.0, 32.7, 36.5, 40.2},
    .slope = {1.8, 1.6, 1.65},
    .step = 2.5,
    .draft = 1.6,
    .draft_per_session = 0.49,
    .greedy_prior = {0.10, 0.10, 0.17, 0.25, 0.36, 0.45, 0.53, 0.63, 0.72, 0.83,
                     0.91, 0.95, 0.97, 0.995},
    .sampled_prior = {0.14, 0.14, 0.21, 0.29, 0.37, 0.43, 0.49, 0.60, 0.69,
                      0.81, 0.89, 0.94, 0.97, 0.995},
    .long_run_rate = true,
};
// END table
// BEGIN policy
class Dflash2Calibration {
public:
  static constexpr std::size_t kBins = 14;
  /// The model's measured priors (Dflash2PolicyTable): greedy or sampled.
  /// Positions are binned by the drafter's probability of its best candidate
  /// (Dflash2::Request::top).
  Dflash2Calibration(const Dflash2PolicyTable& table, bool sampled)
      : Dflash2Calibration(sampled ? table.sampled_prior : table.greedy_prior) {
  }
  explicit Dflash2Calibration(const std::array<double, kBins>& prior) {
    for (std::size_t b = 0; b < kBins; ++b) {
      seen_[b] = kPriorWeight;
      hit_[b] = kPriorWeight * prior[b];
    }
  }
  [[nodiscard]] double Estimate(float p) const {
    const std::size_t b = Bin(p);
    return hit_[b] / seen_[b];
  }
  void Observe(float p, bool accepted) {
    const std::size_t b = Bin(p);
    seen_[b] += 1;
    hit_[b] += accepted ? 1 : 0;
    if (seen_[b] > kWindow) {  // forget slowly
      seen_[b] *= 0.5;
      hit_[b] *= 0.5;
    }
  }

private:
  static constexpr double kPriorWeight = 16, kWindow = 1024;
  static std::size_t Bin(float p) {
    if (p != p)  // NaN: the lowest bin
      p = 0.f;
    if (p < 0.9f)
      return static_cast<std::size_t>(std::clamp(p * 10.f, 0.f, 8.f));
    constexpr std::array<float, 4> edge{0.95f, 0.98f, 0.99f, 0.998f};
    std::size_t b = 9;
    for (const float e : edge)
      b += p >= e ? 1 : 0;
    return b;
  }
  std::array<double, kBins> seen_{}, hit_{};
};

class Dflash2Costs {
public:
  static constexpr int kMaxRows = 64;
  explicit Dflash2Costs(const Dflash2PolicyTable& table) : t_(&table) {}
  /// Without `stepped` the table's step is spread over the rows, for a search
  /// that ends at the first row that does not pay.
  [[nodiscard]] double Verify(int rows, std::uint32_t context = 0,
                              int sessions = 1, bool stepped = true) const {
    sessions = std::clamp(sessions, 1, 8);
    rows = std::max(rows, sessions);
    double ms;
    if (sessions == 1 && rows <= 8) {
      ms = t_->one[rows];  // one session: measured per width
    } else {
      // sessions x one row, then the per-row slope of a batch
      const double slope = t_->slope[sessions <= 3 ? 0 : sessions == 4 ? 1 : 2];
      ms = t_->base[sessions] + slope * (rows - sessions) +
           t_->step * (stepped ? (rows - 1) / 8 - (sessions - 1) / 8
                               : (rows - sessions) / 8.0);
    }
    const double k = std::min<double>(context, 262144) / 4096.0;
    ms += k * (0.1 * sessions + 0.02 * (rows - sessions));
    return ms;
  }
  [[nodiscard]] double Draft(int sessions) const {
    return t_->draft + t_->draft_per_session * (std::max(sessions, 1) - 1);
  }
  /// Whether a session's width maximises its long-run rate.
  [[nodiscard]] bool long_run_rate() const { return t_->long_run_rate; }

private:
  const Dflash2PolicyTable* t_;
};

/// The number of drafts (0 .. n) to verify after drafting n, given each
/// position's top-candidate probability: argmax over W of E[emitted] / cost,
/// with E = 1 + the survival of each prefix and cost = the drafting already
/// spent + Verify(W + 1). Without `lookahead` (sampled drafts) the first W
/// whose successor does not raise the rate ends the search, so draft W + 1
/// is kept or dropped by p[0..W] alone.
[[nodiscard]] inline int ChooseDflash2Width(const float* p, int n,
                                            const Dflash2Calibration& cal,
                                            const Dflash2Costs& costs,
                                            std::uint32_t context,
                                            double draft_ms, bool lookahead) {
  double survive = 1, expect = 1;
  int best = 0;
  double best_rate = 1 / (draft_ms + costs.Verify(1, context));
  for (int w = 1; w <= n; ++w) {
    survive *= cal.Estimate(p[w - 1]);
    expect += survive;
    const double rate = expect / (draft_ms + costs.Verify(w + 1, context));
    if (rate > best_rate) {
      best_rate = rate;
      best = w;
    } else if (!lookahead) {
      break;
    }
  }
  return best;
}

/// A running estimate of a session's long-run rate (emitted tokens per
/// modeled millisecond): an exponential average over its past cycles of their
/// emitted tokens over the cost table's price of the cycle. Never request
/// timings: a seeded sampled request replays the same widths.
class Dflash2Rate {
public:
  explicit Dflash2Rate(const Dflash2Costs& costs)
      : costs_(costs), rate_(2.0 / (costs.Draft(1) + costs.Verify(2))) {}
  [[nodiscard]] double rate() const { return rate_; }
  void Observe(std::uint32_t emitted, std::uint32_t verified,
               std::uint32_t context) {
    const double ms = costs_.Draft(1) +
                      costs_.Verify(1 + static_cast<int>(verified), context);
    rate_ += kAlpha * (static_cast<double>(emitted) / ms - rate_);
  }

private:
  static constexpr double kAlpha = 0.05;
  Dflash2Costs costs_;
  double rate_;
};

/// The number of drafts (0 .. n) to verify that maximises E[emitted] - rate x
/// cost, `rate` the session's long-run rate (Dflash2Rate): draft w pays when
/// the chance that it survives exceeds rate x its row's price. This
/// maximises the long-run rate (Dinkelbach's rule); ChooseDflash2Width's
/// per-cycle ratio verifies too much in weak cycles and too little in strong
/// ones. Without `lookahead` (sampled drafts) the first draft that does not
/// pay ends the search.
[[nodiscard]] inline int ChooseDflash2WidthAtRate(const float* p, int n,
                                                  const Dflash2Calibration& cal,
                                                  const Dflash2Costs& costs,
                                                  std::uint32_t context,
                                                  double rate, bool lookahead) {
  double survive = 1, gain = 0, best_gain = 0;
  int best = 0;
  for (int w = 1; w <= n; ++w) {
    survive *= cal.Estimate(p[w - 1]);
    gain += survive -
            rate * (costs.Verify(w + 1, context) - costs.Verify(w, context));
    if (gain > best_gain) {
      best_gain = gain;
      best = w;
    } else if (!lookahead) {
      break;
    }
  }
  return best;
}

/// A session's width when it verifies alone (or as a sampled session of a
/// batch): the model's rule (Dflash2Costs::long_run_rate).
[[nodiscard]] inline int ChooseDflash2SessionWidth(
    const float* p, int n, const Dflash2Calibration& cal,
    const Dflash2Costs& costs, const Dflash2Rate& rate, std::uint32_t context,
    bool lookahead) {
  return costs.long_run_rate()
             ? ChooseDflash2WidthAtRate(p, n, cal, costs, context, rate.rate(),
                                        lookahead)
             : ChooseDflash2Width(p, n, cal, costs, context, costs.Draft(1),
                                  lookahead);
}
// END policy
// BEGIN limits
  static constexpr int kLayers = 5, kMaxDraft = 7, kBlock = 8, kMaxSessions = 8,
                       kTopK = 16;
// END limits
// BEGIN append
void Session::D2Append(PendingDecode& pending, const Dflash2::Request& rq,
                       int width, bool stop_at_eos) {
  pending.d2_proposed = true;
  pending.d2_drafts = 0;
  for (int j = 0; j < width && j < rq.n; ++j) {
    const std::int32_t token = rq.tokens[j];
    pending.chain.push_back(token);
    pending.d2_top[pending.d2_drafts++] = rq.top[j];
    if (pending.sampled) {
      MtpProposal proposal;
      proposal.size = Dflash2::kTopK;
      for (int c = 0; c < Dflash2::kTopK; ++c) {
        proposal.ids[c] = static_cast<sampling::TokenId>(rq.ids[j][c]);
        proposal.probabilities[c] =
            static_cast<float>(rq.mass[j][c]) / static_cast<float>(1U << 24);
      }
      proposal.token = static_cast<sampling::TokenId>(token);
      proposal.probability = rq.confidence[j];
      pending.proposals.push_back(proposal);
      pending.draft_sampler->Accept(proposal.token);
    }
    if (stop_at_eos && model_->IsStopToken(token))
      break;
  }
  pending.width = pending.chain.size();
  // copies may continue a fully drafted chain
  if (pending.chain.size() < pending.lookup_cap &&
      !(stop_at_eos && model_->IsStopToken(pending.chain.back())))
    (void)AppendLookup(pending, stop_at_eos);
  // without drafts the anchor decodes as an ordinary step
  pending.speculative = pending.chain.size() > 1;
}
// END append
// BEGIN draft
  const int ns = static_cast<int>(req.size());
  if (ns < 1 || ns > kMaxSessions)
    throw std::runtime_error("dflash2: bad proposal batch");
  int nmax = 0;
  // A sampled session's drafts decide its text: with one in the batch every
  // row rounds as when its session drafts alone.
  bool invariant = false;
  for (int g = 0; g < ns; ++g) {
    req[g].n = std::clamp(req[g].n, 0, kMaxDraft);
    nmax = std::max(nmax, req[g].n);
    invariant = invariant || (ns > 1 && req[g].sampled);
    D.h_in[g] = req[g].anchor;
    D.h_in[S + g] = static_cast<int>(req[g].pos);
  }
  if (nmax == 0)
    return;
  // The kernels read the anchors and positions, and write the proposals, in
  // host memory: every copy cost a launch of its own.
  const int* anchor = D.h_in;
  const int* position = D.h_in + S;
  const auto row = [](int g) { return static_cast<std::size_t>(g) * B; };
  const int rows = B * ns;
  // The head and the selector read only the rows proposals come from:
  // proposal j of session g comes from block row j + 1 (compacted).
  int off[S] = {};
  int hrows = 0;
  for (int g = 0; g < ns; ++g) {
    off[g] = hrows;
    hrows += req[g].n;
  }
// END draft
// BEGIN upload
    if (!Check(hipMemcpyAsync(session.control_, control_host_,
                              sizeof(Session::Control), hipMemcpyHostToDevice,
                              stream_),
               "control upload", error_msg) ||
        !Check(hipMemcpyAsync(s_.tokens, tokens_host_, n * sizeof(std::int32_t),
                              hipMemcpyHostToDevice, stream_),
               "token upload", error_msg)) {
      return false;
    }
    EmbedTokens(model_->token_embd().data, SmallType(model_->token_embd().type),
                s_.tokens, s_.res, n, c.hidden_size, c.hc_count, stream_);
// END upload
