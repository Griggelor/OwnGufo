"""Install exact compact linear sampling in a disposable G84 tree."""
from hashlib import sha256
from pathlib import Path
import sys

BASE = Path("src/models/nemochonk_nano")
PINS = {
    "coupled.cpp": "f116a3740b8e3ab3bdaa52f29278c64c78e6e3bac28819526e1fe2f5160182a3",
    "coupled.hpp": "71b2a063d9242807b1b59c6d2704733f6bcdf08512b4d37136461f9d79530f93",
    "speculative.cpp": "57051f37c56430ddeda073773ea938f8dfc99d59ca91a519f5c452da53848c3e",
    "speculative.hpp": "2367169cca50f136737cbb834c66c8f094a1ea4c7ba8cbe2e47f6bf73ec83a50",
}

DECL = """// LinearDistribution adds and draws in vocabulary order. Reindex its
// results without re-normalizing, reordering or advancing another RNG.
struct ListedDraw85 {
  using Id = sampling::TokenId;
  sampling::SamplingDistribution distribution;
  std::vector<Id> ids;  // empty for an ordinary, unmodified top-k/p draw
  [[nodiscard]] Id Local(Id token) const;
  [[nodiscard]] Id Global(Id index) const;
  [[nodiscard]] double probability(Id token) const;
  [[nodiscard]] Id Sample(std::uint64_t* rng) const;
  [[nodiscard]] Id SampleResidual(std::span<const Id> draft,
                                  std::span<const float> probabilities,
                                  std::uint64_t* rng) const;
};

"""

RULE = """// Raw maximum M, presence penalty P >= 0. The best adjusted logit
// is at least M-P. Every kept raw logit is therefore >= M-P+T*ln(min_p).
// Slack covers the device float subtraction. Only list an unscreened head.
static std::optional<FilteredRows> LinearRule85(const sampling::SamplingConfig& c) {
  if (c.top_k != 0 || c.top_p != 1 || c.min_keep > 1 || c.logprobs ||
      c.constraint || c.reasoning_budget || c.repeat_penalty != 1 ||
      c.frequency_penalty != 0 || !(c.presence_penalty > 0) ||
      !(c.temperature > 0) || !(c.min_p > 0 && c.min_p <= 1))
    return std::nullopt;
  const float depth = static_cast<float>(
      c.temperature * std::log(static_cast<double>(c.min_p)) - c.presence_penalty);
  const float window = depth - Slack(depth);
  if (!std::isfinite(window))
    return std::nullopt;
  return FilteredRows{.window = window, .inv_t = 0};
}

"""

DRAW = r"""
ListedDraw85::Id ListedDraw85::Local(Id token) const {
  if (ids.empty())
    return token;
  const auto it = std::lower_bound(ids.begin(), ids.end(), token);
  // Missing draft IDs share an index outside the support of the target.
  return static_cast<Id>(it != ids.end() && *it == token ? it - ids.begin()
                                                        : ids.size());
}

ListedDraw85::Id ListedDraw85::Global(Id index) const {
  return ids.empty() ? index : ids.at(index);
}

double ListedDraw85::probability(Id token) const {
  return distribution.probability(Local(token));
}

ListedDraw85::Id ListedDraw85::Sample(std::uint64_t* rng) const {
  return Global(distribution.Sample(rng));
}

ListedDraw85::Id ListedDraw85::SampleResidual(
    std::span<const Id> draft, std::span<const float> probabilities,
    std::uint64_t* rng) const {
  if (ids.empty())
    return distribution.SampleResidual(draft, probabilities, rng);
  std::vector<Id> local;
  local.reserve(draft.size());
  for (const auto token : draft)
    local.push_back(Local(token));
  return Global(distribution.SampleResidual(local, probabilities, rng));
}

std::optional<ListedDraw85> ListedTarget83(
    const sampling::SamplerState& sampler, const FilteredRows& rule,
    const ListedRow& row) {
  const auto& c = sampler.config();
  if (c.top_k != 0 || !c.penalties_enabled()) {
    if (auto old = RankedTarget83(sampler, rule, row))
      return ListedDraw85{std::move(*old), {}};
    return std::nullopt;
  }
  const auto expected = LinearRule85(c);
  if (!expected || expected->window != rule.window || rule.inv_t != 0 ||
      sampler.SaveDrawState().pending || sampler.ForcedToken())
    return std::nullopt;
  if (!row.whole || row.top.empty() || row.top.size() > hipk::kNearCap) {
    [[maybe_unused]] static const int full =
        std::fprintf(stderr, "event=nano_minp85 result=full\n");
    return std::nullopt;
  }
  auto ordered = row.top;
  std::sort(ordered.begin(), ordered.end(), [](const auto& a, const auto& b) {
    return a.token < b.token;
  });
  using Id = sampling::TokenId;
  std::vector<Id> ids, seen;
  std::vector<float> logits;
  ids.reserve(ordered.size());
  logits.reserve(ordered.size());
  const auto history = sampler.penalties();
  for (const auto& item : ordered) {
    if ((!ids.empty() && ids.back() == item.token) || !std::isfinite(item.value))
      return std::nullopt;
    const auto it = std::lower_bound(
        history.begin(), history.end(), item.token,
        [](const auto& p, Id token) { return p.token < token; });
    if (it != history.end() && it->token == item.token && it->generated_count)
      seen.push_back(static_cast<Id>(ids.size()));
    ids.push_back(item.token);
    logits.push_back(item.value);
  }
  // With presence alone only the generated-count bit matters. Replay it in
  // a private state; apply the original FP64 penalty, min-p and normalization.
  auto config = c;
  config.seed = 0;
  config.repeat_last_n = 0;
  sampling::SamplerState local(config);
  local.Accept(seen);
  auto target = local.Distribution(logits);
  [[maybe_unused]] static const int compact =
      std::fprintf(stderr, "event=nano_minp85 result=compact\n");
  return ListedDraw85{std::move(target), std::move(ids)};
}

"""


def apply(root):
    paths = {k: root / BASE / ("nemochonk_" + k) for k in PINS}
    src = {k: p.read_text(encoding="utf-8") for k, p in paths.items()}
    for k, pin in PINS.items():
        if sha256(src[k].encode()).hexdigest() != pin:
            raise ValueError("G85 Nano decode input drift " + k)

    def edit(key, old, new):
        if src[key].count(old) != 1:
            raise ValueError("G85 Nano decode anchor " + old)
        src[key] = src[key].replace(old, new)

    target = "std::optional<sampling::SamplingDistribution> ListedTarget83("
    edit("coupled.hpp", "[[nodiscard]] " + target,
         DECL + "[[nodiscard]] std::optional<ListedDraw85> ListedTarget83(")
    edit("coupled.cpp", target, "static " + target.replace("ListedTarget83", "RankedTarget83"))
    start = "std::optional<FilteredRows> ListRule83(const sampling::SamplingConfig& c) {"
    edit("coupled.cpp", start, RULE + start + """
  if (const auto linear = LinearRule85(c))
    return linear;""")
    marker = "// ---- guided selection ----"
    edit("coupled.cpp", marker, DRAW + marker)
    for ext, spacing in (("hpp", "  "), ("cpp", "NemoChonkTargetExecutor::")):
        tail = "\n" + spacing + "ListedDistribution("
        edit("speculative." + ext, "std::optional<sampling::SamplingDistribution>" + tail,
             "std::optional<ListedDraw85>" + tail)
    for k, p in paths.items():
        p.write_bytes(src[k].encode())
    print("G85 Nano compact presence/min-p sampling installed")


if __name__ == "__main__":
    apply(Path(sys.argv[1]))
