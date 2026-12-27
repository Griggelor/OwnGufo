// Templates inserted by draft80r.py. CPU only. No model or HIP state.
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <functional>
#include <optional>
#include <span>
#include <stdexcept>
#include <string_view>
#include <vector>

// @definitions

// No coupled sampling or grammar is admissible in this experiment.
namespace sampling {
using TokenId = unsigned;
struct SamplerState { void Accept(TokenId) { std::abort(); } };
}
struct GuidedDrafting { sampling::SamplerState state; int rule; int *tok; };
struct CoupledSampling {};
CoupledDraft GuidedDraftPick(...) { std::abort(); }
CoupledDraft CoupledDraftPick(...) { std::abort(); }
std::vector<int> GuidedForced(...) { std::abort(); }
struct Session { int position() const { return 130000; } };

struct Top {
  int input;
  std::array<int, 8> ids;
  std::array<float, 8> logits;
};

struct Engine {
  static constexpr int kMaxVerifyRows = 8;
  int shape, limit, stop, policy;
  bool mutant;
  int calls = 0, handoffs = 0, computed = 0, accepted = -1;
  std::array<Top, 7> slots{};
  std::vector<int> verified;
  int branch = -1;
  Engine(int i, int l, int s, int p, bool m) : shape(i),limit(l),stop(s),policy(p),mutant(m) {}

  // Every row depends on the token at the preceding step. The dummy
  // head is pure. An actual implementation needs isolated MTP/KV state.
  Top head(int input, int step) const {
    Top t{};
    t.input = input;
    int first = 10 + (input*41 + step*137) % 50000;
    for (int j=0; j<8; ++j) {
      t.ids[j] = first + j;
      t.logits[j] = -20.f-j;
    }
    t.logits[0] = 0;
    int type = shape == 0 ? 0 : shape == 1 ? 1 : shape == 2 ? 2 :
               (shape*11 + step*step + step*(shape/5)) % 5;
    t.logits[1] = std::array<float,5>{-12.f, -0.02f, 0.f, -1.6f, -3.2f}[type];
    if (type == 2) t.logits.fill(0.f);
    if (stop == step) t.ids[0] = 0;
    return t;
  }

  void MtpDraftTop(Session&, int token, int step, int n, int *ids, float *scores) {
    assert(step == calls && step < limit-1 && n == 8);
    if (computed == step) {
      ++handoffs;
      // 1, 2, 3 or single first followed by pairs. Do not cross
      // the pass's row limit. Stop detection on the device is assumed.
      int width = policy == 4 ? (step ? 2 : 1) : policy;
      if (policy == 5) {
        // Forecast just the next decision by repeating the latest observed
        // distribution. This shadow planner never controls the real verifier.
        width = 1;
        if (step && step+2 < limit) {
          VerifyPlanner shadow(limit);
          CoupledDraft prev;
          for (int i=0; i<step; ++i) {
            assert(shadow.More());
            prev = GreedyDraftPick(slots[i].ids.data(), slots[i].logits.data(), n);
            shadow.Add(prev.p_best, prev.p_alt);
          }
          assert(shadow.More());
          shadow.Add(prev.p_best, prev.p_alt);
          if (shadow.More()) width = 2;
        }
      }
      int next = token;
      while (computed < std::min(limit-1, step+width)) {
        auto& row = slots[computed];
        row = head(next, computed);
        ++computed;
        if (row.ids[0] == 0) break;
        next = mutant ? token : row.ids[0];
      }
    }
    ++calls;
    const auto& row = slots.at(step);
    if (row.input != token) throw std::logic_error("stale draft input");
    std::copy_n(row.ids.begin(), n, ids);
    std::copy_n(row.logits.begin(), n, scores);
  }
  void Verify(Session&, const std::vector<int>& rows, float*, std::optional<float>, int mode) {
    assert(verified.empty() && rows.size() <= static_cast<unsigned>(limit));
    verified = rows;
    branch = mode;
  }
  void AcceptTree(Session&, int row) { assert(accepted == -1); accepted = row; }
};

// @step

struct Result {
  std::vector<int> rows, emitted;
  std::vector<unsigned> positions;
  int mode, accept, depth;
  size_t proposed;
  bool operator==(const Result&) const = default;
};

Result execute(Engine& e, int scenario) {
  Session session;
  int passes = 0;
  std::vector<unsigned> positions;
  auto predict = [&](const float*, std::span<const int> rows, int mode, const unsigned* pos) {
    positions.assign(pos, pos+rows.size());
    std::vector<int> best(rows.size(), 99999);
    for (int i=0; i<(mode ? 2 : static_cast<int>(rows.size())-1); ++i)
      if (scenario != 0 && (scenario != 1 || i == 0)) best[i] = rows[i+1];
    if (mode && scenario == 2) best[mode-1] = rows[3];
    if (scenario == 3) best[0] = 0;
    return best;
  };
  auto r = RunNemoChonkTreeStep(e, session, 42, nullptr, nullptr, nullptr, e.limit, {},
             [&](size_t n){ assert(n >= 1 && n<=8); ++passes; }, predict, [](int id){return id == 0;});
  assert(passes == 1 && r.accept_row == e.accepted && e.branch == r.mode && e.verified == r.rows);
  return {r.rows, r.emitted, positions, r.mode, r.accept_row, e.calls, r.draft_count};
}

int main() {
  struct Totals { int n=0, calls=0, groups=0, extra=0, discarded=0; };
  std::array<std::array<Totals,5>,4> totals{};
  int branches[3]{}, alternatives[3]{};
  for (int shape=0; shape<100; ++shape)
    for (int limit=1; limit<=8; ++limit)
      for (int stop=-1; stop<7; ++stop)
        for (int scenario=0; scenario<5; ++scenario) {
          Engine ref(shape,limit,stop,1,false);
          auto original = execute(ref, scenario);
          ++branches[original.mode];
          if (original.mode && original.accept == 3) ++alternatives[original.mode];
          for (int policy=1; policy<=5; ++policy) {
            Engine probe(shape,limit,stop,policy,false);
            assert(execute(probe, scenario) == original);
            assert(probe.computed >= ref.calls && probe.computed < limit);
            assert(probe.handoffs <= ref.handoffs);
            auto& t = totals[std::min(shape,3)][policy-1];
            ++t.n;
            t.calls += ref.calls;
            t.groups += probe.handoffs;
            t.extra += probe.computed - ref.calls;
            t.discarded += probe.computed != ref.calls;
          }
        }
  for (int mode:{1,2}) assert(branches[mode] && alternatives[mode]);
  Engine stale(0,8,-1,3,true);
  try { execute(stale,4); return 1; }
  catch (const std::logic_error& e) { assert(std::string_view(e.what()) == "stale draft input"); }
  std::fprintf(stderr, "linear=%d mode1=%d mode2=%d accepted_alt1=%d accepted_alt2=%d stale_rejected=1\n",
               branches[0],branches[1],branches[2],alternatives[1],alternatives[2]);
  std::puts("distribution,window,steps,requested_heads,handoffs,extra_heads,steps_with_extra");
  const char* names[] = {"peaked","near_pair","tied","mixed"};
  const char* windows[] = {"one","two","three","one_then_pairs","forecast_pair"};
  for (int i=0;i<4;++i)
    for (int j=0;j<5;++j) {
      auto t = totals[i][j];
      std::printf("%s,%s,%d,%d,%d,%d,%d\n",names[i],windows[j],t.n,t.calls,t.groups,t.extra,t.discarded);
    }
}
