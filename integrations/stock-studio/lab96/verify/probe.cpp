// Actual production methods are injected by run.py. HIP, picker and RNG are test doubles.
#include <cassert>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <optional>
#include <span>
#include <stdexcept>
#include <string_view>
#include <utility>
#include <vector>

constexpr unsigned kVocabRow = 262144;
int records, reads, fault;
int hipEventRecord(int event, int stream) {
  assert(event == ++records && stream == 55);
  return fault == event;
}
int hipEventElapsedTime(float* dst, int a, int b) {
  assert(a == ++reads && b == a + 1);
  *dst = fault == 5 ? NAN : (a == 1 ? 2 : 0.25f);
  return fault == 4;
}
void Check(int rc, const char*) { if (rc) throw std::runtime_error("device"); }
namespace sampling {
using TokenId = unsigned;
struct SamplerState {
  int rng = 0;
  int* mutable_rng_state() { return &rng; }
};
}
namespace hipk { struct NearRule {float window, inv_t;}; }
struct Session {
  bool screened = false;
  float x = 0;
  unsigned position() {return 6;}
  float* logits() { return &x; }
  bool logits_screened() { return screened; }
};
struct Engine {
  // COST
  Cost79* solo79_ = nullptr;
  int profile87_[3]{1,2,3}, stream_ = 55;
  int decodes = 0, syncs = 0, checked = 0;
  int stream() { return stream_; }
  void Mark87(int);
  void Read87();
  void Decode(Session&, std::span<const std::int32_t> ids, float*) {
    assert(ids.size() == 1);
    ++decodes;
  }
  void CheckedCompletion86(const char*) { ++checked; Check(fault == 6, "wait"); }
  void Synchronize(const char*) { ++syncs; }
  unsigned max_context() {return 32;}
};
// EVENT
struct Row {bool whole=true; int winner86=27; std::vector<int> top{27,13};};
struct Shared {
  Engine e;
  int settles=0, searches=0;
  Row row;
  std::vector<int> pending_;
  Engine& engine() {return e;}
  Shared& picker() {return *this;}
  Row* Near(int stream, float*, unsigned n, std::span<const hipk::NearRule> r) {
    assert(stream == 55 && n == kVocabRow && r.size() == 1 && r[0].inv_t == 0);
    ++searches;
    return &row;
  }
  void SettleAll() { ++settles; Check(fault == 7, "settle"); }
};
struct Slot {
  bool has_logits=false;
  void BeforeWrite(unsigned a, unsigned b) {assert(a == 6 && b > a);}
};
struct Filter { bool linear86=true; float window=7; };
struct Target { unsigned Sample(int* rng) const { ++*rng; return 13; } };
struct ISpeculativeTargetExecutor {
  int dense = 0;
  unsigned SampleLastLogits(sampling::SamplerState& s) {++dense; ++s.rng; return 13;}
};
struct NemoChonkTargetExecutor : ISpeculativeTargetExecutor {
  Slot slot;
  Slot* slot_=&slot;
  Shared shared;
  Shared* shared_=&shared;
  Session s;
  Session& session() {return s;}
  Filter f;
  Filter* filtered_=&f;
  bool pending_=false, sampled_=true, guided_=false, coupled_=false, valid=true;
  unsigned vocabulary=kVocabRow;
  int argmax=0;
  std::optional<Row> frontier87_;
  unsigned VocabularySize() { return vocabulary; }
  Row MakeListedRow(Row row, bool raw) { assert(raw); return row; }
  std::optional<Target> ListedTarget83(sampling::SamplerState&, Filter, Row) {
    if (!valid) return {};
    return Target{};
  }
  std::vector<unsigned> RowPredictions(float*,std::span<const int>, unsigned) {
    ++argmax;
    return {27};
  }
  void BeginPass(std::uint32_t, std::size_t, bool=false);
  unsigned ForwardToken(unsigned, unsigned, bool);
  unsigned SampleLastLogits(sampling::SamplerState&);
};
// BEGIN
// FORWARD

template<class F> void must_fail(F test) {
  try {test(); assert(false);} catch (const std::runtime_error&) {}
}
int main(int argc, char** argv) {
  assert(argc==3);
  const bool dense = std::string_view(argv[1])=="1", mtp = std::string_view(argv[2])=="1";
  for (float p : {0.f, 0.20f, std::nextafter(0.20f,1.f), 0.25f, 0.30f,
                  std::nextafter(0.30f,1.f), 1.f, NAN})
    assert(Engine::Cost79::Retain87(p) == (mtp && p>0.20f && p<=0.30f));
  for (int i=0;i<18;++i) {
    NemoChonkTargetExecutor x;
    Engine::Cost79 c;
    auto& sh=x.shared;
    auto& e=sh.e;
    e.solo79_=&c;
    c.trace=i!=1;
    c.carry87=1;
    switch(i) {
      case 2: sh.row.whole=false; break;
      case 3: sh.row.top.clear(); break;
      case 4: sh.row.winner86=-1; break;
      case 5: sh.row.winner86=kVocabRow; break;
      case 6: x.f.linear86=false; break;
      case 7: x.sampled_=false; break;
      case 8: x.coupled_=true; break;
      case 9: x.guided_=true; break;
      case 10: x.s.screened=true; break;
      case 11: x.vocabulary--; break;
      case 12: x.valid=false; break;
      case 13: x.filtered_=nullptr; break;
      case 14: e.solo79_=nullptr; break;
      case 15: sh.pending_.push_back(1); break;
      case 16: x.pending_=true; break;
      case 17: x.frontier87_=Row{}; break;
    }
    sampling::SamplerState sample;
    const bool ready=i!=14 && i!=15 && i!=16;
    const bool winner=!dense && (i<=1 || i==12 || i==15 || i==16 || i==17);
    const bool compact=winner && i!=12 && i!=16;
    assert(x.ForwardToken(4,6,true)==27);
    assert(sh.settles==!ready && c.saved87==ready && c.winner87==winner && x.argmax==!winner);
    assert(x.SampleLastLogits(sample)==13 && sample.rng==1 && x.dense==!compact);
    assert(!x.frontier87_);
    if (i==0) {
      c.cause87="worth"; c.offered87=1; c.p87=175; c.calls87=1; c.target_us87=3300;
      e.Mark87(1); e.Read87();
      assert(!records && !reads && c.trunk87==-1 && c.projection87==-1);
      for (int j=0;j<3;++j) { e.Mark87(j); e.Mark87(j); }
      e.Read87();
      assert(records==3 && reads==2);
      c.Report("mtp",0,0,4100);
    }
    assert(x.SampleLastLogits(sample)==13 && sample.rng==2 && x.dense==2-compact);
    x.frontier87_=Row{};
    assert(x.ForwardToken(4,6,false)==0 && !x.frontier87_ && e.syncs==1 && sh.settles==2-ready);
    must_fail([&]{ x.BeginPass(6,27); });
  }
  for (fault=1;fault<=7;++fault) {
    records=reads=0;
    NemoChonkTargetExecutor x;
    Engine::Cost79 c;
    auto& e=x.shared.e;
    e.solo79_=&c; c.trace=true;
    auto run=[&]{ for(int j=0;j<3;++j) e.Mark87(j); e.Read87(); };
    if (fault<=4) must_fail(run);
    else if (fault==5) {run();assert(c.trunk87==-1 && c.projection87==-1);}
    else if (!dense || fault==7) {
      must_fail([&]{x.ForwardToken(1,6,true);});
      assert(!x.frontier87_ && !c.winner87);
    }
  }
}
