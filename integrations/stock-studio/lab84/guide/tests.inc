void bench();
using State = sampling::SamplerState;
using Row = hipk::NearRow;
using Stats = CoupledPicker::GuidedStats;
using Picker = decltype(&PickNear);
using Id = std::optional<int>;

State state(int variant, unsigned minimum = 0) {
  State s;
  auto budget = std::make_shared<sampling::ReasoningBudget>();
  budget->opener = 34;
  budget->forced = {35};
  budget->ends = {35};
  auto blank = std::make_shared<std::vector<bool>>(60000);
  (*blank)[1] = true;
  budget->blank = blank;
  if (variant == 3) budget->tokens = 2;
  if (variant == 4) budget->forced.push_back(36);
  s.config_.reasoning_budget = budget;
  if (variant >= 5) {
    auto constraint = std::make_shared<sampling::TokenConstraint>();
    constraint->vocabulary->minimum = minimum;
    if (variant == 6) constraint->grammar->force_at = 1;
    if (variant == 7) constraint->grammar->force_at = 2;
    s.config_.constraint = constraint;
  }
  if (variant == 8) {
    s.config_.temperature = .65F;
    s.config_.min_p = .1F;
  }
  s.StartReasoning();
  return s;
}

struct PickResult {
  Id id{};
  std::vector<unsigned> calls;
  size_t queries = 0;
  int failure = 0;
  bool operator==(const PickResult&) const = default;
};

PickResult pick(Picker fn, const Row& r, const State& s, int fault = 0) {
  const auto g = NemoChonkGuided(s, Config::kVocab).value();
  Stats stats{};
  sampling::Trace trace{{}, fault};
  sampling::trace84 = &trace;
  PickResult result{};
  try {
    result.id = fn(g, r, ScreenWindow(g.screen), 130000, s, stats);
  } catch (sampling::QueryError&) {
    result.failure = 1;
  } catch (const sampling::NonfiniteLogits&) {
    result.failure = 2;
  }
  sampling::trace84 = nullptr;
  result.calls = std::move(trace.calls);
  result.queries = stats.queries;
  assert(result.queries == result.calls.size());
  return result;
}

void compare_picks() {
  std::mt19937 rng(806084);
  int cases = 0, faults = 0, overflows = 0, denied = 0;
  Row r{};
  for (int n : {0, 1, 2, 3, 7, 8, 9, 17, 31, 32, 33, 63, 64, 65, 257, 1023, 1024, 1025}) {
    r.count = n;
    for (int trial = 0; trial < 18; ++trial) {
      r.max = trial == 1 ? INFINITY : trial == 2 ? NAN : 1.F;
      for (int i = 0; i < std::min(n, hipk::kNearCap); ++i) {
        r.ids[i] = static_cast<int>(rng() % 80);
        r.values[i] = trial < 5 ? (i%2 ? -0.F : 0.F) : static_cast<float>(rng()%8)/8;
      }
      for (int variant : {0, 5, 8})
        for (unsigned floor : {0u, 40u, 79u, 100u}) {
          const State s = state(variant, floor);
          for (int fault : {0, 1, 2, 5, 17}) {
            const auto one = pick(PickNear, r, s, fault);
            const auto two = pick(PickNear84, r, s, fault);
            assert(one == two);
            if (n > hipk::kNearCap && std::isfinite(r.max)) {
              assert(!one.id && one.calls.empty());
              ++overflows;
            }
            faults += one.failure == 1;
            denied += !one.id && one.calls.size() > 0 && !one.failure;
            ++cases;
          }
        }
    }
  }
  // An ID can occur twice with equal scores. Repeated queries must survive.
  r = {};
  r.count = 4;
  r.ids[0] = 18; r.ids[1] = 4; r.ids[2] = 4; r.ids[3] = 9;
  for (auto fn : {PickNear, PickNear84}) {
    auto result = pick(fn, r, state(5, 5));
    assert(result.id == 9 && result.calls == std::vector<unsigned>({4,4,9}));
  }
  assert(faults && denied && overflows);
  std::printf("near cases=%d faults=%d denied=%d overflow=%d\n", cases, faults, denied, overflows);
}

