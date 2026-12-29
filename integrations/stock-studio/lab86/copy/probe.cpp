// CPU harness. run.py extracts the pinned tree, predictor interfaces and lookup.
#include <algorithm>
#include <bit>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <functional>
#include <numeric>
#include <optional>
#include <random>
#include <span>
#include <stdexcept>
#include <vector>
#if defined(LAB_SCALAR)
#undef __SSE2__
#undef _M_X64
#elif defined(__SSE2__) || defined(_M_X64)
#include <emmintrin.h>
#else
#error The SSE2 comparison requires x86-64.
#endif

using Tokens = std::vector<std::int32_t>;
using History = std::span<const std::int32_t>;

void Expect(bool ok, const char* message) {
  if (!ok)
    throw std::runtime_error(message);
}

namespace sampling {
using TokenId = std::uint32_t;
// Stateful constraint: reject a specific candidate only at its specified offset.
struct SamplerState {
  int at = 0, reject = -1;
  bool AllowsToken(TokenId id) const {
    return at != reject || id != static_cast<TokenId>(100 + at);
  }
  std::optional<TokenId> ForcedToken() const { return {}; }
  void Accept(TokenId id) {
    Expect(AllowsToken(id), "forbidden draft accepted");
    ++at;
  }
};
}  // namespace sampling
namespace nemochonk::text {
struct Tokenizer {
  Tokens forced;
};
}  // namespace nemochonk::text

struct CoupledSampling {};
struct Guided {
  unsigned vocab = 65536;
  const CoupledSampling* coupled = nullptr;
};
struct GdpRowLog {};
#include "replay.inc"
#include "types.inc"
#include "search.inc"

CoupledDraft CoupledDraftPick(const int*, const float*, int, unsigned, const CoupledSampling&) {
  throw std::logic_error("coupled sampling outside this probe");
}

Tokens GuidedForced(const sampling::SamplerState&, const nemochonk::text::Tokenizer& tok,
                    std::size_t limit) {
  return {tok.forced.begin(), tok.forced.begin() + std::min(limit, tok.forced.size())};
}

struct Session {
  Tokens log;
  std::size_t mtp = 0;
  bool complete = true;
  std::size_t position() const { return log.size(); }
  std::size_t mtp_rows() const { return mtp; }
  History history() const { return complete ? History(log) : History{}; }
};

struct Engine {
#include "limits.inc"
  std::size_t capacity = 131072, begun = 0;
  int heads = 0, first = 100, mode = 0, kept = 0;
  int branch_case = 0;
  Tokens pending;
  std::size_t max_context() const { return capacity; }
  void MtpDraftTop(Session&, int, int step, int k, int* ids, float* scores) {
    Expect(step == heads++ && step < kMaxVerifyRows, "head order");
    for (int i = 0; i < k; ++i) {
      ids[i] = first + step + 1000 * i;
      scores[i] = -12.f * i;
    }
    if (branch_case)
      scores[1] = step == 0 && branch_case == 2 ? -1.3f : -0.1f;
  }
  void Verify(Session& s, History rows, float*, std::optional<float>, int tree) {
    Expect(pending.empty() && rows.size() == begun && !rows.empty() &&
           rows.size() <= kMaxCopyRows && s.position() + rows.size() <= capacity,
           "verification boundary");
    mode = tree;
    pending.assign(rows.begin(), rows.end());
  }
  void AcceptTree(Session&, int);
};
#include "tree.inc"
#include "cases.inc"

void Engine::AcceptTree(Session& s, int row) {
  Expect(row >= 0 && static_cast<std::size_t>(row) < pending.size(), "accept boundary");
  GdpReplay replay;
  replay.path = kChainPath;
  replay.n = row + 1;
  if (mode != 0 && row == 3) {
    replay.path = mode == 1 ? 0x30u : 0x310u;
    replay.n = mode + 1;
  }
  for (int i = 0; i < replay.n; ++i)
    s.log.push_back(pending.at(replay.Row(i)));
  s.mtp = s.position() - 1;
  kept = replay.n;
  pending.clear();
}

template <std::size_t Least>
ContextCopy Filtered(History h, int current, std::size_t depth) {
  const auto [length, end] = Find81<Least, 32>(h, static_cast<unsigned>(current), 1);
  ContextCopy out;
  if (!length)
    return out;
  out.match = length;
  out.tokens.reserve(depth);
  const auto period = h.size() + 1 - end;
  for (std::size_t j = 0; j < depth; ++j) {
    const auto i = end + j % period;
    out.tokens.push_back(i == h.size() ? current : h[i]);
  }
  return out;
}

