"""G73. Only apply to gufo-org/gufo 4da5cd873eee8af0baa9ff267770fa9ea1119518."""
import argparse
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def module(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


prev = module(HERE.parent / "native72/apply.py")
prefill = module(HERE / "prefill.py")
host = module(HERE / "host.py")
FILES = prev.FILES = prev.prev.FILES = prev.prev.base.FILES = json.loads((HERE / "blobs.json").read_text())
MANAGED, HEADER, SPEC, once = prev.MANAGED, prev.HEADER, prev.SPEC, prev.once
DRAFT = SPEC[:-3] + "hpp"
ENGINE = prev.prev.NANO[:-3] + "hpp"


def speculative(src):
    src = once(src, "#include <algorithm>", """#include <bit>
#if defined(__SSE2__) || defined(_M_X64)
#include <emmintrin.h>
#endif
#include <algorithm>""")
    src = once(src, (prev.HERE / "lookup.inc").read_text(), (HERE / "lookup.inc").read_text())
    src = once(src, "  proposal.start_pos = current_pos;", """  feedback73.source = NanoFeedback73::Source::Mtp;
  proposal.start_pos = current_pos;""")
    src = once(src, "  if (hit.empty() && hist.size() == current_pos) {", """  if (!hit.empty()) feedback73.source = NanoFeedback73::Source::Guided;
  if (hit.empty() && hist.size() == current_pos) {""")
    src = once(src, """                       at_most(Engine::kLookupDepth));
    if (!hit.empty() && ::gufo""", """                       at_most(Engine::kLookupDepth),
                       sampled || guide_ || coupled_ || shared_->batch_sessions() != 1
                           ? nullptr : feedback73.Expansion());
    if (!hit.empty()) feedback73.source = NanoFeedback73::Source::Lookup;
    if (!hit.empty() && ::gufo""")
    # Keep vector storage only within one proposal. Reconstruct optional
    # sampler state and zero-init the active lanes at each depth as before.
    buffers = []
    for kind, name, size in (
        ("Session*", "sessions", ""), ("std::int32_t", "tokens", ""), ("int", "top_k", ""),
        ("Engine::DraftPick", "picks", "live.size()"),
        ("std::int32_t", "ids", "live.size() * Engine::kMaxDraftTop"),
        ("float", "vals", "live.size() * Engine::kMaxDraftTop"),
        ("std::optional<SampledDraftRow>", "drawn", "live.size()"),
        ("std::size_t", "order", "live.size()"),
    ):
        var = f"std::vector<{kind}> {name}"
        buffers.append("  " + var + ";")
        old = "    " + var + (f"({size})" if size else "") + ";"
        src = once(src, old, f"    {name}.clear();" + (f"\n    {name}.resize({size});" if size else ""))
    loop = "  for (int d = 0;; ++d) {"
    src = once(src, loop, "\n".join(buffers + [loop]))
    return once(src, "    std::stable_sort(", "    if (order.size() > 1) std::stable_sort(")


def runner(src):
    # Interruption of the single-session verifier cancels the credit, even
    # if a caller changes batching modes in the middle of a request.
    for anchor in ("        auto& st = Require(a.state.get());",
                   "        auto& st = Require(d.state.get());",
                   "g::TextRunnerToken token) const override {\n    auto& st = Require(state);"):
        indent = "        " if anchor.startswith(" ") else "    "
        src = once(src, anchor, anchor + "\n" + indent + "if (st.drafter) st.drafter->feedback73 = {};")
    fall = "      return g::TextModelRunner::DecodeStep(state, max_tokens, sampler);"
    src = once(src, fall, """    {
      if (spec_) {
        auto& single = Require(state);
        if (single.drafter) single.drafter->feedback73 = {};
      }
""" + fall + "\n    }")
    src = once(src, "    st.prompt = std::move(prompt);", """    if (st.drafter) st.drafter->feedback73 = {};
    st.prompt = std::move(prompt);""")
    src = once(src, "    (void)adapter_->Invalidate(*slot_);", """    if (drafter) drafter->feedback73 = {};
    (void)adapter_->Invalidate(*slot_);""")
    src = once(src, """    st.session().SetHistory(
        std::vector<std::int32_t>(prefix.begin(), prefix.end()));""",
               """    if (st.drafter) st.drafter->feedback73 = {};
    st.session().SetPromptHistory(prefix);""")
    src = once(src, """      std::vector<std::int32_t> known(prompt.begin(), prompt.begin() + offset);
      session.SetHistory(known);""", "      session.SetPromptHistory(prompt.first(offset));")
    src = once(src, "          // The tree reports no logprobs.", """          st.drafter->feedback73.Start(::gufo::hip::strict68::Enabled() &&
              !coupled && !guided && !working.config().logprobs &&
              working.config().can_use_unmodified_argmax());
          // The tree reports no logprobs.""")
    finish = "        Finish(st, std::move(result), working, step);"
    return once(src, finish, finish + """
        st.drafter->feedback73.Finish(step.draft_tokens, step.draft_accepted_tokens);""")


def transform(name, raw):
    if name == DRAFT:
        src = once(raw, "#include <cstddef>", "#include <chrono>\n#include <cstdio>\n#include <cstdlib>\n#include <cstddef>")
        src = once(src, "class NemoChonkSlot;", (HERE / "draft.inc").read_text() + "\nclass NemoChonkSlot;")
        anchor = "  static constexpr std::size_t kSampledCandidates = 32;"
        return once(src, anchor, anchor + "\n  NanoFeedback73 feedback73;")
    if name == ENGINE:
        anchor = "  void SetHistory(std::span<const std::int32_t> tokens) {"
        return once(raw, anchor, """  // Restore directly from an external prompt, never from history_ itself.
  template <typename T>
  void SetPromptHistory(std::span<const T> tokens) {
    history_.assign(tokens.begin(), tokens.end());
  }
""" + anchor)
    src = prefill.transform(name, prev.transform(name, raw))
    if name == "src/runtime/hip/scratch_arena.cpp":
        anchor = "    if (!announced || !ok || plan || bytes >= (1ull << 30)) {"
        src = once(src, anchor, """    // An optional width probe can decline a wider pass while the
    // floor remains intact. Unknown devices, host pressure and actual
    // allocation failures always retain their hard failure diagnostics.
    if (!ok && plan && std::string_view(phase) == "nano_wide_probe" &&
        usable >= kDispatchReserve && host->available_bytes >= kHostFloor)
      return false;
""" + anchor)
    if name == prev.prev.NANO:
        return host.transform(src, once)
    if name == SPEC:
        return speculative(src)
    if name == prev.prev.RUNNER:
        return runner(src)
    return src


prev.prev.base.transform = transform


def apply(root):
    prev.apply(root)
    print("G73 resident scratch, prefix restore, SIMD lookup and verified draft feedback installed")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root", type=Path)
    apply(cli.parse_args().root)