struct Seen {
  std::vector<int> rows, emitted;
  std::vector<unsigned> positions, history, queries;
  int mode, accepted, depth;
  size_t proposed, followed, unproven, target_queries;
  bool operator==(const Seen&) const = default;
};

Seen execute84(Engine& e, const State& setup, int current, int scenario,
               std::span<const unsigned> stops, bool exact) {
  static const nemochonk::text::Tokenizer tok{};
  State target = setup;
  target.Accept(current);  // the real runner accepts its anchor before making both copies
  const auto rule = NemoChonkGuided(target, Config::kVocab).value();
  GuidedDrafting guide{rule, target, &tok};
  if (e.policy == 2)
    e.plan = Plan84::prepare(guide, exact ? std::optional{stops} : std::nullopt);
  const auto is_stop = [&](int id) {
    return std::ranges::find(stops, static_cast<unsigned>(id)) != stops.end();
  };
  Seen seen{};
  Session s;
  sampling::Trace trace;
  sampling::trace84 = &trace;
  Engine::Cost79 cost;
  cost.trace = true;
  Engine::Solo79 scope(e, &cost);
  auto predict = [&](const float*, std::span<const int> rows, int mode, const unsigned* pos) {
    seen.positions.assign(pos, pos+rows.size());
    Row near[8]{};
    for (size_t i = 0; i < rows.size(); ++i) {
      Row& r = near[i];
      int winner = i+1 < rows.size() ? rows[i+1] : 9876;
      if (scenario == 0) winner = 123;
      if (scenario == 1 && i == 0) winner = 0;
      if (scenario == 2 && mode && int(i) == mode-1) winner = rows[3];
      r.count = scenario == 3 ? 1025 : 3;
      r.max = 1;
      r.ids[0] = 12; r.ids[1] = 155; r.ids[2] = winner;
      r.values[2] = 1;
    }
    CoupledPicker picker;
    picker.input = near;
    auto fn = e.policy == 1 ? GuidedPredict : GuidedPredict84;
    auto output = fn(0, picker, rule, nullptr, rows, mode, pos, target, is_stop, &seen.followed);
    seen.unproven = picker.stats.unproven;
    seen.target_queries = picker.stats.queries;
    return output;
  };
  const auto result = RunNemoChonkTreeStep(e, s, current, nullptr, nullptr, &guide, e.limit, {},
      [](size_t n) { assert(n && n<=8); }, predict, is_stop);
  sampling::trace84 = nullptr;
  seen.queries = std::move(trace.calls);
  seen.rows = result.rows;
  seen.emitted = result.emitted;
  seen.mode = result.mode;
  seen.accepted = result.accept_row;
  seen.proposed = result.draft_count;
  seen.depth = e.calls;
  seen.history = target.history_;
  assert(seen.rows == e.verified && seen.mode == e.branch && seen.accepted == e.accepted);
  assert(e.computed == e.calls && cost.guided81 == bool(e.calls));
  return seen;
}

void guard_checks() {
  assert(DraftAcceptance(1.F, 0.F, false) >= .82F);
  auto s = state(0);
  assert(!s.ForcedToken());
  s.Accept(1);
  assert(!s.ForcedToken());
  s.Accept(34);
  assert(s.ForcedToken() == 35 && !s.AllowsToken(42) && s.AllowsToken(35));
  s.Accept(35);
  s.Accept(34);
  assert(!s.ForcedToken());
  State text = state(0);
  text.Accept(42);
  text.Accept(34);
  assert(!text.ForcedToken());
  const auto rule = NemoChonkGuided(text, Config::kVocab).value();
  assert(!Plan84::prepare({rule, text, nullptr}, std::nullopt).enabled);
  assert(Plan84::prepare({rule, text, nullptr}, std::span<const unsigned>{}).enabled);
  for (int i=0; i<4; ++i) {
    auto altered = text;
    if (i==0) altered.config_.logprobs=1;
    if (i==1) altered.config_.temperature=.5F;
    if (i==2) altered.config_.repeat_penalty=.95F;
    if (i==3) altered.config_.reasoning_budget.reset();
    assert(!NemoChonkGuided(altered, Config::kVocab));
    assert(!Plan84::prepare({rule, altered, nullptr}, std::span<const unsigned>{}).enabled);
  }
}

