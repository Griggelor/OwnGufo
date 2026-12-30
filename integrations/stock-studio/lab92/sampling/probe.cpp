#include "gufo/logit_sampler.h"
#include <algorithm>
#include <bit>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <limits>
#include <optional>
#include <random>
#include <span>
#include <vector>

// The device collector and request state are fixtures. Both distributions
// go through the two different production Rust entry points.
namespace sampling {
using TokenId = uint32_t;
using LogitCandidate = GufoSamplingCandidate;
using SamplingDistribution = std::vector<GufoSamplingProbability>;
struct SamplingConfig : GufoSamplingConfig {
  SamplingConfig() : GufoSamplingConfig{.6F,20,.95F,0.F,1,1.F,0.F,0.F} {}
  int seed=0;
  bool logprobs=false;
  void *constraint=nullptr, *reasoning_budget=nullptr;
  bool penalties_enabled() const {
    return presence_penalty != 0 || frequency_penalty != 0 || repeat_penalty != 1;
  }
};
bool append(void* data,const GufoSamplingProbability* items,size_t len) {
  auto& v=*static_cast<SamplingDistribution*>(data);
  if (len) v.insert(v.end(),items,items+len);
  return true;
}
struct SamplerState {
  SamplingConfig c;
  std::vector<GufoSamplingPenalty> history;
  bool pending=false, forced=false;
  const auto& config() const { return c; }
  const auto& SaveDrawState() const { return *this; }
  bool ForcedToken() const {return forced;}
  auto penalties() const {return std::span(history);}
  SamplingDistribution DistributionFromCandidates(std::span<const LogitCandidate> v) const {
    SamplingDistribution d;
    GufoSamplingOutput out{&d,append};
    assert(gufo_sampling_candidate_distribution(&c,v.data(),v.size(),history.data(),history.size(),&out)==0);
    return d;
  }
};
}
#include "generated.hpp"
int main() {
  using namespace sampling;
  SamplerState s{};
  auto& c=s.c;
  c.presence_penalty=1.5F;
  const auto base=c;
  for (int i=0;i<10;++i) {
    c=base;
    switch(i) {
      case 0:c.top_k=0;break;
      case 1:c.top_k=1025;break;
      case 2:c.min_keep=1025;break;
      case 3:c.logprobs=true;break;
      case 4:c.constraint=&s;break;
      case 5:c.reasoning_budget=&s;break;
      case 6:c.presence_penalty=-.1F;break;
      case 7:c.frequency_penalty=-.1F;break;
      case 8:c.repeat_penalty=.95F;break;
      case 9:c.temperature=0;break;
    }
    assert(!ListRule83(c));
  }
  c=base; c.top_k=2;
  auto rule=*ListRule83(c);
  ListedRow pair{0,true,{{1,10},{2,1}}};
  assert(ListedTarget83(s,rule,pair));
  // The omitted 0.99 beats 1.0 once the live history changes.
  s.history={{2,1,0}};
  assert(!ListedTarget83(s,rule,pair));
  s.history.clear();
  s.pending=true; assert(!ListedTarget83(s,rule,pair)); s.pending=false;
  s.forced=true; assert(!ListedTarget83(s,rule,pair)); s.forced=false;
  std::mt19937 rng(8301);
  int compact=0, full=0, plain=0;
  for(unsigned i=0;i<12000;i++) {
    c=base;
    c.top_k=i%3==0 ? 20 : 1+rng()%48;
    c.min_keep=i%5 ? 1 : 1+rng()%54;
    c.top_p=i%4 ? .95F : 1.F;
    c.min_p=i%2 ? .005F : 0.F;
    if(i%7==0) c.presence_penalty=0;
    else if(i%3) { c.frequency_penalty=.25F; c.repeat_penalty=1.17F; }
    const auto r=ListRule83(c);
    assert(r);
    const unsigned n=i<8 ? 262144 : 1280;
    std::vector<float> logits(n);
    s.history.clear();
    for(unsigned j=0;j<n;++j) {
      logits[j]=float(int(rng()%97)-48)/4.F;
      if(j>=((i%11==0)?1100:((i%4)?140:24))) logits[j]-=30;
      if(rng()%3==0) s.history.push_back({j,unsigned(rng()%7),unsigned(rng()%2)});
    }
    hipk::NearRow row{};
    row.max=*std::max_element(logits.begin(),logits.end());
    for(unsigned j=n;j-->0;) if(logits[j]-row.max>=r->window) {
      int pos=row.count++;
      if(pos<hipk::kNearCap){row.ids[pos]=j;row.values[pos]=logits[j];}
    }
    auto d=ListedTarget83(s,*r,MakeListedRow(row));
    if(row.count>hipk::kNearCap) assert(!d);
    if(!d){++full;continue;}
    if(c.penalties_enabled()) ++compact; else ++plain;
    SamplingDistribution ref;
    GufoSamplingOutput out{&ref,append};
    assert(gufo_sampling_selected_distribution(&c,logits.data(),n,s.history.data(),s.history.size(),&out)==0);
    assert(d->size()==ref.size() && !ref.empty());
    for(size_t j=0;j<ref.size();j++) {
      assert(ref[j].token==(*d)[j].token);
      assert(std::bit_cast<uint64_t>(ref[j].value)==std::bit_cast<uint64_t>((*d)[j].value));
    }
  }
  assert(compact>2000 && full>1000 && plain>200);
  printf("G83 Rust parity compact=%d plain=%d fallback=%d\n",compact,plain,full);
}
