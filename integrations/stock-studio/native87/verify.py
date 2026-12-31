"""Nano G87: scope counters and the exact single-row path to a locked decode."""
from hashlib import sha256
from pathlib import Path
import sys

BASE = Path("src/models/nemochonk_nano")
PINS = {
    "engine.hpp": "3d1b24884de110b22cc5d341707170d0677b853721be5845da8a4913a593c97e",
    "engine.cpp": "625b201ee0e05952289cf578be91b55e753a54389d19b1e6db48452595f7d5c1",
    "runner.cpp": "14984a83748b6996a506314a789877d334dc35982834daf513bb399209f16813",
    "speculative.cpp": "e4a51174440d8b5bda7a1d804b3225ce842832c9b5c06d8c2ea0eff9ab0370c5",
    "speculative.hpp": "2f95c351b260951df6adc5a3fa6709ee4642fb5400b8700a604f5bb5b7083e9c",
}

COST = r"""
    // Independent of the proposal counters. A draft launch can produce zero
    // proposals. Never turn a missing GPU interval into a measured zero.
    const char* cause87 = "none";
    int calls87 = 0, target87 = 0, listed87 = 0, offered87 = 0, chosen87 = 0;
    int p87 = -1, winner87 = 0, drawn87 = 0, fallback87 = 0;
    int carry87 = 0, saved87 = 0, marks87 = 0, trunk87 = -1, projection87 = -1;
    long long sync87 = 0, select87 = 0, draw87 = 0;
    struct DrawScope87 {
      Cost79* cost;
      Clock::time_point start{};
      explicit DrawScope87(Cost79* c) : cost(c && c->trace ? c : nullptr) {
        if (cost) start = Clock::now();
      }
      ~DrawScope87() {
        if (cost) cost->draw87 += Us(Clock::now() - start);
      }
    };
    Clock::time_point target_start87{};
    long long target_us87 = -1;
    static bool Retain87(float p) {
      // Only for the already-computed first draft. No draw has taken place.
      static const bool test = [] {
        const auto* v = std::getenv("OWNGUFO_MTP87");
        return v && std::string_view(v) == "1";
      }();
      return test && p > 0.20F && p <= 0.30F;
    }
    void Report87(const char* label, std::size_t proposed, std::size_t accepted,
                  long long round_us) const {
      if (!trace) return;
      std::fprintf(stderr,
          "event=nano_step87 source=%s cause=%s proposals=%zu accepted=%zu "
          "calls=%d rows=%d p_milli=%d offered=%d kept=%d candidates=%d "
          "winner=%d compact=%d full=%d round_us=%lld draft_us=%lld target_us=%lld "
          "trunk_us=%d head_us=%d picker_us=%lld list_us=%lld draw_us=%lld wait_saved=%d\n",
          label, cause87, proposed, accepted, calls87, target87, p87, offered87,
          chosen87, listed87, winner87, drawn87, fallback87, round_us, Us(draft),
          target_us87, trunk87, projection87, sync87, select87, draw87, saved87);
    }
"""

EVENTS = r"""
// The final event has already completed when SettleAll returns. Do not insert
// another stream synchronization, or rely on CPU enqueue time as GPU time.
void Engine::Mark87(int i) {
  auto* cost = solo79_;
  if (!cost || !cost->trace || !profile87_[0] || cost->marks87 != i) return;
  Check(hipEventRecord(profile87_[i], stream_), "Nano profile event");
  ++cost->marks87;
}

void Engine::Read87() {
  auto* cost = solo79_;
  if (!cost || !cost->trace || cost->marks87 != 3) return;
  float trunk = 0, head = 0;
  Check(hipEventElapsedTime(&trunk, profile87_[0], profile87_[1]), "Nano trunk timing");
  Check(hipEventElapsedTime(&head, profile87_[1], profile87_[2]), "Nano head timing");
  if (!(trunk >= 0 && head >= 0 && trunk < 1000000 && head < 1000000)) return;
  cost->trunk87 = static_cast<int>(trunk * 1000.0F + 0.5F);
  cost->projection87 = static_cast<int>(head * 1000.0F + 0.5F);
}

"""

FRONTIER = r"""  // The verifier takes ForwardToken when no draft was produced. Previously
  // this paid for ArgmaxHost and then downloaded all 262144 logits to sample.
  // Cache only the current bounded raw list, never a distribution or RNG.
  auto* cost87 = e.solo79_;
  if (cost87 && sampled_ && filtered_ && filtered_->linear86 && !coupled_ &&
      !guided_ && !s.logits_screened() && VocabularySize() == kVocabRow) {
    static const bool compact87 = [] {
      const auto* v = std::getenv("OWNGUFO_DENSE87");
      return !v || std::string_view(v) != "1";
    }();
    if (compact87) {
      const hipk::NearRule rule{.window = filtered_->window, .inv_t = 0};
      const auto start87 = cost87->trace ? Engine::Cost79::Clock::now() : Engine::Cost79::Clock::time_point{};
      const auto* near87 = shared_->picker().Near(
          e.stream(), s.logits(), static_cast<std::uint32_t>(kVocabRow), {&rule, 1});
      e.CheckedCompletion86("single-row candidate read");
      if (cost87->trace)
        cost87->sync87 += Engine::Cost79::Us(Engine::Cost79::Clock::now() - start87);
      const auto list87 = cost87->trace ? Engine::Cost79::Clock::now() : Engine::Cost79::Clock::time_point{};
      auto row = MakeListedRow(*near87, true);
      if (cost87->trace)
        cost87->select87 += Engine::Cost79::Us(Engine::Cost79::Clock::now() - list87);
      if (row.whole && !row.top.empty() && row.winner86 >= 0 &&
          static_cast<std::size_t>(row.winner86) < kVocabRow) {
        const auto winner = static_cast<sampling::TokenId>(row.winner86);
        cost87->winner87 = 1;
        cost87->listed87 = static_cast<int>(row.top.size());
        frontier87_ = std::move(row);
        return winner;
      }
    }
  }
"""

