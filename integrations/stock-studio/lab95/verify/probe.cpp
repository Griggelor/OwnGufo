#include <cstdint>
#include <cstdlib>
#include <string_view>
struct Config { static constexpr std::uint32_t kVocab = 262144; };
constexpr std::size_t kVocabRow = Config::kVocab;
#include "fixture.hpp"
#include "random.hpp"

namespace gufo::sampling {
void SamplerState::Accept(TokenId id) { Accept({&id, 1}); }
std::uint64_t* SamplerState::mutable_rng_state() noexcept { return &rng_state_; }
double SamplerState::Uniform() {
#ifdef REAL_RUST
  return gufo_sampling_uniform(&rng_state_);
#else
  std::mt19937_64 rng(rng_state_);
  rng_state_ = rng();
  return std::generate_canonical<double, 53>(rng);
#endif
}
TokenId SamplerState::Sample(std::span<const float> logits) {
#ifdef REAL_RUST
  TokenId token = 0;
  auto cfg = RowConfig(config_);
  Check(gufo_sampling_sample_row(&cfg, logits.data(), logits.size(),
        Penalties(penalties()), penalties().size(), &rng_state_, &token));
  return token;
#else
  return Distribution(logits).Sample(&rng_state_);
#endif
}
}

using sampling::TokenId;
struct Cost {
  int reuse86{}, compact86{}, full86{}, bonus_compact86{}, bonus_full86{};
};
struct Engine {
  Cost* solo79_{};
  bool fail{};
  int checks{};
  bool TakeWaitError() { ++checks; return fail; }
  void CheckedCompletion86(const char*);
};
struct Shared {
  Engine e;
  Engine& engine() { return e; }
};
namespace speculative {
struct SampledVerificationResult { TokenId token; bool accepted; };
struct ISpeculativeTargetExecutor {
  std::vector<std::vector<float>> logits;
  int reads{};
  std::span<const float> CopyVerificationLogits(std::size_t row) {
    ++reads;
    return logits.at(row);
  }
#include "base.hpp"
};
}
struct NemoChonkTargetExecutor : speculative::ISpeculativeTargetExecutor {
  Shared* shared_{};
  std::vector<ListedRow> listed_;
  std::optional<FilteredRows> filtered_;
  std::optional<ListedDraw85> ListedDistribution(std::size_t, const sampling::SamplerState&) const;
  TokenId SampleVerificationLogits(std::size_t, sampling::SamplerState&) override;
  speculative::SampledVerificationResult VerifySampledToken(
      std::size_t, TokenId, std::span<const TokenId>, std::span<const float>,
      double, sampling::SamplerState&) override;
};
#include "methods.hpp"

static void winners(bool disabled) {
  Cost cost;
  Engine e{&cost};
  hipk::NearRow raw{};
  raw.count = 4;
  raw.ids[0] = 9; raw.ids[1] = 4; raw.ids[2] = 1; raw.ids[3] = 3;
  raw.values[0] = -0.F; raw.values[1] = 0.F;
  raw.values[2] = -0.5F; raw.values[3] = -2.F;
  const auto linear = MakeListedRow(raw, true);
  const auto ranked = MakeListedRow(raw);
  assert(linear.token_order86 && !ranked.token_order86);
  assert(linear.top.front().token == 1 && ranked.top.front().token == 4);
  assert(ranked.top.at(1).token == 9 && linear.winner86 == 4 && ranked.winner86 == 4);
  auto other = raw;
  other.values[2] = other.max = 1;
  std::vector<ListedRow> rows{linear, ranked, MakeListedRow(other)};
  std::vector<TokenId> out{99};
  if (disabled) {
    assert(!Winners86(e, rows, 3, kVocabRow, out));
    assert(e.checks == 0 && cost.reuse86 == 0 && out == std::vector<TokenId>{99});
    return;
  }
  assert(!Winners86(e, rows, 3, kVocabRow - 1, out)); // padding
  assert(!Winners86(e, rows, 2, kVocabRow, out));
  assert(!Winners86(e, {}, 0, kVocabRow, out));
  e.solo79_ = nullptr;
  assert(!Winners86(e, rows, 3, kVocabRow, out));
  e.solo79_ = &cost;
  for (int i = 0; i < 12; ++i) {
    auto bad = raw;
    switch (i) {
      case 0: bad.count = hipk::kNearCap + 1; break;
      case 1: bad.count = 0; break;
      case 2: bad.count = -1; break;
      case 3: bad.max = NAN; break;
      case 4: bad.max = INFINITY; break;
      case 5: bad.values[2] = NAN; break;
      case 6: bad.values[2] = -INFINITY; break;
      case 7: bad.values[2] = 1; break;
      case 8: bad.max = 1; break; // absent maximum
      case 9: bad.ids[2] = -1; break;
      case 10: bad.ids[2] = Config::kVocab; break;
      case 11: bad.ids[2] = bad.ids[1]; break;
    }
    auto damaged = rows;
    damaged[1] = MakeListedRow(bad, true);
    assert(!damaged[1].whole && !Winners86(e, damaged, 3, kVocabRow, out));
  }
  assert(e.checks == 0 && cost.reuse86 == 0 && out == std::vector<TokenId>{99});
  e.fail = true;
  try {
    (void)Winners86(e, rows, 3, kVocabRow, out);
    assert(false);
  } catch (const std::runtime_error& ex) {
    assert(std::string_view(ex.what()).find("listed argmax") != std::string_view::npos);
  }
  assert(e.checks == 1 && cost.reuse86 == 0 && out == std::vector<TokenId>{99});
  e.fail = false;
  assert(Winners86(e, rows, 3, kVocabRow, out));
  assert(e.checks == 2 && cost.reuse86 == 3 && out == std::vector<TokenId>({4,4,1}));
}

