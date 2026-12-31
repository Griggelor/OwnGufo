// The harness extracts the production planner, lookup, feedback, Begin,
// sampled draft row and ProposeBatch. Replace the device, tokenizer,
// constraints and random number provider. Count actual draws and calls.
#include <algorithm>
#include <array>
#include <bit>
#include <cassert>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <immintrin.h>
#include <numeric>
#include <optional>
#include <random>
#include <span>
#include <stdexcept>
#include <string_view>
#include <vector>

using Tokens = std::vector<unsigned>;
using History = std::vector<std::int32_t>;
namespace sampling {
using TokenId = unsigned;
struct SamplingConfig {
  unsigned min_keep = 1, top_k = 0;
  float top_p = 1, min_p = .01F;
};
double Uniform(std::uint64_t* draws) { ++*draws; return .71; }
}
namespace gufo::hip::strict68 { bool Enabled() { return true; } }
struct Session {
  History hist;
  auto position() const { return hist.size(); }
  auto mtp_rows() const { return hist.size()-1; }
  const auto& history() const { return hist; }
};
struct Engine {
  static constexpr int kMaxVerifyRows=8, kLookupDepth=7, kDraftDepth=3,
      kMaxVerifyBatch=16, kMaxBatchRows=16, kMaxDraftTop=64;
  // COST
  Cost79 cost, *solo79_ = &cost;
  struct DraftPick {};
  std::size_t max_context() const { return 8192; }
  unsigned calls=0;
  bool bad=false;
  int peaks=1;
  void MtpDraftLanes(std::span<Session*> sessions, std::span<int>, int,
                     std::span<int>, DraftPick*, int* ids, float* scores) {
    ++calls;
    assert(sessions.size()==1);
    for (int i=0; i<32; ++i) {
      ids[i]=bad ? -1 : i;
      scores[i]=i ? (i<peaks ? -0.4f : -10.f) : 0;
    }
  }
};
struct CoupledDraft { int best, alt; float p_best, p_alt; };
// PLANNER
// FEEDBACK
namespace ref {
// ORIGINAL
}
// LOOKUP
struct Shared {
  Engine e;
  int slots = 1;
  Engine& engine() { return e; }
  Shared& tokenizer() { return *this; }
  unsigned VocabSize() const { return 2048; }
  bool IsStop(unsigned) const { return false; }
  std::size_t batch_sessions() const { return slots; }
};
struct Slot {
  Session s;
  Session& session() { return s; }
};
struct Sampler {
  sampling::SamplingConfig filter;
  const auto& config() const { return filter; }
  void Accept(unsigned) { std::abort(); }
};
struct Guide { int rule; Sampler state; };
constexpr int kGuidedForcedMin=3, kCoupledDraftTop=8;
Tokens GuidedForced(Sampler&, Shared&, std::size_t) { std::abort(); }
template<class... T> CoupledDraft GuidedDraftPick(T&&...) { std::abort(); }
template<class... T> CoupledDraft CoupledDraftPick(T&&...) { std::abort(); }
struct IDraftBackend;
namespace speculative {
struct DraftProposal {
  unsigned start_pos=0, candidates_per_token=0;
  Tokens tokens, candidate_ids;
  std::vector<float> candidate_probabilities;
  bool single_pass=false;
};
struct DraftProposalRequest {
  IDraftBackend* backend;
  std::span<const unsigned> tokens;
  unsigned position, max_tokens;
  float temperature;
  std::uint64_t* rng_state;
  Sampler* sampler;
};
}
using Request = speculative::DraftProposalRequest;
using Proposal = speculative::DraftProposal;
struct IDraftBackend {
  virtual ~IDraftBackend() = default;
  virtual std::vector<Proposal> ProposeBatch(std::span<const Request>) { std::abort(); }
};
struct NemoChonkMtpDraftBackend : IDraftBackend {
  Shared shared, *shared_=&shared;
  Slot slot, *slot_=&slot;
  std::optional<Guide> guide_;
  std::optional<int> coupled_;
  NanoFeedback73 feedback73;
  static constexpr int kSampledCandidates=32;
  int Begin(std::span<const unsigned>, unsigned, unsigned, int, bool, Proposal&);
  std::vector<Proposal> ProposeBatch(std::span<const Request>) override;
};
// BACKEND

History history(unsigned match) {
  History h(100, 91);
  for (unsigned i=1; i<=match; ++i)
    h[40-i] = i == 1 ? 7 : h[h.size()+1-i] = 100+i;
  h[40-match-1] = 22;
  return h;
}

void baseline() {
  std::mt19937 rnd(13);
  for (unsigned i=0; i<3000; ++i) {
    History h(rnd()%300);
    for (auto& x:h) x = rnd()%3;
    if (i%2) h = history(8+rnd()%25);
    bool a=false, b=false;
    const unsigned cap=rnd()%8, depth=std::min(3u,cap);
    Lookup87 policy;
    policy.Start(false);
    const auto old=ref::LookupDrafts(h,7,depth,cap,i%3 ? &a : nullptr);
    assert(old==LookupDrafts(h,7,depth,cap,i%3 ? &b : nullptr,nullptr,&policy));
    assert(a==b);
  }
  // Laboratory only. No planner, verifier, widened engine or speed claim.
  for (unsigned width=8; width<=15; ++width) {
    auto h=history(32);
    assert(LookupDrafts(h,7,3,width)==Tokens(width,91));
    BatchVerifyPlanner plan(1,std::array<int,1>{int(width)});
    plan.Found(0,width);
    assert(plan.Choose()[0]==7);
  }
}