ContextCopy Fast(History h, int current, std::size_t least, std::size_t depth) {
  if (least == 4)
    return Filtered<4>(h, current, depth);
  Expect(least == 8, "wrong minimum");
  return Filtered<8>(h, current, depth);
}

// The extracted caller computes eligibility, minimum and width. Its local
// FindCopy binding selects the scalar reference, filtered search or no copy.
using Search = decltype(&FindCopy);
std::optional<NemoChonkTreeStep> Step(Session& s, Engine& e, unsigned current_token,
                                    unsigned budget, const GuidedDrafting* guide,
                                    Search FindCopy, const Tokens& target) {
#include "entry.inc"
  auto predict = [&](const float*, History rows, int mode, const unsigned* pos) {
    Tokens picks;
    for (std::size_t i = 0; i < rows.size(); ++i) {
      const auto offset = mode && i == 3 ? std::size_t(mode) : i;
      Expect(pos[i] == pos0 + 1 + offset, "prediction position");
      picks.push_back(target.at(offset));
    }
    return picks;
  };
  return RunNemoChonkTreeStep(e, s, current_token, nullptr, nullptr, guide, max_rows, {},
                              [&](std::size_t n) { e.begun = n; }, predict,
                              [](int t) { return t == 501 || t == 502; }, copy);
}

Tokens Context(int match, int stop = -1) {
  Tokens h;
  for (int i = 0; i < match; ++i)
    h.push_back(i + 1);
  for (int i = 0; i < 16; ++i)
    h.push_back(i == stop ? 502 : 100 + i);
  for (int i = 0; i < match - 1; ++i)
    h.push_back(i + 1);
  return h;
}

Tokens Target() {
  Tokens t(16);
  std::iota(t.begin(), t.end(), 100);
  return t;
}

void Differential() {
  std::mt19937 rng(86);
  int cases = 0;
  auto check = [&](History h, int current, std::size_t least, std::size_t depth) {
    auto a = FindCopy(h, current, least, depth);
    auto b = Fast(h, current, least, depth);
    Expect(a.match == b.match && a.tokens == b.tokens, "suffix disagreement");
    ++cases;
  };
  for (int n = 0; n <= 11; ++n) {
    for (int mask = 0; mask < (1 << (n + 1)); ++mask) {
      Tokens h(n);
      for (int i = 0; i < n; ++i)
        h[i] = (mask >> i) & 1;
      for (int least : {4, 8})
        check(h, mask >> n, least, 15);
    }
  }
  for (int n : {15, 16, 17, 18, 19, 20, 23, 24, 31, 32, 33, 63, 64, 65, 16383,
                16384, 16385, 130000, 131071}) {
    for (int trial = 0; trial < 48; ++trial) {
      Tokens h(n);
      const int alphabet = 1 << (trial % 8);
      for (int& token : h)
        token = int(rng() % alphabet) - 1;
      const int current = int(rng() % alphabet) - 1;
      for (int least : {4, 8})
        check(h, current, least, trial % 16);
    }
  }
  for (int least : {4, 8}) {
    for (int start : {0, 1, 2}) {
      Tokens h(16384, 0);
      for (int i = 0; i < least; ++i)
        h[start + i] = 1 + i;
      std::iota(h.end() - least + 1, h.end(), 1);
      check(h, least, least, 15);
      Expect((Fast(h, least, least, 15).match != 0) == (start != 0), "window edge");
    }
  }
  // Existing G81 rules are correct for its own contract but cannot gate #2652.
  Tokens overlap(8, 6);
  Expect(old81::Find81<8>(overlap, 6, 3).length == 0 &&
         Fast(overlap, 6, 8, 15).tokens == Tokens(15, 6), "gap witness");
  auto short_hit = Context(4);
  Expect(old81::LookupDrafts(short_hit, 4, 3, 7).empty() &&
         Fast(short_hit, 4, 4, 15).match == 4, "threshold witness");
  std::printf("differential=%d upstream=8 g81_counterexamples=2\n", cases);
}