SAMPLE = r"""sampling::TokenId NemoChonkTargetExecutor::SampleLastLogits(
    sampling::SamplerState& sampler) {
  auto* cost87 = shared_->engine().solo79_;
  Engine::Cost79::DrawScope87 drawing87(cost87);
  auto row = std::exchange(frontier87_, std::nullopt);
  if (cost87 && cost87->winner87 && row && filtered_ && filtered_->linear86 &&
      sampled_ && !coupled_ && !guided_ && !pending_) {
    if (const auto target = ListedTarget83(sampler, *filtered_, *row)) {
      cost87->drawn87 = 1;
      return target->Sample(sampler.mutable_rng_state());
    }
  }
  if (cost87) cost87->fallback87 = 1;
  return ISpeculativeTargetExecutor::SampleLastLogits(sampler);
}

"""


def apply(root):
    paths = {k: root / BASE / ("nemochonk_" + k) for k in PINS}
    src = {k: p.read_text(encoding="utf-8") for k, p in paths.items()}
    for key, pin in PINS.items():
        if sha256(src[key].encode()).hexdigest() != pin:
            raise ValueError("G87 verify input drift " + key)

    def edit(key, old, new):
        if src[key].count(old) != 1:
            raise ValueError((key, old))
        src[key] = src[key].replace(old, new)

    def before(k, anchor, code):
        edit(k, anchor, code + anchor)

    h, c, r, s, sh = tuple(PINS)
    edit(h, "  // Never poll, add device events or retain pointers to a finished request.",
         "  // G87 GPU event intervals are separate and only enabled for profile runs.")
    before(h, "    int listed86 =", COST)
    before(h, "      if (!trace || passes != 1) return;", "      Report87(label, proposed, accepted, round_us);\n")
    before(h, "  void CheckedCompletion86(", "  void Read87();\n  void Mark87(int i);\n")
    before(h, "  hipEvent_t cancel_ev_", "  hipEvent_t profile87_[3]{};\n")
    before(c, "  for (auto ev : {cancel_ev_[0]", """  for (auto ev : profile87_)
    if (ev) (void)hipEventDestroy(ev);
""")
    before(c, "    for (auto& ev : e->cancel_ev_)", """    const auto* profile87 = std::getenv("OWNGUFO_PROFILE87");
    if (profile87 && std::string_view(profile87) == "1" && ::gufo::hip::strict68::Enabled())
      for (auto& ev : e->profile87_)
        Check(hipEventCreate(&ev), "Nano profile events");
""")
    before(c, "void Engine::Verify(Session&", EVENTS)
    before(c, "  if (inline79) {\n    hipk::EmbedVerify79", """  const bool measure87 = solo79_ && solo79_->trace && solo79_->target87 == rows &&
                         !sc.prefill && !sc.captures && rows == logit_rows;
  if (measure87) Mark87(0);
""")
    anchor = """    Head(sc, sc.xh + static_cast<std::size_t>(r0) * C::kEmbd, logits_out,
         logit_rows, sc.screen);"""
    edit(c, anchor, "    if (measure87) Mark87(1);\n" + anchor + "\n    if (measure87) Mark87(2);")
    before(c, "  sc.log = verify_logged_ = rows > 1;", """  if (solo79_ && solo79_->trace) {
    solo79_->target87 = rows;
    solo79_->target_start87 = solo79_->verify_start;
  }
""")
    before(r, "          cost79.Settled();", """          if (cost79.trace && cost79.target87) {
            cost79.target_us87 = Engine::Cost79::Us(Engine::Cost79::Clock::now() - cost79.target_start87);
            access_->engine->Read87();
          }
""")
    # Account for steps which do not enter the speculative branch at all.
    before(r, "      return g::TextModelRunner::DecodeStep(state, max_tokens, sampler);",
           r"""      if (NanoFeedback73::Measure())
        std::fprintf(stderr, "event=nano_direct87 reason=%s\n",
                     !spec_ ? "disabled" : max_tokens < 2 ? "budget" : "guided");
""")
    before(r, "        Advance(st, step.selections.front().token);",
           r"""        if (NanoFeedback73::Measure())
          std::fprintf(stderr, "event=nano_direct87 reason=context\n");
""")
    before(sh, "    sampled_ = sampled;", "    frontier87_.reset();\n")
    before(sh, "  std::optional<Pending> pending_;", "  std::optional<ListedRow> frontier87_;\n")
    before(sh, "  void SetSampled(", "  sampling::TokenId SampleLastLogits(sampling::SamplerState& sampler) override;\n")
    before(s, "  BeginPass(pos, 1);", "  frontier87_.reset();\n")
    before(s, "  e.Decode(s, std::span<const std::int32_t>(&id, 1), nullptr);", """  if (e.solo79_ && e.solo79_->trace) {
    e.solo79_->target87 = 1;
    e.solo79_->target_start87 = Engine::Cost79::Clock::now();
  }
""")
    before(s, "  return RowPredictions(s.logits(), {&id, 1}, pos).front();", FRONTIER)
    before(s, "void NemoChonkTargetExecutor::SaveState(", SAMPLE)
    before(s, "  const auto* near = shared.picker().Near(", """  auto* timer87 = shared.engine().solo79_;
  const bool measured87 = timer87 && timer87->trace;
  const auto t87 = measured87 ? Engine::Cost79::Clock::now() : Engine::Cost79::Clock::time_point{};
""")
    before(s, "  for (auto* x : executors)\n    if (lists(*x))", """  const auto end87 = measured87 ? Engine::Cost79::Clock::now() : Engine::Cost79::Clock::time_point{};
  if (measured87) timer87->sync87 += Engine::Cost79::Us(end87 - t87);
""")
    edit(s, "        x->listed_.push_back(MakeListedRow(*near++, x->filtered_->linear86));\n      }",
         """        x->listed_.push_back(MakeListedRow(*near++, x->filtered_->linear86));
        if (measured87) timer87->listed87 += static_cast<int>(x->listed_.back().top.size());
      }
  if (measured87) timer87->select87 += Engine::Cost79::Us(Engine::Cost79::Clock::now() - end87);""")
    before(s, "  // MTP row position - 1 needs", """  if (e.solo79_) e.solo79_->cause87 = "state";
""")
    before(s, "  const auto at_most = [&](int depth)", """  if (e.solo79_) e.solo79_->cause87 = room && max_tokens ? "planner" : "budget";
""")
    before(s, "    // A lane left out of a step drafts no further.", """    if (n == 1 && e.solo79_) ++e.solo79_->calls87;
""")
    edit(s, "        if (!drawn[j] || !planner.Worth(i, p)) {", """        auto* cost87 = n == 1 && d == 0 ? e.solo79_ : nullptr;
        const bool worth87 = drawn[j] && planner.Worth(i, p);
        if (cost87) {
          cost87->cause87 = drawn[j] ? (worth87 ? "draft" : "worth") : "invalid";
          if (std::isfinite(p) && p >= 0 && p <= 1)
            cost87->p87 = static_cast<int>(p * 1000.0F + 0.5F);
          cost87->offered87 = int(drawn[j] && !worth87);
        }
        // Scope to a single active sampler with one free verifier slot or more.
        // Never discard an already drawn proposal. Draw and verify it normally.
        const bool keep87 = cost87 && cost87->offered87 && shared_->batch_sessions() == 1 &&
                            most[i] > 0 && Engine::Cost79::Retain87(p);
        if (keep87) cost87->chosen87 = 1;
        if (!worth87 && !keep87) {""")
    # After MtpDraftLanes synchronizes including TakeWaitError, only CPU
    # planning runs up to the first BeginPass (one serialized slot).
    edit(s, "  if (!top_ready81 || pending_ || !shared_->pending_.empty())\n    shared_->SettleAll();",
         """  auto* cost87 = shared_->engine().solo79_;
  const bool ready87 = cost87 && std::exchange(cost87->carry87, 0) == 1;
  if ((!top_ready81 && !ready87) || pending_ || !shared_->pending_.empty())
    shared_->SettleAll();
  else if (ready87)
    cost87->saved87 = 1;""")
    edit(c, '  Synchronize("draft pick");\n  if (cost79) cost79->EndDraft();',
         """  Synchronize("draft pick");
  if (n == 1 && solo79_ && Cost79::Fast81()) solo79_->carry87 = 1;
  if (cost79) cost79->EndDraft();""")
    before(r, "            result = st.verifier->VerifyStep(", """            if (budget == 1) cost79.cause87 = "budget";
""")
    edit(h, "          label, cause87, proposed,", """          target87 == 1 && !proposed && !calls87 && std::string_view(cause87) == "budget"
              ? "direct" : label, cause87, proposed,""")
    anchor = "  const auto target = ListedDistribution(row, sampler);"
    if src[s].count(anchor) != 2:
        raise ValueError("G87 draw paths")
    src[s] = src[s].replace(anchor, "  Engine::Cost79::DrawScope87 drawing87(shared_->engine().solo79_);\n" + anchor)
    for k, p in paths.items():
        p.write_bytes(src[k].encode())
    print("G87 target-only sampler, paid MTP experiment and profile installed")


if __name__ == "__main__":
    apply(Path(sys.argv[1]))