void trees() {
  struct Count {int cases=0, heads=0, groups=0;};
  Count counts[9]{};
  int branch[3]{}, forced = 0, unknown = 0, stopped = 0;
  for (int variant=0; variant<9; ++variant) {
    const auto setup = state(variant, variant==5 ? 1734 : 0);
    const int anchor = variant==1 ? 1 : variant==2 || variant==4 ? 34 : 42;
    for (int shape=0; shape<20; ++shape)
      for (int limit=4; limit<=8; ++limit)
        for (int scenario=0; scenario<5; ++scenario)
          for (int stop=-1; stop<3; ++stop)
            for (bool exact : {false,true}) {
              Engine a(shape,limit,stop,1,false), b(shape,limit,stop,2,false);
              const unsigned second = scenario==1 ? 35u : scenario==2 && !shape ? 1732u : 59999u;
              const unsigned stops[] = {0, second};
              if (variant == 1 && scenario==4) a.trigger = b.trigger = 34;
              const auto ref = execute84(a, setup, anchor, scenario, stops, exact);
              const auto got = execute84(b, setup, anchor, scenario, stops, exact);
              assert(ref == got && a.handoffs == a.calls && b.handoffs <= a.handoffs);
              for (int i=0; i<a.calls; ++i)
                assert(a.slots[i].input==b.slots[i].input && a.slots[i].ids==b.slots[i].ids &&
                       a.slots[i].logits==b.slots[i].logits);
              if (!exact || variant>=3)
                assert(!b.plan.enabled && b.handoffs == a.handoffs);
              if (!exact) {
                ++unknown;
                continue;
              }
              if (variant == 2 && second == 35) {
                assert(b.calls == 1);
                ++stopped;
              }
              if (variant == 6 && limit>=5) {
                assert(!b.calls && got.rows.at(1)==500 && got.rows.at(2)==501);
                ++forced;
              }
              ++branch[got.mode];
              auto& c=counts[variant];
              ++c.cases; c.heads+=a.calls; c.groups+=b.handoffs;
            }
  }
  assert(branch[0] && branch[1] && branch[2] && forced && stopped);
  for (int i=0; i<9; ++i) {
    const auto& c=counts[i];
    assert(i>=3 || c.groups<c.heads);
    std::printf("variant=%d cases=%d heads=%d groups=%d\n",i,c.cases,c.heads,c.groups);
  }
  std::printf("trees unknown_stop=%d forced=%d stopped=%d modes=%d,%d,%d\n",
              unknown,forced,stopped,branch[0],branch[1],branch[2]);
}

// Include the only stop beyond the common 64-entry boundary. A control
// with that same slot changed must actually compute the next head.
void late_stop84() {
  int count=0;
  for (int n : {1, 63, 64, 65, 66, 257, 1025})
    for (bool exact : {false,true})
      for (bool forced : {false,true})
        for (bool hit : {false,true}) {
          std::vector<unsigned> stops;
          for (int i=0; i<n; ++i) stops.push_back(30000u+i);
          if (hit) stops.back() = forced ? 35u : 1732u;
          const auto setup=state(forced?2:0);
          const int anchor=forced?34:42;
          Engine a(0,8,-1,1,false), b(0,8,-1,2,false);
          if (!forced) a.trigger = b.trigger = 1732;
          const auto ref=execute84(a,setup,anchor,2,stops,exact);
          const auto got=execute84(b,setup,anchor,2,stops,exact);
          assert(ref==got && a.calls==b.calls);
          assert(hit ? b.calls==1 : b.calls>1);
          assert(!exact || hit || b.handoffs<b.calls);
          ++count;
        }
  std::printf("late_stop=%d\n",count);
}

int main(int argc, char**) {
  late_stop84();
  guard_checks();
  compare_picks();
  trees();
  if (argc>1) bench();
}
