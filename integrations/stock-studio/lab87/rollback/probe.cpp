// Host adapters only. check.py supplies pinned upstream functions in a temporary directory.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <memory>
#include <optional>
#include <span>
#include <stdexcept>
#include <string_view>
#include <type_traits>
#include <vector>

using hipStream_t = int;
static int waits = 0;
int hipStreamSynchronize(int) { return ++waits; }
void Check(int, const char*) {}
void require(bool ok, const char* message) {
  if (!ok) throw std::runtime_error(message);
}
template<class F> void reject(F f, std::string_view expected) {
  try { f(); } catch (const std::logic_error& e) {
    require(e.what() == expected, "wrong guard");
    return;
  }
  throw std::runtime_error("missing guard");
}
namespace hipk {
struct float4 { float x,y,z,w; };
static_assert(sizeof(float4) == 4*sizeof(float));
struct GdpReplay;
void capture(const GdpReplay&);
#define __host__
#define __device__
#define __forceinline__ inline
#include "hip.inc"
#undef __forceinline__
#undef __device__
#undef __host__
static_assert(std::is_same_v<decltype(GdpReplay::path), std::uint64_t>);
GdpReplay captured{}, settled{};
int launches = 0, settlements = 0;
void capture(const GdpReplay& r) { captured = r; ++launches; }
void GdpSettle(hipStream_t, const GdpSettleList& list) {
  require(list.n == 2 && list.log_stride == 32*(18528+16896+4608+24), "settle list");
  settled = list.replay;
  ++settlements;
}
GdpReplay launch(GdpReplay r, int rows) {
  unsigned marker = 0;
  auto before = launches;
  const bool ran = GdpDecodeFused(0,nullptr,0,nullptr,nullptr,nullptr,kGdpChannels,rows,
      0,0,0,nullptr,nullptr,nullptr,nullptr,nullptr,nullptr,0,nullptr,0,nullptr,0,&marker,
      r,nullptr,WaitBound{&marker});
  require(ran == (rows >= 1 && rows <= 64) && launches == before + ran, "launch guard");
  return ran ? captured : GdpReplay{};
}
}
#include "batch.inc"
#if REVISION == 2664
namespace hip {
struct DeviceLoraPlan {
  static bool Compatible(const DeviceLoraPlan* a, const DeviceLoraPlan* b) {
    return bool(a)==bool(b);
  }
};
void ReportNonfiniteLora(void*) { throw std::logic_error("unreported nonfinite"); }
}
#endif
struct Session {
#include "session.inc"
  hipk::GdpReplay seen{};
  void BackRows(std::size_t, std::size_t) {}
};
struct Engine {
#include "engine.inc"
  struct Scratch {
#include "scratch.inc"
    bool prefill = false;
    int rows = 16, captures = 0, tree_mode = 0;
  } scratch{}, *decode_scratch_ = &scratch;
#if REVISION == 2664
  std::vector<std::uint32_t> injected;
  int check = 0;
  std::span<const std::uint32_t> LoraLogitFlags(int, int rows) {
    require(injected.size()==std::size_t(rows), "incomplete injected flags");
    return injected;
  }
#endif
  bool mtp_loaded_ = false;
  std::size_t max_context_ = 100;
  hipStream_t stream_ = 0;
  void MtpFollow(Session&,Scratch&,std::size_t,int) { throw std::logic_error("MTP"); }
  void LanesFollow(auto&,auto&,auto&) { throw std::logic_error("MTP"); }
  void observe(Session& s, hipk::GdpReplay r) { s.seen = r; }
  void Pass(Session& s,Scratch& sc,const std::int32_t* tokens_host,int rows,int,float*,void*,bool) {
    auto pos0 = s.pos_;
#include "pass.inc"
  }
};
#include "impl.inc"
#include "lanes.inc"
static_assert(Engine::kMaxVerifyRows == 8 && Engine::kMaxCopyRows == 16 &&
              Engine::kMaxBatchRows == 16);
