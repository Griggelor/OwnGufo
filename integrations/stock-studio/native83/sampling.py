"""Bounded Nano candidate transfer. Apply to a disposable R3 tree before lookup."""
import hashlib
from pathlib import Path
import sys

BASE = Path("src/models/nemochonk_nano")
PINS = {
    "coupled.cpp": "31835f2fc831ee604d51f1fc08fd3bc83fec11c4ca5527afddc25272e0035871",
    "coupled.hpp": "1bb3103d0b2a4baaab2e01492b13fc86836a70daf38f97bab80530e62711d526",
    "runner.cpp": "6cc3f653f9a3cfa03127e56c1ae1e414879f0438e6afa2bbe8a21be2b86bdcf8",
    "speculative.cpp": "333e7faf4f2d43246576ca8efc3e9dd267daff22112703d5d728a32ba41538f5",
}

DECL = """
[[nodiscard]] std::optional<FilteredRows> ListRule83(
    const sampling::SamplingConfig& c);
[[nodiscard]] std::optional<sampling::SamplingDistribution> ListedTarget83(
    const sampling::SamplerState& sampler, const FilteredRows& rule,
    const ListedRow& row);
"""

CODE = r"""
std::optional<FilteredRows> ListRule83(const sampling::SamplingConfig& c) {
  if (!c.penalties_enabled())
    return MakeFilteredRows(c);
  if (!(c.temperature > 0) || !std::isfinite(c.temperature) || c.logprobs ||
      c.constraint || c.reasoning_budget || c.top_k <= 0 ||
      c.top_k > hipk::kNearCap || c.min_keep > hipk::kNearCap ||
      !(c.presence_penalty >= 0) || !(c.frequency_penalty >= 0) ||
      !(c.repeat_penalty >= 1))
    return std::nullopt;
  // CollectNear returns every raw score in this interval or marks overflow.
  // Never screen the device head itself for a row with penalties.
  return FilteredRows{.window = -9.0F, .inv_t = 0.0F};
}

std::optional<sampling::SamplingDistribution> ListedTarget83(
    const sampling::SamplerState& sampler, const FilteredRows& rule,
    const ListedRow& row) {
  const auto& c = sampler.config();
  if (sampler.SaveDrawState().pending || sampler.ForcedToken())
    return std::nullopt;
  if (!c.penalties_enabled())
    return FilteredDistribution(c, rule, row);
  const auto expected = ListRule83(c);
  if (!expected || expected->window != rule.window || rule.inv_t != 0.0F)
    return std::nullopt;
  // A complete list consists of the largest raw logits. Omitted raw
  // scores are strictly smaller and penalties can only lower them.
  // Count untouched witnesses using the LIVE post-accept history.
  const auto history = sampler.penalties();
  const auto k = std::max(c.min_keep, static_cast<std::size_t>(c.top_k));
  if (row.whole && row.top.size() >= k && row.top.size() <= hipk::kNearCap) {
    std::size_t untouched = 0;
    for (const auto& candidate : row.top) {
      const auto p = std::lower_bound(
          history.begin(), history.end(), candidate.token,
          [](const auto& penalty, auto id) { return penalty.token < id; });
      if (p != history.end() && p->token == candidate.token &&
          ((p->repeated && c.repeat_penalty != 1.0F) ||
           (p->generated_count &&
            (c.frequency_penalty != 0.0F || c.presence_penalty != 0.0F))))
        continue;
      if (++untouched == k) {
        auto result = sampler.DistributionFromCandidates(row.top);
        [[maybe_unused]] static const int compact =
            std::fprintf(stderr, "event=nano_penalty83 result=compact\n");
        return result;
      }
    }
  }
  [[maybe_unused]] static const int full =
      std::fprintf(stderr, "event=nano_penalty83 result=full\n");
  return std::nullopt;
}

"""


def apply(root):
    paths = {key: root / BASE / ("nemochonk_" + key) for key in PINS}
    src = {key: p.read_text(encoding="utf-8") for key, p in paths.items()}
    for key, pin in PINS.items():
        if hashlib.sha256(src[key].encode()).hexdigest() != pin:
            raise ValueError("G83 sampling input drift " + key)

    def edit(key, old, new, n=1):
        if src[key].count(old) != n:
            raise ValueError("G83 invalid anchor " + old)
        src[key] = src[key].replace(old, new)

    # Gufo #2704. With top-k then top-p the tail down to min-p alone may
    # not bound the top-k mass. The existing proof still decides fallback.
    edit("coupled.cpp", "c.min_p > 0.0F ? std::log(c.min_p) : -11.5F",
         "c.min_p > 0.0F && !(c.top_k > 0 && c.top_p < 1.0F)\n"
         "                           ? std::log(c.min_p) : -11.5F")
    edit("coupled.cpp", "#include <cmath>", "#include <cmath>\n#include <cstdio>")
    for ext, block in (("hpp", DECL), ("cpp", CODE)):
        anchor = "// ---- guided selection"
        edit("coupled." + ext, anchor, block + anchor)
    edit("runner.cpp", "MakeFilteredRows(", "ListRule83(", 3)
    for key in ("runner.cpp", "speculative.cpp"):
        edit(key, "FilteredDistribution(sampler.config(),", "ListedTarget83(sampler,")
    for key, path in paths.items():
        path.write_bytes(src[key].encode())
    print("G83 Nano certified top-k with non-encouraging penalties installed")


if __name__ == "__main__":
    apply(Path(sys.argv[1]))