static void verify(const sampling::SamplingConfig& c) {
  using namespace sampling;
  Cost cost;
  Shared shared{{&cost}};
  NemoChonkTargetExecutor fast;
  fast.shared_ = &shared;
  fast.filtered_ = ListRule83(c);
  assert(fast.filtered_->linear86);
  const auto rule = *fast.filtered_;
  fast.logits = {{-5.55F, -100, 0}, {-5.55F, -100, 0}, std::vector<float>(1025),
                 std::vector<float>(1024), {0,-1,-2}};
  for (std::size_t r = 0; r < 4; ++r)
    fast.listed_.push_back(collect(fast.logits[r], rule));
  speculative::ISpeculativeTargetExecutor ref;
  ref.logits = fast.logits;
  SamplerState a(c), b(c);
  a.RestoreDrawState({8621, {}}); b.RestoreDrawState(a.SaveDrawState());
  const auto step = [&](std::size_t r, TokenId id) {
    const TokenId ids[]{id};
    const float probs[]{1};
    auto x = ref.VerifySampledToken(r, id, ids, probs, 1, a);
    auto y = fast.VerifySampledToken(r, id, ids, probs, 1, b);
    assert(x.token == y.token && x.accepted == y.accepted);
    assert(a.SaveDrawState().rng == b.SaveDrawState().rng);
    return x.accepted;
  };
  assert(fast.ListedDistribution(1, b)->probability(0) == 0);
  assert(step(0, 2));
  assert(fast.ListedDistribution(1, b)->probability(0) > 0);
  assert(!step(1, 1)); // absent from the compact support
  step(2, 0); step(3, 0); step(4, 0);
  assert(cost.compact86 == 3 && cost.full86 == 2 && fast.reads == 2);
  for (std::size_t r = 0; r < fast.logits.size(); ++r) {
    assert(ref.SampleVerificationLogits(r, a) == fast.SampleVerificationLogits(r, b));
    assert(a.SaveDrawState().rng == b.SaveDrawState().rng);
  }
  assert(cost.bonus_compact86 == 3 && cost.bonus_full86 == 2 && fast.reads == 4);
  auto ranked = c;
  ranked.top_k = 1;
  assert(!ListedTarget83(SamplerState(ranked), *ListRule83(ranked), fast.listed_[0]));
  b.RestoreDrawState({0, 1});
  assert(!fast.ListedDistribution(0, b));
}

int main() {
  const bool disabled = std::string_view(std::getenv("OWNGUFO_ARGMAX86")) == "1";
  winners(disabled);
  sampling::SamplingConfig base;
  base.presence_penalty = 1;
  base.temperature = 1;
  base.min_p = .01F;
  verify(base);
  if (!disabled) random_rows(base);
  std::printf("G86 winner reuse=%s, sampled verifier and bonus passed\n", disabled ? "off" : "on");
}
