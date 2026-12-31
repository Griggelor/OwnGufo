"""Install the single-slot Nano lookup experiment after the MTP overlay."""
from pathlib import Path


def apply(root: Path) -> None:
    base = root / "src/models/nemochonk_nano"
    files = {}

    def replace(name, anchor, change):
        path = base / ("nemochonk_" + name)
        if path not in files:
            files[path] = path.read_text(encoding="utf-8")
        if files[path].count(anchor) != 1:
            raise ValueError(f"G88 lookup anchor mismatch in {name}: {anchor!r}")
        files[path] = files[path].replace(anchor, change)

    header = "speculative.hpp"
    cpp = "speculative.cpp"
    marker = "// Per slot. The verifier retains the final say"
    replace(header, marker, Path(__file__).with_suffix(".inc").read_text(encoding="utf-8") + "\n" + marker)
    replace(header, "  Lookup87 lookup87;", "  Lookup87 lookup87;\n  Lookup88 lookup88;")
    replace(header, "    lookup87.Start(allow87);", """    lookup87.Start(allow87);
    lookup88.Start(allow87, Measure(), lookup87.step.active);""")
    replace(header, "if (Measure() || lookup87.step.active) start",
            "if (Measure() || lookup87.step.active || lookup88.active) start")
    replace(cpp, "Lookup87* policy87 = nullptr) {",
            "Lookup87* policy87 = nullptr,\n    Lookup88* probe88 = nullptr, bool sampled88 = false) {")
    marker = "  const auto [best_len, best_end] = Find81<kLookupMaxMatch>(history, current, depth);"
    replace(cpp, marker, """  const auto started88 = probe88 && probe88->trace ? Lookup88::Clock::now()
                                                     : Lookup88::Clock::time_point{};
""" + marker + """
  if (probe88) {
    if (probe88->trace) probe88->p.search_ns = Lookup88::Ns(started88);
    if (probe88->Choose(history, static_cast<std::int32_t>(current), depth,
                        best_len, best_end, sampled88))
      return {};
  }""")
    replace(cpp, "? &feedback73.lookup87 : nullptr);", """? &feedback73.lookup87 : nullptr,
                       e.solo79_ && shared_->batch_sessions() == 1 &&
                               (feedback73.lookup88.trace || feedback73.lookup88.active)
                           ? &feedback73.lookup88 : nullptr, sampled);""")
    marker = "        st.drafter->feedback73.Finish(step.draft_tokens,"
    replace("runner.cpp", marker, """        auto& fb88 = st.drafter->feedback73;
        if (fb88.lookup88.trace || fb88.lookup88.active)
          fb88.lookup88.Report(st.session().history(), step, st.pending,
                               fb88.source == NanoFeedback73::Source::Lookup,
                               cost79.calls87 > 0, fb88.start);
""" + marker)
    for path, source in files.items():
        path.write_bytes(source.encode("utf-8"))