void decisions() {
  Lookup87 p;
  const auto one=[&](unsigned match, unsigned available, unsigned expected,
                     unsigned accepted, long long us, bool ran=true) {
    p.Start(true);
    assert(p.Choose(match, available, std::min(3u,available))==expected);
    p.step.ran_mtp=ran && !expected;
    p.Finish(expected, !expected, expected ? expected : 2, accepted, accepted+1, us,false);
  };
  one(8,7,3,3,30000);
  one(8,7,0,2,40000,false);  // no MTP call, no training
  assert(p.bands[0].rounds==1);
  one(8,7,0,2,40000);
  one(11,7,0,2,40000);
  one(8,7,3,3,30000);
  one(8,7,5,5,35000);
  one(8,7,5,5,35000);
  one(8,7,7,0,40000);
  one(8,7,0,2,40000);
  one(8,7,3,0,30000);
  one(12,7,3,0,30000);
  one(15,7,0,2,40000);
  one(12,7,0,2,40000);
  one(12,7,3,0,30000);
  one(12,7,0,2,40000);  // MTP costs more per round, less per token
  one(12,2,2,2,10000);
  assert(p.bands[1].rounds==5);
  p={};
  one(8,7,3,2,30000);
  one(8,7,0,2,29000);
  one(8,7,0,2,29000);
  one(8,7,3,2,30000);
  one(8,7,3,2,30000);  // 3.3% below switch threshold
}

#ifdef INTEGRATED87
void gate87() {
  const bool active = std::string_view(std::getenv("OWNGUFO_MTP87"))=="1";
  for (int peaks : {1,2,3,4,32})
    for (unsigned budget : {1u,2u,7u}) {
      NemoChonkMtpDraftBackend backend;
      backend.slot.s.hist.assign(100,91);
      auto& e=backend.shared.e;
      e.peaks=peaks;
      const unsigned token=7;
      Sampler sampler;
      std::uint64_t draws=0;
      Request request{&backend,{&token,1},100,budget,1,&draws,&sampler};
      auto p=backend.ProposeBatch({&request,1}).at(0);
      assert(e.calls>=1 && e.calls<=budget && unsigned(e.cost.calls87)==e.calls);
      assert(draws==p.tokens.size() && draws<=budget && p.candidate_ids.size()==32*draws);
      assert(e.cost.chosen87==int(active && peaks==3));
      if (peaks==3) {
        assert(e.cost.p87>200 && e.cost.p87<300 && e.cost.offered87 && e.calls==1);
        assert(draws==unsigned(active));
        if (active) {
          // Uniform returns .71, so this is a real stochastic candidate.
          assert(p.tokens.front()==1 && p.candidate_probabilities[0]<0.5f);
          const auto sum=std::accumulate(p.candidate_probabilities.begin(),p.candidate_probabilities.end(),0.);
          assert(std::abs(sum-1.)<1e-6);
        }
      } else if (peaks>=4) {
        assert(e.cost.p87<200 && e.cost.offered87 && !draws);
      } else {
        assert(e.cost.p87>300 && !e.cost.offered87 && draws>0);
      }
    }
}
#endif

int main(int argc, char**) {
#ifdef INTEGRATED87
  gate87();
#endif
  baseline();
  const bool active=argc==2;
  if (active) decisions();
  NemoChonkMtpDraftBackend backend;
  auto& f=backend.feedback73;
  auto& e=backend.shared.e;
  Sampler sampler;
  const unsigned tok=7;
  for (int i=0; i<7; ++i) {
    backend.slot.s.hist=history(i==4 ? 16 : 8);
    backend.shared.slots=i==5 ? 2 : 1;
    e.cost={};
    e.calls=0;
    e.bad=i==2;
    std::uint64_t draws=0;
    f.Start(false,i!=6);
    Request request{&backend,{&tok,1},100,7,1,&draws,&sampler};
    const auto proposal=backend.ProposeBatch({&request,1}).at(0);
    const auto n=proposal.tokens.size();
    assert(proposal.single_pass && proposal.candidate_ids.size()==32*n);
    const bool mtp=active && (i==1 || i==2);
    assert((e.calls>0)==mtp && draws==(mtp ? n : 0));
    if (mtp) {
      assert(f.source==NanoFeedback73::Source::Mtp);
      assert((n==0)==e.bad && (e.bad || n==5) && proposal.tokens==Tokens(n,0));
    } else {
      assert(f.source==NanoFeedback73::Source::Lookup);
      assert(n==(i==4 ? 7 : 3) && proposal.tokens==Tokens(n,91));
      for (unsigned j=0; j<n*32; ++j) {
        assert(proposal.candidate_ids[j]==91+j%32);
        assert(proposal.candidate_probabilities[j]==float(j%32==0));
      }
    }
    f.start=NanoFeedback73::Clock::now()-std::chrono::milliseconds(30);
    f.Finish(n,n,e.cost,n+1);
  }
  assert(f.lookup87.bands[0].rounds==(active ? 4 : 0));
  f={};
  assert(!f.lookup87.bands[0].rounds);
}
