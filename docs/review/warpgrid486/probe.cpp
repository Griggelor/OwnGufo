// CPU review only. Use run.py to include the production Qwen4 cost table.
#include <array>
#include <cassert>
#include <cmath>
#include <iostream>
#include <vector>
#include "src/families/qwen/draft_vocab/draft_vocab.hpp"
#include "src/families/qwen/qwen4exp_engine/dflash2_policy.hpp"
#include "policy_table.inc"

namespace q4 = gufo::models::qwen4exp;
using namespace gufo::speculative;

// Scalar reference for the maximum post-selector probability. No HIP execution.
double confidence(double peak, double step, double cap) {
  auto score = [cap](double z) { return cap > 0 ? cap * std::tanh(z / cap) : z; };
  double sum = 0;
  for (int i = 0; i < q4::Dflash2::kTopK; ++i)
    sum += std::exp(score(peak - i * step) - score(peak));
  return 1 / sum;
}

int width(double top, int context, bool sampled) {
  std::array<float, q4::Dflash2::kMaxDraft> p;
  p.fill(static_cast<float>(top));
  q4::Dflash2Costs cost(kDflash2Policy);
  return q4::ChooseDflash2SessionWidth(
      p.data(), p.size(), q4::Dflash2Calibration(kDflash2Policy, sampled),
      cost, q4::Dflash2Rate(cost), context, !sampled);
}

int main() {
  static_assert(q4::Dflash2::kMaxDraft == 7 && q4::Dflash2::kTopK == 16);
  static_assert(q4::Dflash2::kWindow == 2048);
  static_assert(kDraftVocabPrefix == 98304 && kDraftVocabExtraRows == 1024);
  static_assert(kDraftVocabWindow == 32);
  constexpr int special = 248319;
  auto common = [](int x) { return x >= 0 && (x < 98304 || x == special); };
  DraftVocab vocab(kDraftVocabExtraRows - 1);
  std::vector<std::int32_t> ids{65535, 65536, 98303, special}, added;
  auto append = [&](int id) {
    ids.push_back(id);
    added.clear();
    vocab.CatchUp(ids, common, &added);
  };
  vocab.CatchUp(ids, common, &added);
  assert(added.empty() && vocab.Fits(65536, common) && vocab.Fits(special, common));
  assert(vocab.Fits(1, common) && !vocab.Fits(98304, common));
  append(98304);
  assert(added.size() == 1 && added[0] == 98304 && vocab.Fits(98304, common));
  append(98304);
  assert(added.empty() && vocab.Fits(98304, common));
  append(202047);
  assert(added.size() == 1 && added[0] == 202047 && !vocab.Fits(1, common));
  for (int i = 0; i < 29; ++i)
    append(65536);
  assert(!vocab.Fits(1, common));
  append(65536);
  assert(vocab.Fits(202047, common));
  vocab.Reset();
  assert(!vocab.Fits(202047, common) && vocab.rare().empty());
  ids.clear();
  for (int i = 0; i < 1024; ++i)
    append(100000 + i);
  assert(vocab.rare().size() == 1023 && added.empty());
  for (int i = 0; i < 32; ++i)
    append(0);
  assert(vocab.Fits(101022, common) && !vocab.Fits(101023, common));
  std::cout << "draft vocab boundary, history, reset and overflow OK\n";

  const double raw = confidence(120, 4, 0), capped = confidence(120, 4, 20);
  assert(std::abs(raw - confidence(0, 4, 0)) < 1e-10);
  assert(raw > 0.98 && capped > 0.0625 && capped < 0.064);
  assert(confidence(120, 0, 0) == 1.0 / 16 && confidence(120, 0, 20) == 1.0 / 16);
  std::cout << "pmax raw=" << raw << " injected_cap20=" << capped << '\n';
  for (int ctx : {1585, 15300, 128000, 131072}) {
    for (bool sampled : {false, true}) {
      int a = width(raw, ctx, sampled), b = width(capped, ctx, sampled);
      std::cout << "ctx=" << ctx << " sampled=" << sampled << " raw=" << a
                << " injected_cap20=" << b << '\n';
      assert(a == 7 && b < a);
    }
  }
}