void Integration() {
  GuidedDrafting guide{};
  int rounds = 0;
  for (int match : {3, 4, 7, 8, 15, 16, 17, 32}) {
    const auto h = Context(match);
    for (bool guided : {false, true}) {
      for (int room = 3; room <= 17; ++room) {
        for (int budget : {3, 4, 5, 7, 8, 9, 15, 16, 17}) {
          for (bool agrees : {false, true}) {
            Session s{h, h.size()-1};
            Engine e;
            e.capacity = h.size() + room;
            e.first = agrees ? 100 : 800;
            auto tree = Step(s, e, match, budget, guided ? &guide : nullptr, Fast, Target());
            ++rounds;
            const int limit = std::min({room, budget, 16});
            if (limit < 4) {
              Expect(!tree && !e.begun && !e.heads && s.log == h, "unexpected tree");
              continue;
            }
            const bool direct = match >= 16;
            const bool confirmed = agrees && match >= (guided ? 8 : 4) && limit >= 5;
            const int width = direct ? limit : std::min(8, limit);
            Expect(tree && int(tree->rows.size()) == width, "width");
            Expect(e.heads == (direct ? 0 : confirmed ? 1 : width - 1), "head count");
            Expect(e.kept == (direct || agrees ? width : 1), "target rejection");
            Expect(tree->emitted.size() == std::size_t(e.kept) &&
                   std::equal(tree->emitted.begin(), tree->emitted.end(), Target().begin()),
                   "emitted prefix");
          }
        }
      }
    }
  }
  for (int i = 0; i <= 15; ++i) {
    const auto h = Context(16);
    Session s{h, h.size()-1};
    Engine e;
    Tokens target = Target();
    target[i] = 501;
    auto tree = Step(s, e, 16, 16, nullptr, Fast, target);
    Expect(tree && e.kept == i + 1 && tree->emitted.back() == 501 &&
           tree->emitted.size() == std::size_t(i + 1), "target stop");
    auto expected = h;
    expected.push_back(16);
    for (int j = 0; j < i; ++j) expected.push_back(target.at(j));
    Expect(s.log == expected && s.mtp + 1 == s.position(), "replay prefix");
    Engine follow;
    auto again = Step(s, follow, 900, 16, nullptr, Fast, Target());
    Expect(again && follow.heads == 7 && s.log[expected.size()] == 900,
           "next step after rollback");
    for (int match : {8, 16}) {
      for (bool grammar : {false, true}) {
        auto ctx = Context(match, grammar ? -1 : i);
        Session b{ctx, ctx.size()-1};
        Engine test;
        guide.state.reject = grammar ? i : -1;
        auto t = Step(b, test, match, 16, &guide, Fast, Target());
        const int copied = std::min(i, match == 16 ? 15 : 7);
        const bool valid = copied >= (match == 16 ? 1 : 4);
        Expect(t && guide.state.at == 0, "guide leaked");
        Expect(test.heads == (valid ? (match == 16 ? 0 : 1) : 7), "cut fallback");
        if (valid)
          Expect(t->rows.size() == std::size_t(copied + 1), "copy cut");
        if (grammar && i + 1 < int(t->rows.size()))
          Expect(t->rows[i + 1] != 100 + i, "grammar bypass");
      }
    }
  }
  const auto h = Context(16);
  Session s{h, h.size()-1};
  Engine e;
  nemochonk::text::Tokenizer tok{{200, 201, 202, 203}};
  guide.tok = &tok;
  auto forced = Step(s, e, 16, 16, &guide, Fast, Target());
  Expect(forced && forced->rows == Tokens{16, 200, 201, 202, 203} && e.kept == 1 &&
         !e.heads, "forced priority");
  Session missing{h, h.size()-1, false};
  Engine back;
  Expect(Step(missing, back, 16, 16, nullptr, Fast, Target()) && back.heads == 7,
         "incomplete history");
  Session lag{h, h.size()-2};
  Engine skip;
  Expect(!Step(lag, skip, 16, 16, nullptr, Fast, Target()) && !skip.heads, "MTP lag");
  for (int branch : {1, 2}) {
    Session b{h, h.size()-1};
    Engine test;
    test.branch_case = branch;
    auto answer = Target();
    answer[branch - 1] += 1000;
    auto t = Step(b, test, 900, 16, nullptr, Fast, answer);
    Expect(t && t->mode == branch && t->accept_row == 3 && test.kept == branch + 1 &&
           t->emitted.size() == std::size_t(test.kept) &&
           std::equal(t->emitted.begin(), t->emitted.end(), answer.begin()) &&
           b.log[h.size()] == 900 && b.log.back() == answer[branch - 1] &&
           b.mtp + 1 == b.position(), "alternate rollback");
  }
  Session stopped{h, h.size()-1};
  Engine terminal;
  terminal.first = 501;
  auto empty = Step(stopped, terminal, 900, 16, nullptr, Fast, Target());
  Expect(empty && terminal.heads == 1 && empty->rows == Tokens{900}, "head stop");
  GdpReplay broken;
  broken.path = std::uint32_t(kChainPath);
  Expect(broken.Row(7) == 7 && broken.Row(8) != 8, "truncation witness");
  std::printf("route_matrix=%d rollback_and_follow=16 stop_or_grammar=64 branches=2\n", rounds);
}

