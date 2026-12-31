"""G88 single-slot sampled MTP probe. Pins are checked by the overlay driver."""
from pathlib import Path


def apply(root: Path):
    base = root / "src/models/nemochonk_nano"
    h, s, r = ("engine.hpp", "speculative.cpp", "runner.cpp")
    paths = {k: base / ("nemochonk_" + k) for k in (h, s, r)}
    src = {k: p.read_text(encoding="utf-8") for k, p in paths.items()}

    def edit(key, old, new):
        if src[key].count(old) != 1:
            raise ValueError(f"G88 MTP anchor {key} {old!r}")
        src[key] = src[key].replace(old, new)

    def before(key, old, new):
        edit(key, old, new + old)

    before(h, "#include <array>", "#include <algorithm>\n")
    before(h, "class Engine {", Path(__file__).with_suffix(".inc").read_text(encoding="utf-8"))
    before(h, '    const char* cause87 = "none";', """    std::unique_ptr<Mtp88> mtp88;
    const char* boundary88 = "limit";
""")
    before(r, '            if (budget == 1) cost79.cause87 = "budget";', """            if (solo79 && Mtp88::Requested() != Mtp88::Off)
              cost79.boundary88 = budget == max_tokens - 1 ? "budget" : "context";
""")
    before(r, """          spec_->Abandon();
          SettleEngine();
          st.pending.reset();""", """          if (cost79.mtp88) cost79.mtp88->Report(0, 0, 0, false, true);
""")
    edit(r, """                                     step.selections.size());
      }
    }
    sampler.CopyDrawStateFrom(working);""", """                                     step.selections.size());
        if (cost79.mtp88)
          cost79.mtp88->Report(step.draft_tokens, step.draft_accepted_tokens,
                               step.selections.size(), step.stop);
      }
    }
    sampler.CopyDrawStateFrom(working);""")
    before(s, "  std::vector<std::optional<SampledDraftRow>> drawn;", """  static_assert(Mtp88::K == kSampledCandidates && Engine::kLookupDepth == 7 &&
                Engine::kMaxBatchRows >= 8);
  Mtp88* mtp88 = nullptr;
  if (n == 1 && e.solo79_ && jobs[0].sampled && requests[0].sampler &&
      shared_->batch_sessions() == 1 && proposals[0].tokens.empty() &&
      Mtp88::Requested() != Mtp88::Off) {
    auto& cost = *e.solo79_;
    const auto mode = Mtp88::Eligible(requests[0].sampler->config())
        ? Mtp88::Requested() : Mtp88::Observe;
    if (cost.trace || mode != Mtp88::Observe) {
      const auto* reason = most[0] == 0 ? "state" :
          most[0] == Engine::kLookupDepth ? "limit" : cost.boundary88;
      cost.mtp88 = std::make_unique<Mtp88>(mode, cost.trace, most[0], reason);
      mtp88 = cost.mtp88.get();
    }
  }
""")
    edit(s, "    const auto live = planner.Next();", """    auto live = planner.Next();
    if (mtp88) {
      if (mtp88->calls != mtp88->draws || !mtp88->Next(!live.empty())) break;
      if (live.empty()) live.push_back(0);
    }""")
    edit(s, "        if (!worth87 && !keep87) {", """        bool keep88 = false;
        if (mtp88) {
          const auto history88 = sessions.front()->history();
          keep88 = mtp88->Offer(drawn[j] ? &*drawn[j] : nullptr, lane_ids,
              lane_vals, p, worth87, keep87, *requests[i].sampler, history88,
              history88.size() == requests[i].position);
        }
        if (!worth87 && !keep87 && !keep88) {""")
    before(s, "        planner.Add(i, p, true);",
           """        if (mtp88) mtp88->Draw(proposals[i].tokens.back(), p);
""")
    before(s, "      cost87->drawn87 = 1;", """      if (cost87->mtp88) cost87->mtp88->TargetRow(0, &*target, sampler);
""")
    before(s, "  if (cost87) cost87->fallback87 = 1;", """  if (cost87 && cost87->mtp88)
    cost87->mtp88->TargetRow(0, static_cast<const ListedDraw85*>(nullptr), sampler);
""")
    for category in ("bonus_compact86", "compact86"):
        before(s, "  if (auto* cost = shared_->engine().solo79_)\n    ++(target ? cost->" + category,
               """  if (auto* cost88 = shared_->engine().solo79_; cost88 && cost88->mtp88)
    cost88->mtp88->TargetRow(row, target ? &*target : nullptr, sampler);
""")
    for key, path in paths.items():
        path.write_bytes(src[key].encode("utf-8"))
