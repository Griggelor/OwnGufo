#include "src/runtime/sampling/sampling.hpp"
#include "src/platform/ffi/cpp/rust_callback.hpp"
#include <gufo/logit_sampler.h>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <limits>
#include <random>
#include <chrono>

// Real C++ API and model selector. A request-history fixture and emulated
// CollectNear isolate the numerical comparison from the grammar and HIP.
namespace gufo::sampling {
SamplerState::SamplerState(SamplingConfig c, std::span<const TokenId>) : config_(c) {}
bool SamplingConfig::penalties_enabled() const noexcept {
  return presence_penalty != 0 || frequency_penalty != 0 || repeat_penalty != 1;
}
const SamplingConfig& SamplerState::config() const noexcept { return config_; }
std::optional<TokenId> SamplerState::ForcedToken() const noexcept {
  return reasoning_phase_ == ReasoningPhase::kForcing ? std::optional<TokenId>(0) : std::nullopt;
}
void SamplerState::Accept(std::span<const TokenId> ids) {
  for (auto id : ids) {
    auto it = std::ranges::lower_bound(penalty_counts_, id, {}, &TokenPenalty::token);
    if (it == penalty_counts_.end() || it->token != id)
      it = penalty_counts_.insert(it, {id, 0, 0});
    ++it->generated_count;
  }
}
double SamplingDistribution::probability(TokenId id) const noexcept {
  for (auto p : entries_) if (p.token == id) return p.value;
  return 0;
}
SamplingDistribution SamplerState::DistributionFromCandidates(std::span<const LogitCandidate>) const {
  throw std::logic_error("wrong top-k branch");
}
#ifdef REAL_RUST
#include "rust.hpp"
SamplingDistribution SamplerState::Distribution(std::span<const float> logits) const {
  return LinearDistribution(logits);
}
#else
std::span<const Probability> SamplingDistribution::entries() const noexcept { return entries_; }
SamplingDistribution SamplerState::Distribution(std::span<const float> logits) const {
  SamplingDistribution d;
  std::vector<double> x(logits.begin(), logits.end());
  for (auto p : penalties()) if (p.generated_count) x.at(p.token) -= config_.presence_penalty;
  const double best = *std::max_element(x.begin(), x.end());
  const double cut = best + config_.temperature * std::log(double(config_.min_p));
  double sum = 0;
  for (TokenId i = 0; i < x.size(); ++i) {
    if (x[i] < cut) continue;
    const double w = std::exp((x[i] - best) / config_.temperature);
    d.entries_.push_back({i, w});
    sum += w;
  }
  for (auto& p : d.entries_) p.value /= sum;
  return d;
}
TokenId SamplingDistribution::Sample(std::uint64_t* state) const {
  if (entries_.size() == 1) return entries_.front().token;
  std::mt19937_64 rng(*state);
  *state = rng();
  double u = std::generate_canonical<double, 53>(rng);
  for (auto p : entries_) if ((u -= p.value) < 0) return p.token;
  return entries_.back().token;
}
TokenId SamplingDistribution::SampleResidual(std::span<const TokenId> ids,
    std::span<const float> probs, std::uint64_t* state) const {
  SamplingDistribution d;
  double total = 0;
  for (auto p : entries_) {
    double q = 0;
    for (size_t j = 0; j < ids.size(); ++j) if (ids[j] == p.token) q += probs[j];
    if (p.value > q) {
      total += p.value - q;
      d.entries_.push_back({p.token, p.value - q});
    }
  }
  if (!total) return Sample(state);
  for (auto& p : d.entries_) p.value /= total;
  return d.Sample(state);
}
#endif
}
namespace sampling = gufo::sampling;
#include "generated.hpp"

ListedRow collect(const std::vector<float>& logits, FilteredRows rule) {
  hipk::NearRow raw{};
  raw.max = *std::max_element(logits.begin(), logits.end());
  for (size_t j = logits.size(); j-- > 0;) {
    if (logits[j] - raw.max < rule.window) continue;
    const int i = raw.count++;
    if (i < hipk::kNearCap) {
      raw.ids[i] = static_cast<int>(j);
      raw.values[i] = logits[j];
    }
  }
  return MakeListedRow(raw);
}

#ifdef HOST_TIMING
// Synthetic CPU segment after both inputs have arrived. Neither CollectNear
// nor GPU-to-host wait times are measured. Keep this out of sanitizer runs.
void timing(const sampling::SamplingConfig& c, FilteredRows rule) {
  using namespace sampling;
  constexpr unsigned vocab = 262144;
  static_assert(sizeof(hipk::NearRow) < vocab * sizeof(float));
  for (const unsigned n : {16U, 128U, 1024U}) {
    SamplerState live(c);
    std::vector<float> logits(vocab, -1000);
    std::vector<TokenId> generated;
    for (unsigned j = 0; j < n; ++j) {
      auto id = (j * 179U + 13U) % vocab;
      logits[id] = -float(j % 40) / 10;
      if (j % 2 == 0) generated.push_back(id);
    }
    live.Accept(generated);
    auto listed = collect(logits, rule);
    assert(listed.whole && listed.top.size() == n);
    std::vector<double> times[2];
    for (int round = -2; round < 20; ++round) {
      std::uint64_t check[2]{};
      for (int arm = 0; arm < 2; ++arm) {
        const int use_list = arm ^ (round & 1);
        std::uint64_t rng = 8571;
        const auto start = std::chrono::steady_clock::now();
        for (int repeat = 0; repeat < 20; ++repeat) {
          auto token = use_list ? ListedTarget83(live, rule, listed).value().Sample(&rng)
                                : live.Distribution(logits).Sample(&rng);
          check[use_list] = 37 * check[use_list] + token;
        }
        auto elapsed = std::chrono::steady_clock::now() - start;
        if (round >= 0)
          times[use_list].push_back(std::chrono::duration<double, std::micro>(elapsed).count()/20);
      }
      assert(check[0] == check[1]);
    }
    auto median = [](auto& t) {
      std::sort(t.begin(), t.end());
      return (t[9]+t[10])*0.5;
    };
    std::printf("CPU85 n=%u vocab=%u near_bytes=%zu full_us=%.3f listed_us=%.3f\n",
                n, vocab, sizeof(hipk::NearRow), median(times[0]), median(times[1]));
  }
}
#endif