ContextCopy Disabled(History, int, std::size_t, std::size_t) {
  return {};
}

// Equal initial states, with and without context copying. Never pass the
// target to the planner. Report the correction separately from accepted drafts.
void Pairs(bool report) {
  if (report) std::puts("match,head_agrees,target_agrees,copy,heads,rows,accepted,discarded,emitted");
  for (int match : {8, 16}) {
    auto h = Context(match);
    for (bool agrees : {false, true}) {
      for (bool good : {false, true}) {
        auto target = Target();
        if (!good)
          target[0] = 800;
        for (auto search : {Disabled, Fast}) {
          Session s{h, h.size()-1};
          Engine e;
          e.first = agrees ? 100 : 800;
          auto tree = Step(s, e, match, 16, nullptr, search, target);
          Expect(tree && std::equal(tree->emitted.begin(), tree->emitted.end(),
                                    target.begin(), target.begin() + e.kept), "pair output");
          Expect(e.begun == (search == Fast && match == 16 ? 16u : 8u), "pair width");
          if (!report) continue;
          std::printf("%d,%d,%d,%d,%d,%zu,%d,%zu,%zu\n", match, int(agrees), int(good),
                      int(search == Fast), e.heads, e.begun, e.kept - 1, e.begun - e.kept,
                      tree->emitted.size());
        }
      }
    }
  }
}

void Bench() {
  using Clock = std::chrono::steady_clock;
  for (int kind = 0; kind < 4; ++kind) {
    Tokens h(130000, 1);
    if (kind == 1) {
      auto tail = Context(16);
      std::copy(tail.begin(), tail.end(), h.end() - tail.size());
    }
    if (kind == 2) {
      for (std::size_t i = 0; i < h.size(); i += 3)
        h[i] = 16;
      h.back() = 55;
    }
    if (kind == 3)
      std::fill(h.end() - 33, h.end(), 16);
    const int n = kind == 3 ? 15000 : 120;
    const auto ref = FindCopy(h, 16, 8, 15);
    auto timed = [&](Search fn) {
      std::size_t sum = 0;
      const auto begin = Clock::now();
      for (int j = 0; j < n; ++j) {
        const auto c = fn(h, 16, 8, 15);
        sum += c.match + c.tokens.size();
      }
      const auto elapsed = std::chrono::duration<double, std::nano>(Clock::now() - begin);
      Expect(sum == (ref.match + ref.tokens.size()) * n, "timed mismatch");
      return elapsed.count() / n;
    };
    Search volatile funcs[] = {FindCopy, Fast};
    std::vector<double> samples[2];
    for (int trial = -2; trial < 10; ++trial) {
      for (int k = 0; k < 2; ++k) {
        const int id = k ^ ((trial + 2) % 2);
        auto ns = timed(funcs[id]);
        if (trial >= 0)
          samples[id].push_back(ns);
      }
    }
    const char* names[] = {"miss", "match16", "frequent_tail", "match32"};
    for (int i = 0; i < 2; ++i) {
      auto& v = samples[i];
      std::sort(v.begin(), v.end());
      std::printf("%s %s n=%d ns/query median=%.1f min=%.1f max=%.1f\n",
                  names[kind], i ? "filtered" : "reference", n, (v[4]+v[5])/2,
                  v.front(), v.back());
    }
  }
}

#include "adaptive.inc"

int main(int argc, char**) try {
#ifdef LAB_SCALAR
  std::puts("scalar");
#else
  std::puts("SSE2");
#endif
  Copies();
  Differential();
  Integration();
  Pairs(argc > 1);
  Adaptive86();
  if (argc > 1)
    Bench();
} catch (const std::exception& e) {
  std::fprintf(stderr, "FAILED: %s\n", e.what());
  return 1;
}
