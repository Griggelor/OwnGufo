"""G81. Exact Nano single-session host reductions over cumulative G80."""
import argparse
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = "src/models/nemochonk_nano/"


def module(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


previous = module(HERE.parent / "native80/apply.py")
FILES, HEADER = previous.FILES, previous.HEADER


def once(src, old, new):
    if src.count(old) != 1:
        raise ValueError(f"G81 source drift: {old[:90]}")
    return src.replace(old, new)


def lookup():
    # Keep one search, with a compile-time match cap. Only the existence
    # query stops at the minimum. The proposal still finds the longest hit.
    source = (HERE.parent / "native73/lookup.inc").read_text()
    pos = source.index("  const std::size_t n =")
    end = source.index("  if (!best_len)")
    loop = source[pos:end].replace("kLookupMaxMatch", "Limit81")
    return """struct Match81 { std::size_t length, end; };
template <std::size_t Limit81>
Match81 Find81(std::span<const std::int32_t> history, sampling::TokenId current,
               std::size_t depth) {
  static_assert(Limit81 == kLookupMinMatch || Limit81 == kLookupMaxMatch);
""" + loop + """  return {best_len, best_end};
}

""" + source[:pos] + """  const std::size_t n = history.size() + 1;
  const auto [best_len, best_end] = Find81<kLookupMaxMatch>(history, current, depth);
""" + source[end:]


def speculative(src):
    src = once(src, (HERE.parent / "native73/lookup.inc").read_text(), lookup())
    src = once(src, """      if (!LookupDrafts(hist, current_token, Engine::kDraftDepth,
                        Engine::kLookupDepth).empty())""", """      const bool probe81 = e.solo79_ && Engine::Cost79::Fast81();
      if (probe81) e.solo79_->lookup81 = true;
      if (probe81 ? Find81<kLookupMinMatch>(hist, current_token, Engine::kDraftDepth).length != 0
                  : !LookupDrafts(hist, current_token, Engine::kDraftDepth,
                                  Engine::kLookupDepth).empty())""")
    src = once(src, """void NemoChonkTargetExecutor::BeginPass(std::uint32_t start_pos,
                                        std::size_t rows) {""", """void NemoChonkTargetExecutor::BeginPass(std::uint32_t start_pos,
                                        std::size_t rows, bool top_ready81) {""")
    src = once(src, """  shared_->SettleAll();
  Session& s = session();""", """  // Only a completed draft top in this locked tree may carry a completion.
  // Never skip an accept, a frontier update or any pending verification.
  if (!top_ready81 || pending_ || !shared_->pending_.empty())
    shared_->SettleAll();
  else
    shared_->engine().solo79_->skip81 = true;
  Session& s = session();""")
    return once(src, "        BeginPass(static_cast<std::uint32_t>(pos0), rows);", """        // MtpDraftTop just completed Synchronize and TakeWaitError.
        // No device calls intervene on this path. Scope is one locked step.
        const bool ready81 = e.solo79_ && e.solo79_->top_ready81 &&
                             s.mtp_rows() == pos0 &&
                             shared_->batch_sessions() == 1 && Engine::Cost79::Fast81();
        BeginPass(static_cast<std::uint32_t>(pos0), rows, ready81);""")


def cost(src):
    src = once(src, "#include <chrono>", "#include <chrono>\n#include <cmath>\n#include <cstdlib>\n#include <string_view>")
    key = "    bool trace = false;"
    src = once(src, key, key + "\n" + (HERE / "cost.inc").read_text())
    src = once(src, r'"mode=%d direct=%d inline_ids=%d\n",',
               r'"mode=%d direct=%d inline_ids=%d fast81=%d probe81=%d skip81=%d greedy81=%d guided81=%d possible81=%d\n",')
    return once(src, "round_us, mode, direct, inline_ids);",
                """round_us, mode, direct, inline_ids, int(Fast81()), int(lookup81),
                   int(skip81), int(greedy81), int(guided81), saved81);""")


def guided(src):
    # The sole new call site always asks for the eight-element draft top.
    # Copy the pinned picker to preserve the arithmetic, order of state
    # queries and fallback. Never prefilter nominally forbidden tail tokens.
    start = src.index("CoupledDraft GuidedDraftPick(")
    end = src.index("\nstd::vector<std::int32_t> GuidedForced(", start)
    picker = src[start:end]
    picker = once(picker, "CoupledDraft GuidedDraftPick(",
                  "static CoupledDraft GuidedDraftPick81(")
    picker = once(picker, "  CoupledDraft out;", """  if (k != kCoupledDraftTop)
    return GuidedDraftPick(g, ids, logits, k, pos, state);
  CoupledDraft out;""")
    picker = once(picker, """  std::vector<std::int32_t> kept;
  std::vector<float> values;""", """  std::array<std::int32_t, kCoupledDraftTop> kept;
  std::array<float, kCoupledDraftTop> values;
  int used = 0;""")
    picker = once(picker, """      kept.push_back(ids[i]);
      values.push_back(logits[i]);""", """      kept[used] = ids[i];
      values[used] = logits[i];
      ++used;""")
    picker = once(picker, """  while (!kept.empty()) {
    const int n = static_cast<int>(kept.size());""", """  while (used > 0) {
    const int n = used;""")
    picker = once(picker, "for (const float v : values)\n        z += std::exp(static_cast<double>(v - values[0]));",
                  "for (int i = 0; i < n; ++i)\n        z += std::exp(static_cast<double>(values[i] - values[0]));")
    picker = once(picker, """    const auto at = std::find(kept.begin(), kept.end(), refused);
    values.erase(values.begin() + (at - kept.begin()));
    kept.erase(at);""", """    int at = 0;
    while (at < n && kept[at] != refused) ++at;
    if (at == n) throw std::logic_error("nemochonk: invalid guided candidate");
    for (int i = at + 1; i < n; ++i) {
      kept[i-1] = kept[i];
      values[i-1] = values[i];
    }
    --used;""")
    src = src[:end] + "\n" + picker + src[end:]
    return once(src, """    if (guided_state)
      return GuidedDraftPick(guide->rule, ids, lg, kCoupledDraftTop, pos,""",
                """    if (guided_state && e.solo79_ && e.solo79_->trace)
      e.solo79_->guided81 = true;
    if (guided_state && e.solo79_ && Engine::Cost79::Fast81())
      return GuidedDraftPick81(guide->rule, ids, lg, kCoupledDraftTop, pos,
                               *guided_state);
    if (guided_state)
      return GuidedDraftPick(guide->rule, ids, lg, kCoupledDraftTop, pos,""")


def coupled(src):
    src = guided(src)
    src = once(src, "    return GreedyDraftPick(ids, lg, kCoupledDraftTop);",
               """    if (e.solo79_ && e.solo79_->trace)
      e.solo79_->Observe81(step, ids, lg, kCoupledDraftTop);
    return GreedyDraftPick(ids, lg, kCoupledDraftTop);""")
    # Max eight rows. Do not retain capacity between requests or change
    # sampler state. Keep the original route available for comparisons.
    src = once(src, "  out.rows = {current};", """  const bool reserve81 = e.solo79_ && Engine::Cost79::Fast81() &&
                         max_rows > 1 && max_rows <= Engine::kMaxVerifyRows;
  if (reserve81) out.rows.reserve(static_cast<std::size_t>(max_rows));
  out.rows.push_back(current);""")
    src = once(src, "    std::vector<std::int32_t> alts;",
               """    std::vector<std::int32_t> alts;
    if (reserve81) alts.reserve(static_cast<std::size_t>(max_rows-1));""")
    return once(src, "  auto& emitted = out.emitted;", """  auto& emitted = out.emitted;
  if (reserve81) emitted.reserve(rows.size());""")


def transform(name, raw):
    src = previous.transform(name, raw)
    if name == BASE + "nemochonk_engine.hpp":
        return cost(src)
    if name == BASE + "nemochonk_engine.cpp":
        return once(src, '  Synchronize("draft top");',
                    '  Synchronize("draft top");\n  if (solo79_) solo79_->top_ready81 = true;')
    if name == BASE + "nemochonk_coupled.cpp":
        return coupled(src)
    if name == BASE + "nemochonk_speculative.cpp":
        return speculative(src)
    if name == BASE + "nemochonk_speculative.hpp":
        return once(src, "void BeginPass(std::uint32_t start_pos, std::size_t rows);",
                    "void BeginPass(std::uint32_t start_pos, std::size_t rows, bool top_ready81 = false);")
    return src


def apply(root):
    base = previous.previous.previous.prev.prev.base
    old_files, old_transform = base.FILES, base.transform
    try:
        base.FILES, base.transform = FILES, transform
        previous.previous.previous.apply(root)
    finally:
        base.FILES, base.transform = old_files, old_transform
    print("G81 Nano bounded lookup, tree barrier elision and host handoff observation installed")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    apply(cli.parse_args().root)