int main() {
  using namespace sampling;
  SamplingConfig base;
  base.presence_penalty = 1;
  base.temperature = 1;
  base.min_p = .01F;
  assert(!BaselineRule(base));
  const auto rule = ListRule83(base).value();
  assert(rule.window < -5.605F && rule.window > -5.62F);
  for (int i = 0; i < 12; ++i) {
    auto c = base;
    switch (i) {
      case 0: c.min_p = 0; break;
      case 1: c.min_keep = 2; break;
      case 2: c.logprobs = 0; break;
      case 3: c.reasoning_budget = std::make_shared<ReasoningBudget>(); break;
      case 4: c.constraint = std::make_shared<TokenConstraint>(); break;
      case 5: c.top_p = .99F; break;
      case 6: c.repeat_penalty = 1.05F; break;
      case 7: c.frequency_penalty = .1F; break;
      case 8: c.presence_penalty = -.5F; break;
      case 9: c.temperature = 0; break;
      case 10: c.temperature = INFINITY; break;
      case 11: c.min_p = NAN; break;
    }
    assert(!ListRule83(c));
  }
  auto ranked = base;
  ranked.top_k = 20;
  assert(ListRule83(ranked)->window == BaselineRule(ranked)->window);
  SamplerState state(base);
  auto near = collect({-5.55F, -100, 0}, rule);
  assert(ListedTarget83(state, rule, near)->probability(0) == 0);
  state.Accept(std::vector<TokenId>{2, 2});
  assert(ListedTarget83(state, rule, near)->probability(0) > 0);
  assert(!ListedTarget83(state, {-4, 0}, near));
  assert(ListedTarget83(state, rule, collect(std::vector<float>(1024), rule)));
  assert(!ListedTarget83(state, rule, collect(std::vector<float>(1025), rule)));
  state.RestoreDrawState({0, 2});
  assert(!ListedTarget83(state, rule, near));

#ifdef HOST_TIMING
  timing(base, rule);
#endif
  std::mt19937 random(8501);
  size_t kept = 0;
  for (unsigned i = 0; i < 4000; ++i) {
    auto c = base;
    if (i % 3) {
      c.min_p = (i % 5 == 0) ? 1 : .0001F * (1 + random() % 9999);
      c.temperature = .05F * (1 + random() % 50);
      c.presence_penalty = .03F * (1 + random() % 80);
      c.min_keep = 1;
    }
    const auto r = *ListRule83(c);
    const unsigned n = i < 12 ? 262144 : 701;
    std::vector<float> logits(n, -1000);
    std::vector<TokenId> generated;
    for (int j = 0; j < 140; ++j) {
      unsigned id = random() % n;
      logits[id] = -float(random() % 120) / 10;
      if (random() % 3) generated.push_back(id);
    }
    logits[n-1] = 0;
    generated.push_back(n-1);
    const float cut = static_cast<float>(c.temperature * std::log(double(c.min_p)) - c.presence_penalty);
    logits[0] = std::nextafter(cut, -INFINITY);
    logits[1] = std::nextafter(cut, INFINITY);
    SamplerState live(c);
    live.Accept(generated);
    const auto full = live.Distribution(logits);
    const auto compact = ListedTarget83(live, r, collect(logits, r)).value();
    assert(full.entries().size() == compact.distribution.entries().size());
    size_t pos = 0;
    for (const auto p : full.entries()) {
      assert(compact.Global(compact.distribution.entries()[pos++].token) == p.token);
      assert(compact.probability(p.token) == p.value);
      ++kept;
    }
    std::uint64_t a = random(), b = a;
#ifdef REAL_RUST
    // The non-verifier entry uses sample_row, not Distribution::Sample.
    std::uint64_t anchor = a;
    TokenId anchor_id = 0;
    const auto config = RowConfig(c);
    Check(gufo_sampling_sample_row(&config, logits.data(), logits.size(),
          Penalties(live.penalties()), live.penalties().size(), &anchor, &anchor_id));
#endif
    const auto picked = compact.Sample(&b);
    assert(full.Sample(&a) == picked && a == b);
#ifdef REAL_RUST
    assert(anchor == b && anchor_id == picked);
#endif
    const TokenId top = full.entries().front().token;
    TokenId ids[] = {top, 0, top, n-1, n/2, 1};
    float probs[] = {.25F, .125F, .25F, .125F, .125F, .125F};
    assert(full.SampleResidual(ids, probs, &a) == compact.SampleResidual(ids, probs, &b) && a == b);
  }
  std::printf("4000 rows, %zu exact probabilities, draws and residuals (%s)\n", kept,
#ifdef REAL_RUST
              "Rust"
#else
              "C++ fixture"
#endif
  );
}
