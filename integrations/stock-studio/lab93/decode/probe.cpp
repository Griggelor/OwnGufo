#include <algorithm>
#include <bit>
#include <cassert>
#include <chrono>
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
#if defined(__SSE2__) || defined(_M_X64)
#include <emmintrin.h>
#endif
namespace gufo::hip::strict68 { bool Enabled() {return true;} }
namespace sampling {
using TokenId = std::uint32_t;
struct SamplerState {
  std::vector<int> forced;
  void Accept(TokenId) {}
};
}
using Tokens = std::vector<sampling::TokenId>;
namespace speculative {
struct DraftProposal {
  std::size_t start_pos{}, candidates_per_token{};
  Tokens tokens, candidate_ids;
  std::vector<float> candidate_probabilities;
};
}
struct Session {
  std::vector<int> h{1,2,3,4,5,6,7,8,11,12,13,14,15,16,17,1,2,3,4,5,6,7};
  auto history() const {return std::span<const int>(h);}
  auto position() const {return h.size();}
  auto mtp_rows() const {return position()-1;}
};
struct Engine {
  // @COST@
  int calls=0, verified=0, accepted=-1;
  std::size_t max_context() const {return 100;}
  void MtpDraftTop(Session&, int, int d, int n, int* ids, float* lg) {++calls; std::fill_n(ids,n,d+1); std::fill_n(lg,n,0.F);}
  void Verify(Session&, std::span<const int> rows, float*, std::optional<float>, int) {
    verified=static_cast<int>(rows.size());
  }
  void AcceptTree(Session&, int r) {accepted=r;}
};
// @FEEDBACK@
// @LOOKUP@
struct Fixture {
  Session s;
  Engine e;
  int batch=1;
  Session& session(){return s;}
  Engine& engine(){return e;}
  int batch_sessions() const {return batch;}
  Fixture& tokenizer(){return *this;}
  std::size_t VocabSize() const {return 1024;}
};
struct GuidedDrafting {sampling::SamplerState state; int rule=0; Fixture* tok=nullptr;};
constexpr std::size_t kGuidedForcedMin=4;
std::vector<int> GuidedForced(const sampling::SamplerState& state,Fixture&,std::size_t room) {
  auto ids=state.forced;
  if (ids.size()>room) ids.resize(room);
  return ids;
}
struct NemoChonkMtpDraftBackend {
  Fixture f;
  Fixture *shared_=&f, *slot_=&f;
  NanoFeedback73 feedback73;
  std::optional<GuidedDrafting> guide_;
  static constexpr int kSampledCandidates=8;
  int Begin(std::span<const sampling::TokenId>, std::uint32_t, std::uint32_t, int,
            bool, speculative::DraftProposal&);
};
// @BEGIN@
struct Working {
  bool logprobs=false, greedy=false;
  const Working& config() const {return *this;}
  bool can_use_unmodified_argmax() const {return greedy;}
};
struct State {NemoChonkMtpDraftBackend* drafter;};
Engine::Cost79 start(State st, bool guided=true, bool coupled=false, bool solo79=true, Working working={}) {
  Engine::Cost79 cost79;
  // @START@
  return cost79;
}
// @PICK@
// @PLAN@
// @CONST@
// @ACCEPT@
// @CHOOSE@
// @RESULT@
struct CoupledSampling {};
float confidence=0.9F;
template<class... A> CoupledDraft GuidedDraftPick81(int,const int* ids,A...) {
  return {ids[0],ids[0]+100,confidence,1-confidence};
}
template<class... A> CoupledDraft GuidedDraftPick(A...) {std::abort();}
template<class... A> CoupledDraft CoupledDraftPick(A...) {std::abort();}
template<class... A> CoupledDraft GreedyDraftPick(A...) {std::abort();}
// @TREE@
// @BASE@
int main() {
  NemoChonkMtpDraftBackend b;
  auto& feedback=b.feedback73;
  b.guide_.emplace();
  b.guide_->tok=&b.f;
  auto copy=[&](int limit, int batch, bool sampled, bool guided, bool coupled, int accept) {
    auto c=start({&b},guided,coupled);
    b.f.batch=batch;
    speculative::DraftProposal q;
    const unsigned pending=8;
    assert(b.Begin({&pending,1},22,limit,7,sampled,q)==0);
    for (std::size_t j=0;j<q.tokens.size();++j) assert(q.tokens[j]==11+j);
    if(sampled) {
      assert(q.candidate_ids.size()==q.tokens.size()*8);
      for(std::size_t j=0;j<q.candidate_ids.size();++j)
        assert(q.candidate_probabilities[j]==float(j%8==0));
    }
    feedback.Finish(q.tokens.size(),std::min(q.tokens.size(),std::size_t(accept)),c);
    return int(q.tokens.size());
  };
  for(int mode=0;mode<2;++mode) {
    feedback={};
    if(mode) b.guide_.reset();
    auto hit=[&](int limit=7,int batch=1,int accept=7){return copy(limit,batch,false,!mode,mode,accept);};
    assert(hit()==3 && hit()==3 && hit()==7 && hit(4)==4 && hit(7,2)==3);
    assert(hit(7,1,1)==7 && hit()==3 && hit()==3);
    assert(copy(7,1,true,false,false,3)==3 && hit()==3);
  }
  b.guide_.emplace();
  b.guide_->tok=&b.f;
  auto prepare=[&](int trend) {
    feedback={};
    for(int i=0;i<2;++i) {
      auto c=start({&b});
      assert(!c.trend84);
      feedback.Finish(3,trend>0?3:trend<0?1:2,c);
    }
    auto c=start({&b});
    assert(c.trend84==trend);
    return c;
  };
  prepare(1);
  assert(!start({&b},true,false,false).trend84);
  prepare(-1);
  assert(!start({&b},true,false,true,{true,false}).trend84);
  int longer=0,shorter=0,total=0,wider=0,narrower=0;
  auto tree=[&](Engine::Cost79& c,int cap, int reject, bool baseline=false) {
    auto& e=b.f.e;
    Engine::Solo79 scope(e,&c);
    e.calls=0;
    int rows=0;
    auto run=baseline?g83::RunNemoChonkTreeStep:RunNemoChonkTreeStep;
    const auto t=run(e,b.f.s,0,nullptr,nullptr,&*b.guide_,cap,{},
      [&](std::size_t n){rows=int(n);},
      [&](const float*,std::span<const int> ids,int,const unsigned* positions){
        std::vector<int> out;
        for(std::size_t i=0;i<ids.size();++i) {
          const int expected=int(positions[i])-22;
          out.push_back(expected==reject?99:expected);
        }
        return out;
      },[](int token){return token==99;});
    assert(rows==e.verified && rows<=cap && e.calls<cap && e.accepted==t.accept_row);
    assert(t.emitted.size()<=t.draft_count+1);
    for(std::size_t j=0;j<t.emitted.size();++j)
      assert(t.emitted[j]==(int(j+1)==reject?99:int(j+1)));
    assert(t.emitted.size()==std::min(t.draft_count+1,std::size_t(reject)));
    ++total;
    return std::pair{e.calls,rows};
  };
  auto cold=prepare(-1),neutral=prepare(0),hot=prepare(1);
  for(int p=51;p<=99;++p) {
    confidence=float(p)/100;
    for(int cap=4;cap<=8;++cap) for(int stop=1;stop<=9;++stop) {
      cold.changed84=hot.changed84=0;
      const auto [a,lo]=tree(cold,cap,stop);
      const auto [base,mid]=tree(neutral,cap,stop,true);
      assert((tree(neutral,cap,stop)==std::pair{base,mid}));
      const auto [z,hi]=tree(hot,cap,stop);
      wider+=int(hi>mid);
      narrower+=int(lo<mid);
      assert(a<=base && base<=z && a>=2 && z<=7);
      assert((a<base)==(cold.changed84<0) && (base<z)==(hot.changed84>0));
      if (a<base && !shorter++) feedback.Finish(2,1,cold);
      if (base<z && !longer++) feedback.Finish(3,3,hot);
    }
  }
  b.guide_->state.forced={1,2,3,4};
  assert(tree(hot,8,9).first==0 && hot.forced84);
  feedback.Finish(4,4,hot);
  assert(!start({&b}).trend84);
  assert(shorter && longer && wider && narrower);
  std::printf("trees=%d shorter=%d longer=%d narrower=%d wider=%d\n",total,shorter,longer,narrower,wider);
}
