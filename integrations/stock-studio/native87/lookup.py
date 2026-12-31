"""Install the optional Nano short-copy planner in a disposable G86 tree."""
from hashlib import sha256
from pathlib import Path
import sys

BASE = Path("src/models/nemochonk_nano")
PINS = {
    "speculative.cpp": "a6c1eb00f2ce98c97fed110bf9f2b49e748425db4fddcb7697ec31b70b6bbb37",
    "speculative.hpp": "581578694c97d1d9c64bdba8f3e035bc0d23f647d3e248a0e79050c01a38d5ab",
    "runner.cpp": "479cab931967ef2304832957b29b95738fe77d13785da4c444b72d24d008769e",
}


def apply(root):
    paths = {k: root / BASE / ("nemochonk_" + k) for k in PINS}
    src = {k: p.read_text(encoding="utf-8") for k, p in paths.items()}
    for key, pin in PINS.items():
        if sha256(src[key].encode()).hexdigest() != pin:
            raise ValueError("G87 lookup requires pinned G86 " + key)

    def edit(key, old, new):
        if src[key].count(old) != 1:
            raise ValueError("G87 lookup anchor " + old)
        src[key] = src[key].replace(old, new)

    h, cpp, runner = "speculative.hpp", "speculative.cpp", "runner.cpp"
    policy = Path(__file__).with_suffix(".inc").read_text(encoding="utf-8")
    edit(h, "#include <chrono>", "#include <algorithm>\n#include <chrono>")
    anchor = "// Per slot. The verifier retains"
    edit(h, anchor, policy + "\n" + anchor)
    edit(h, "  void Start(bool greedy) {", """  Lookup87 lookup87;
  void Start(bool greedy, bool allow87) {
    lookup87.Start(allow87);""")
    edit(h, "    if (Measure()) start =", "    if (Measure() || lookup87.step.active) start =")
    edit(h, "std::size_t accepted, const Engine::Cost79& cost79) {",
         "std::size_t accepted, const Engine::Cost79& cost79, std::size_t emitted87) {")
    edit(h, "    if (Measure()) {\n      const auto us =", """    if (Measure() || lookup87.step.active) {
      const auto us =""")
    edit(h, "      const char* label = source", """      lookup87.Finish(source == Source::Lookup, source == Source::Mtp,
                      proposed, accepted, emitted87, static_cast<long long>(us), Measure());
      if (!Measure()) return;
      const char* label = source""")
    edit(runner, "(cost79.conditional84 || working.config().can_use_unmodified_argmax()));",
         """(cost79.conditional84 || working.config().can_use_unmodified_argmax()),
              solo79 && !working.config().logprobs && !guided);""")
    edit(runner, "step.draft_accepted_tokens, cost79);",
         "step.draft_accepted_tokens, cost79,\n                                     step.selections.size());")
    edit(cpp, "    bool* beyond16k = nullptr) {",
         """    bool* beyond16k = nullptr, Lookup87* policy87 = nullptr) {
  static_assert(Engine::kDraftDepth == 3 && Engine::kLookupDepth == 7 &&
                Engine::kMaxVerifyRows == 8 && kLookupLong == 16 && kLookupMinMatch == 8);""")
    edit(cpp, "  const auto take =\n      std::min((best_len", "  auto take =\n      std::min((best_len")
    edit(cpp, "  if (beyond16k && take", """  if (policy87) {
    take = policy87->Choose(best_len, std::min(long_depth, n - best_end), take);
    if (!take) return {};  // Begin returns the normal MTP budget, before any draw.
  }
  if (beyond16k && take""")
    edit(cpp, "feedback73.Expansion(), &beyond16k);",
         """feedback73.Expansion(), &beyond16k,
                       e.solo79_ && shared_->batch_sessions() == 1
                           ? &feedback73.lookup87 : nullptr);""")
    anchor = "    // A lane left out of a step drafts no further."
    edit(cpp, anchor, """    if (n == 1 && e.solo79_)
      backends.front()->feedback73.lookup87.step.ran_mtp = true;
""" + anchor)
    for k, path in paths.items():
        path.write_bytes(src[k].encode())
        print("G87 lookup", k, sha256(src[k].encode()).hexdigest())


if __name__ == "__main__":
    apply(Path(sys.argv[1]))
