"""G84 Nano solo drafting. Apply once to a disposable G83 build tree."""
from hashlib import sha256
from pathlib import Path
import sys

BASE = Path("src/models/nemochonk_nano")
PINS = {
    "engine.hpp": "05a7fb56b55058499c088742e246fd44b9217f144e01e7531e0bf216695d5096",
    "speculative.hpp": "ff99ae29939d40d6c3d44cf909eac233fd4847c04cb03caa4fd077e8321722c2",
    "speculative.cpp": "8744d5cedf48c63301492ac46af37a7623c71479e61b13ff551ab6dcf585a428",
    "runner.cpp": "19f102fd0cd9869216154adb4d80d179f908b752ffb342e43b763b130fb346e2",
    "coupled.hpp": "2521138a75dd427695ef1146bd2c643a0528afe6323e4e53ad066a634d7c2e42",
    "coupled.cpp": "81ec946f6f59de1e778b6bfcba9e98381c2c10e207621de147b5da70b7bb808e",
}


def apply(root):
    paths = {k: root / BASE / ("nemochonk_" + k) for k in PINS}
    src = {k: p.read_text(encoding="utf-8") for k, p in paths.items()}
    for k, pin in PINS.items():
        if sha256(src[k].encode()).hexdigest() != pin:
            raise ValueError("G84 Nano decode input drift " + k)

    def edit(key, old, new):
        if src[key].count(old) != 1:
            raise ValueError("G84 Nano decode anchor " + old)
        src[key] = src[key].replace(old, new)

    # Move one bounded signal through the existing locked single-step scope.
    # No time measurements or device state are required for planner decisions.
    edit("engine.hpp", "    bool trace = false;", """    bool trace = false;
    int trend84 = 0, changed84 = 0;
    bool forced84 = false, conditional84 = false;""")
    edit("speculative.hpp", "in unmodified greedy mode.", "in the solo deterministic verifier.")
    edit("speculative.hpp", "  unsigned streak = 0;", """  unsigned streak = 0;
  int run84 = 0;""")
    edit("speculative.hpp", "    if (!greedy) streak = 0;", """    if (!greedy) {
      streak = 0;
      run84 = 0;
    }""")
    edit("speculative.hpp", "    eligible = false;", r"""    // Count only completed tree proposals, never forced continuations,
    // lookup copies, sampled draws, or the absence of a third proposal.
    if (!eligible || source != Source::Tree || cost79.forced84 || proposed < 2) {
      run84 = 0;
    } else if (accepted == proposed) {
      run84 = run84 > 0 ? 2 : 1;
    } else if (accepted < 2) {
      run84 = run84 < 0 ? -2 : -1;
    } else {
      run84 = 0;
    }
    eligible = false;""")
    edit("speculative.hpp", "      cost79.Report(", r"""      const bool copy84 = expanded && cost79.conditional84 && proposed > 3;
      if (copy84 || cost79.changed84)
        std::fprintf(stderr,
                     "event=nano_decode84 action=%s proposed=%zu accepted=%zu\n",
                     copy84 ? "copy" : cost79.changed84 > 0 ? "longer" : "shorter",
                     proposed, accepted);
      cost79.Report(""")
    edit("runner.cpp", """          st.drafter->feedback73.Start(::gufo::hip::strict68::Enabled() &&
              !coupled && !guided && !working.config().logprobs &&
              working.config().can_use_unmodified_argmax());""",
         """          cost79.conditional84 = coupled || guided;
          st.drafter->feedback73.Start(solo79 && !working.config().logprobs &&
              (cost79.conditional84 || working.config().can_use_unmodified_argmax()));
          cost79.trend84 = st.drafter->feedback73.run84 / 2;""")
    edit("speculative.cpp", "sampled || guide_ || coupled_ || shared_->batch_sessions() != 1",
         "sampled || shared_->batch_sessions() != 1")
    edit("coupled.hpp", "  [[nodiscard]] bool More() const;",
         """  [[nodiscard]] bool More() const;
  [[nodiscard]] bool More84(int trend) const;""")
    edit("coupled.cpp", "bool VerifyPlanner::More() const {", """bool VerifyPlanner::More() const {
  return More84(0);
}

bool VerifyPlanner::More84(int trend) const {""")
    edit("coupled.cpp", "  return reach_ * kNextDraft * kTokenCost > row + kDraftCost;",
         """  const float next = trend < 0 ? 0.5F : trend > 0 ? 0.7F : kNextDraft;
  return reach_ * next * kTokenCost > row + kDraftCost;""")
    edit("coupled.cpp", "    while (!forced && planner.More()) {",
         """    const auto more84 = [&]() {
      const bool base = planner.More();
      auto* solo = e.solo79_;
      if (!solo || !solo->trend84 || alts.size() < 2)
        return base;
      const bool next = planner.More84(solo->trend84);
      if (next != base) solo->changed84 = solo->trend84;
      return next;
    };
    while (!forced && more84()) {""")
    edit("coupled.cpp", "    if (!forced) {\n      const auto plan = planner.Choose();",
         """    if (forced && e.solo79_) e.solo79_->forced84 = true;
    if (!forced) {
      const auto plan = planner.Choose();""")
    edit("coupled.cpp", "  }\n  out.mode = mode;", """  } else if (e.solo79_) {
    e.solo79_->forced84 = true;
  }
  out.mode = mode;""")
    for k, p in paths.items():
        p.write_bytes(src[k].encode())
    print("G84 Nano per-slot solo draft planning and verified copy expansion installed")


if __name__ == "__main__":
    apply(Path(sys.argv[1]))
