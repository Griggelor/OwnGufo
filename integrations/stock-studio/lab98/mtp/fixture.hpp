// CPU substitutes for the device, tokenizer, RNG and Rust sampler only.
// The test translation unit includes the installed proposal loop and planner.
#include <algorithm>
#include <array>
#include <cassert>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <limits>
#include <memory>
#include <numeric>
#include <optional>
#include <span>
#include <stdexcept>
#include <string_view>
#include <vector>

namespace sampling {
using TokenId = std::uint32_t;
struct SamplingConfig {
  int top_k = 0, min_keep = 1;
  bool logprobs = false, constraint = false, reasoning_budget = false;
  float top_p = 1, repeat_penalty = 1, frequency_penalty = 0, presence_penalty = 1;
  float temperature = 1, min_p = 0.01F;
};
struct Probability { TokenId token; double value; };
struct Dist {
  std::vector<Probability> probabilities;
  const auto& entries() const { return probabilities; }
  double probability(TokenId id) const {
    for (auto v: entries()) if (v.token == id) return v.value;
    return 0;
  }
  TokenId best_token() const {
    return std::max_element(entries().begin(), entries().end(),
        [](auto a, auto b){ return a.value < b.value; })->token;
  }
};
struct SamplerState {
  struct Penalty { TokenId token; int generated_count; };
  std::vector<Penalty> history;
  SamplingConfig c{};
  const auto& penalties() const { return history; }
  const auto& config() const { return c; }
  Dist Distribution(std::span<const float> logits, std::span<const TokenId> ids) const {
    Dist d;
    for (TokenId i=0; i<ids.size(); ++i) {
      double score = logits[i];
      for (auto p : penalties())
        if (p.token == ids[i] && p.generated_count) score -= c.presence_penalty;
      d.probabilities.push_back({i, score});
    }
    const double best = d.probability(d.best_token());
    double sum = 0;
    for (auto& v: d.probabilities) {
      v.value = std::exp((v.value-best)/c.temperature);
      if (v.value<c.min_p) v.value = 0;
      sum += v.value;
    }
    for (auto& v: d.probabilities) v.value /= sum;
    return d;
  }
};
double Uniform(std::uint64_t* state) {
  ++*state;  // Draw counter is also the synthetic RNG. Exactly one draw per proposal.
  return double(*state % 17) / 17;
}
}
struct Target {
  sampling::Dist distribution;
  double probability(std::uint32_t t) const { return distribution.probability(t); }
};
namespace speculative {
struct DraftProposal {
  std::vector<sampling::TokenId> tokens, candidate_ids;
  std::vector<float> candidate_probabilities;
  std::size_t candidates_per_token = 32;
  bool single_pass = false;
};
struct IDraftBackend;
struct DraftProposalRequest {
  IDraftBackend* backend;
  std::vector<sampling::TokenId> tokens;
  std::uint32_t position, max_tokens;
  float temperature;
  std::uint64_t* rng_state;
  const sampling::SamplerState* sampler;
};
struct IDraftBackend {
  virtual std::vector<DraftProposal> ProposeBatch(std::span<const DraftProposalRequest>) {
    throw std::logic_error("unexpected fallback");
  }
};
}