using Tokens = std::vector<std::int32_t>;
Tokens sequence(int base, int n) {
  Tokens t;
  for (int i=0; i<n; ++i) t.push_back(base + i);
  return t;
}
// Independent layout writer, no RowLog or replay.Row in the oracle.
void seed(Engine& e, int offset, const Tokens& ids) {
  for (int b=0;b<2;++b) {
    float* base = e.logs_ + (2*b+e.log_side_)*16*(18528+16896+4608+24);
    for (int i=0; i<int(ids.size()); ++i) {
      int row = offset+i;
      float v = ids[i]+1000*b;
      base[row*18528 + 16895] = v;
      base[16*(18528+16896+4608) + row*24 + 23] = -0.125f;
      for (int step=0; step<3; ++step) {
        base[16*(18528+16896) + row*4608 + step*1536+1535] = step+1;
        for (int j=0; j<16; ++j)
          base[16*18528 + row*16896 + 3072 + step*3072 + 3056+j] = v+j+step;
      }
    }
  }
}
struct State {
  float keys[16]{};
  std::array<float,3> history{-3,-2,-1};
};
void reference(State& s, const Tokens& kept, int b) {
  for (int id : kept) {
    float v = id+1000*b;
    s.history = {s.history[1],s.history[2],v};
    for (int j=0;j<16;++j) {
      s.keys[j] *= std::exp(-0.125f);
      for (int step=0;step<3;++step)
        s.keys[j] = std::fma(v+j+step,float(step+1),s.keys[j]);
    }
  }
}
void replay(State& s, hipk::GdpReplay r) {
  std::vector<float> hist(3*16896);
  for (int i=0;i<3;++i) hist[(i+1)*16896-1] = s.history[i];
  for (int i=0;i<3;++i)
    s.history[i] = hipk::GdpReplayedInput(hist.data(),r,16896,i-3,16895);
  hipk::GdpReplayRows(23,63,7,r,s.keys);
}
bool equal(const State& a, const State& b) {
  return a.history == b.history && std::equal(a.keys,a.keys+16,b.keys);
}
int detected = 0;
void compare(hipk::GdpReplay pending, const Tokens& kept, int rows, State (&state)[2]) {
  require(pending.n == int(kept.size()), "kept length");
  for (int b=0;b<2;++b) {
    auto r = hipk::launch(ReplayOf(pending,b),rows);
    auto expected = state[b], broken = state[b];
    reference(expected,kept,b);
    replay(state[b],r);
    require(equal(state[b],expected), "wrong history or recurrence");
    for (int i=0;i<r.n;++i) require(r.Row(i)==i, "wrong nibble");
    // Discard upper half without introducing a 32-bit shift by >=32.
    r.path &= 0xffffffffULL;
    replay(broken,r);
    bool different = !equal(broken,expected);
    require(different == (r.n>8), "truncation control");
    detected += different;
  }
}
void chain(Engine& e, int n) {
  Session s;
  State states[2];
  Tokens input = sequence(11,16), kept = sequence(11,n);
  e.Verify(s,input,nullptr);
  seed(e,0,input);
  reject([&]{e.AcceptTree(s,16);},"nemochonk: AcceptTree without its Verify");
  reject([&]{e.Accept(s,0);},"nemochonk: Accept without its Verify");
  e.AcceptTree(s,n-1);
  require(s.history_ == kept && s.pos_ == kept.size(), "accepted prefix");
  Tokens correction{99,100};
  e.Verify(s,correction,nullptr);
  seed(e,0,correction);
  compare(s.seen,kept,2,states);
  e.Accept(s,1);
  kept.push_back(99);
  e.Verify(s,Tokens{101},nullptr);
  compare(s.seen,{99},1,states);
  e.Accept(s,1);
  kept.push_back(101);
  require(s.history_==kept && s.pos_==kept.size() && !Engine::TakeReplay(s).n,
          "correction or duplicate replay");
}
void batch(Engine& e) {
  Session a,b;
  Session* sessions[] = {&a,&b};
  Tokens aa=sequence(21,8), bb=sequence(41,8), nine=sequence(41,9);
  std::span<const std::int32_t> parts[] = {aa,nine};
  reject([&]{e.VerifyBatch(sessions,parts,nullptr);},"nemochonk: verify rows out of range");
  Session c;
  Session* triple[] = {&a,&b,&c};
  Tokens tail{78};
  std::span<const std::int32_t> overflow[] = {aa,bb,tail};
  reject([&]{e.VerifyBatch(triple,overflow,nullptr);},"nemochonk: batch rows");
  Session* duplicate[] = {&a,&a};
  parts[1] = bb;
  reject([&]{e.VerifyBatch(duplicate,parts,nullptr);},"nemochonk: a session twice in one batch");
  e.VerifyBatch(sessions,parts,nullptr);
  seed(e,0,aa);
  seed(e,8,bb);
  reject([&]{e.Accept(a,9);},"nemochonk: Accept keep out of range");
  e.Accept(b,8);
  e.Accept(a,7);
  const Tokens kept = sequence(21,7);
  require(a.history_==kept && b.history_==bb, "lane prefix");
  e.VerifyBatch(sessions,parts,nullptr);
  State first[2],second[2];
  compare(a.seen,kept,8,first);
  compare(b.seen,bb,8,second);
  e.Accept(a,1);
  e.Accept(b,1);
  require(Engine::TakeReplay(a).n==1 && Engine::TakeReplay(b).n==1,"batch cleanup");
}
void settle(Engine& e, bool recycle) {
  Session s;
  float dummy = 0;
  s.gdp = {{&dummy,&dummy},{},{&dummy,&dummy}};
  auto ids = sequence(61,16);
  e.Verify(s,ids,nullptr);
  seed(e,0,ids);
  e.Accept(s,15);
  int before = hipk::settlements, syncs = waits;
  if (recycle) {
    e.NextLog();
    require(hipk::settlements == before, "early settle");
    e.NextLog();
  } else s.SettleRollback(true);
  s.SettleRollback(true);
  require(hipk::settlements == before+1 && waits==syncs+!recycle && !Engine::TakeReplay(s).n,
          "settle once");
  State states[2];
  ids.pop_back();
  compare(hipk::settled,ids,1,states);
}
#if REVISION == 2664
#include "batch2664.inc"
#else
using VerifySignature = void (Engine::*)(std::span<Session* const>,
    std::span<const std::span<const std::int32_t>>, float*, std::optional<float>);
static_assert(std::is_same_v<decltype(&Engine::VerifyBatch), VerifySignature>);
#endif
int main() {
  std::vector<float> logs(2*kLogStride);
  Engine e;
  e.logs_=logs.data();
  Session s;
  for (int n : {0,17})
    reject([&]{e.Verify(s,sequence(1,n),nullptr);},"nemochonk: verify rows out of range");
  for (int n=1;n<=16;++n) chain(e,n);
  batch(e);
#if REVISION == 2664
  failed_lanes(e);
#endif
  settle(e,false);
  settle(e,true);
  hipk::launch({},0);
  hipk::launch({},65);
  require(e.log_owners_->side[0].empty() && e.log_owners_->side[1].empty(), "owner leak");
  require(detected==20,"negative control count");
  require(hipk::launches==(REVISION==2664 ? 108 : 72), "launch count");
  std::cout << "PASS #" << REVISION << " host only: 16 prefixes + corrections, batch 8+8, 2 settle paths, "
            << detected << " truncated replay mismatches, " << hipk::launches << " launch captures\n";
}
