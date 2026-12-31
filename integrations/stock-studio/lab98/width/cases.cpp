// Generated fragments (@...) are copied from the supplied G88 source in host.py.
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <memory>
#include <numeric>
#include <random>
#include <set>
#include <stdexcept>
#include <vector>
#define __device__
#define __global__
#define __host__
#define __forceinline__ inline
#define __launch_bounds__(x)
using hipStream_t = int;
int waits;
int hipStreamSynchronize(int stream) { assert(stream == 13); return ++waits; }
void Check(int n, const char*) { assert(n == waits); }

namespace hipk {
struct alignas(16) float4 { float x,y,z,w; };
struct { int x,y; } blockIdx, threadIdx;
void __syncwarp() {}
void __syncthreads() {}
using std::min;
constexpr int kWave=32, kEmbd=3072, kGdpOutK=1536, kGdpProjRows=18528;
struct { int width,log,tail; } launch;
enum class GdpMegaRan { kNo, kMixer, kAll };
struct GdpMegaArgs;  // completed after the source declarations
unsigned vote(const int* ids, int n, int word, int e) {
  unsigned mask=0;
  for (int i=0; i<32 && word*32+i<n; ++i)
    if (ids[word*32+i]==e) mask |= 1u<<i;
  return mask;
}
// @device

// Two opposite channels, heads, values and subgroups per GDP ordinal.
constexpr int layers=2, lanes=2, size=kRecurKeys;
constexpr int first(int l) { return l*(kGdpChannels-kConvGroup+31); }
constexpr int offset(int l) { return l*(kGdpHeads*kGdpValue*kGdpKey-size); }
int settled;
void GdpSettle(hipStream_t st, const GdpSettleList& a) {
  assert(st==13 && a.n==layers && a.replay.n>0);
  ++settled;
  for (blockIdx.y=0; blockIdx.y<a.n; ++blockIdx.y)
    for (int l=0; l<lanes; ++l) {
      threadIdx.x=31*l;
      blockIdx.x=(kSettleConv-1)*l;
      GdpSettleKernel(a);
      blockIdx.x=l ? kSettleWaves-1 : kSettleConv;
      GdpSettleKernel(a);
    }
}
} // namespace hipk
using namespace hipk;

struct Session {
  // @session
  struct Gdp { float* state; float* conv; };
  std::vector<Gdp> gdp;
  std::vector<int> history_;
  std::size_t pos_{};
  ~Session();
};
struct Engine {
  // @rows
  struct Lane { Session* s; };
  struct Kept { Session* s; int n; };
  std::vector<Lane> verify_lanes_;
  Session* verify_session_{};
  int verify_tree_mode_{}, verify_rows_{}, log_side_{};
  bool verify_logged_{}, mtp_loaded_=true;
  struct { int ev[1]={1}; } gpu88_;
  int scratch=0, *decode_scratch_=&scratch;
  std::size_t verify_pos0_{};
  int stream_=13;
  float* logs_{};
  std::shared_ptr<Session::LogOwners> log_owners_=std::make_shared<Session::LogOwners>();
  void AcceptBatch(const Kept*) { throw std::logic_error("unexpected batch"); }
  void MtpFollow(const Session& s,int&,std::size_t p,int keep) {
    assert(p+keep==s.pos_ && s.pos_==s.history_.size());
    ++scratch;
  }
  void Accept(Session&,int);
  void KeepRows(Session&,int,int,std::uint32_t);
  void NextLog();
  GdpReplay TakeReplay(Session&);
  struct Trace { int prev,keep,replay,settled; };
  GdpReplay begin(Session& s,int rows,Trace& p) {
    verify_rows_=rows; verify_session_=&s; verify_pos0_=s.pos_;
    struct { bool log{},prefill{}; int log_side{},captures{}; GdpReplay replay[1]{}; } sc;
    // @pass
    return sc.replay[0];
  }
};
// @log

// Synthetic coefficients, independent of speculative width. One token per position.
float proj(int token,int layer,int ch) { return token+layer*1024+ch/32768.f; }
float key(int token,int layer,int l,int i,int step) {
  return ((token*17+layer*11+l*7+i*19+step*13)%127-64)/128.f;
}
float delta(int token,int layer,int l,int step) {
  return ((token*23+layer*5+l*37+step*31)%89-42)/64.f;
}
float decay(int token,int layer,int l) { return -(1+(token+layer+l)%11)/16.f; }

struct Sample {
  float state[layers][lanes][size]{}, hist[layers][lanes][3][4]{};
  bool operator==(const Sample&) const = default;
  void append(int token) {
    for (int b=0;b<layers;++b) for(int l=0;l<lanes;++l) {
      for (int i=0;i<size;++i) {
        float& v=state[b][l][i];
        v *= std::exp(decay(token,b,l));
        for (int j=0;j<3;++j) v=std::fma(key(token,b,l,i,j),delta(token,b,l,j),v);
      }
      auto& h=hist[b][l];
      for (int i=0;i<4;++i) {
        h[0][i]=h[1][i]; h[1][i]=h[2][i];
        h[2][i]=proj(token,b,first(l)+32*i);
      }
    }
  }
};

struct Store {
  std::vector<float> state=std::vector<float>(layers*196608);
  std::vector<float> hist=std::vector<float>(layers*3*kGdpChannels);
  Session s;
  Sample expected{};
  Store() {
    s.gdp={{state.data(),hist.data()},{nullptr,nullptr},
           {state.data()+196608,hist.data()+3*kGdpChannels}};
  }
  void put(const Sample& v) {
    for(int b=0;b<layers;++b) for (int l=0;l<lanes;++l) {
      auto g=s.gdp[2*b];
      std::copy_n(v.state[b][l],size,g.state+offset(l));
      for(int t=0;t<3;++t) for(int i=0;i<4;++i)
        g.conv[t*kGdpChannels+first(l)+32*i]=v.hist[b][l][t][i];
    }
  }
  Sample read() const {
    Sample v{};
    for(int b=0;b<layers;++b) for (int l=0;l<lanes;++l) {
      auto g=s.gdp[2*b];
      std::copy_n(g.state+offset(l),size,v.state[b][l]);
      for(int t=0;t<3;++t) for(int i=0;i<4;++i)
        v.hist[b][l][t][i]=g.conv[t*kGdpChannels+first(l)+32*i];
    }
    return v;
  }
  void reset(int base) {
    assert(!s.pending_.owners);
    expected={}; s.pos_=0; s.history_.clear();
    s.prev88_=s.keep88_=s.settled88_=0;
    for(int i=0;i<5;++i) { expected.append(base+i); s.history_.push_back(base+i); ++s.pos_; }
    put(expected);
  }
  void consume(GdpReplay rp) {
    if (!rp.n) return;
    Sample out{};
    for(int b=0;b<layers;++b) for (int l=0;l<lanes;++l) {
      auto g=s.gdp[2*b];
      const auto r=ReplayOf(rp,b);
      auto& v=out.state[b][l];
      std::copy_n(g.state+offset(l),size,v);
      GdpReplayRows(23*l,63*l,7*l,r,v);
      for(int t=0;t<3;++t) for(int i=0;i<4;++i)
        out.hist[b][l][t][i]=GdpReplayedInput(g.conv,r,kGdpChannels,t-3,first(l)+32*i);
    }
    put(out);
  }
};

void dispatch(int n,GdpReplay replay) {
  unsigned sync=0;
  float x{};
  GdpMegaArgs a{n,&sync,{&sync},{18528,3072,true,&x},{3072,1536,true,&x},&x,
                n>1?&x:nullptr,replay};
  launch={};
  auto path=GdpLayerMega(13,a);
  if(n==8) {
    assert(path==GdpMegaRan::kNo && launch.width==0);
    // Stand-in for the branch after the separate matrix multiply.
    assert(GdpDecodeFused(13,&x,18528,&x,&x,&x,kGdpChannels,n,0,0,0,&x,&x,&x,&x,
                          &x,&x,0,&x,0,&x,0,&sync,replay,&x,a.waits));
  } else assert(path==(n==1?GdpMegaRan::kAll:GdpMegaRan::kMixer));
  assert(launch.width==n && launch.log==(n>1 || replay.n>0) && launch.tail==(n==1));
}
void log_row(Engine& e,int row,int token) {
  for(int b=0;b<layers;++b) {
    auto log=RowLog(e.logs_,b,e.log_side_,row);
    for(int l=0;l<lanes;++l) {
      log.g[l*23]=decay(token,b,l);
      for (int i=0;i<4;++i)
        log.proj[first(l)+32*i]=proj(token,b,first(l)+32*i);
      for(int j=0;j<3;++j) {
        log.delta[j*1536+l*1535]=delta(token,b,l,j);
        for(int i=0;i<size;++i)
          log.conv[3072+j*3072+l*(3072-size)+i]=key(token,b,l,i,j);
      }
    }
  }
}

void step(Engine& e,Store& a,int n,int keep,int base) {
  auto& s=a.s;
  const auto pos=s.pos_;
  const int old=s.prev88_, k=s.keep88_, pending=s.pending_.replay.n;
  Engine::Trace t{};
  auto rp=e.begin(s,n,t);
  assert(t.prev==old && t.keep==k && t.replay==pending && t.settled==s.settled88_);
  assert(!s.pending_.owners && rp.n==pending && !s.pending_.replay.n);
  s.settled88_=0;
  dispatch(n,rp);
  a.consume(rp);
  assert(a.read()==a.expected);
  const auto before=a.read();
  for(int i=0;i<n;++i) {
    s.history_.push_back(base+i);
    if(n>1) log_row(e,i,base+i);
    if(i<keep) a.expected.append(base+i);
  }
  if(n==1) a.put(a.expected); // direct path has no log, synthetic direct update
  const auto calls=e.scratch;
  e.Accept(s,keep);
  assert(s.pos_==pos+keep && s.history_.back()==base+keep-1 && calls+1==e.scratch);
  assert(s.prev88_==n && s.keep88_==keep && !e.verify_session_);
  assert(a.read()==(n>1?before:a.expected));
  assert(s.pending_.replay.n==(n>1?keep:0));
  for(int i=0;i<s.pending_.replay.n;++i) assert(s.pending_.replay.Row(i)==i);
}

void settle(Store& a) {
  int before=waits, queued=settled;
  bool pending=a.s.pending_.replay.n!=0;
  a.s.SettleRollback(true);
  a.s.SettleRollback(true);
  assert(a.read()==a.expected && !a.s.pending_.owners);
  assert(waits-before==pending && settled-queued==pending);
}

Sample trial(Engine& e,Store& a,Store& b,int prev,int kept,int n,int keep,bool restore) {
  a.reset(7);
  step(e,a,prev,kept,23);
  step(e,a,n,keep,43);
  if(restore) {
    settle(a);
    // Explicit host copy of the sampled state to disjoint storage.
    b.reset(10);
    b.put(a.read());
    b.expected=a.expected;
    b.s.pos_=a.s.pos_;
    b.s.history_=a.s.history_;
    a.put({});
  }
  auto& s=restore?b:a;
  step(e,s,7,3,83);
  step(e,s,8,8,99);
  settle(s);
  for(auto& side:e.log_owners_->side) assert(side.empty());
  return s.read();
}

void compare(Engine& e,Store& a,Store& b) {
  int cases=0,pairs=0;
  for(int prev=1;prev<=8;++prev) for(int kept=1;kept<=prev;++kept)
    for(int n=1;n<=8;++n) for(int keep=1;keep<=n;++keep) {
      auto expected=trial(e,a,b,prev,kept,n,keep,false);
      assert(expected==trial(e,a,b,prev,kept,n,keep,true));
      ++cases;
      if(n<8) {
        assert(expected==trial(e,a,b,prev,kept,n+1,keep,false));
        assert(expected==trial(e,a,b,prev,kept,n+1,keep,true));
        ++pairs;
      }
    }
  std::cout<<"gdp transitions="<<cases<<" adjacent_pairs="<<pairs<<" trials="<<2*(cases+pairs)<<"\n";
}

void ownership(Engine& e,Store& a,Store& b) {
  a.reset(10); b.reset(20);
  int q=settled, w=waits;
  step(e,a,8,7,30);
  step(e,b,7,2,40);
  assert(a.s.pending_.owners && b.s.pending_.owners && q==settled);
  step(e,b,8,1,50); // first side reused, A must be materialized before overwrite
  assert(!a.s.pending_.owners && a.s.settled88_==7 && a.read()==a.expected);
  assert(q+1==settled && w==waits);
  step(e,a,2,2,60);
  settle(a); settle(b);
  {
    Store abandoned;
    abandoned.reset(80);
    step(e,abandoned,4,3,90);
  }
  assert(e.log_owners_->side[e.log_side_].empty());
  for(int i=0;i<4;++i) {
    a.reset(1); b.reset(2);
    Engine::Trace t{};
    e.begin(a.s,3,t);
    bool failed=false;
    try { e.Accept(i==2?b.s:a.s,i==0?0:i==1?4:i==3?-1:1); }
    catch (const std::logic_error&) { failed=true; }
    assert(failed && !a.s.pending_.owners && e.verify_session_==&a.s && a.s.pos_==5);
    e.verify_session_=nullptr;
  }
  for(int n=2;n<=3;++n) {
    a.reset(2);
    e.NextLog();
    for(int i=0;i<4;++i) log_row(e,i+8,31+i);
    e.KeepRows(a.s,8,n,n==2?0x30u:0x310u);
    a.expected.append(31);
    if(n==3) a.expected.append(32);
    a.expected.append(34);
    settle(a);
  }
  // Negative controls: wrong path order, extra discarded row, lost replay.
  for(int i=0;i<3;++i) {
    a.reset(10);
    step(e,a,8,3,45);
    auto rp=e.TakeReplay(a.s);
    if(i==0) rp.path=0x201u;
    if(i==1) ++rp.n;
    if(i==2) rp.n=0;
    a.consume(rp);
    assert(!(a.read()==a.expected));
  }
  std::cout<<"gdp owner reuse, destructor, invalid keep, branch paths, 3 injected faults passed\n";
}

using Routes=std::vector<std::int32_t>;
struct Counts {
  int groups{},slots{},used{},singles{};
  void add(Counts other) {
    groups+=other.groups; slots+=other.slots; used+=other.used; singles+=other.singles;
  }
};

template<int M>
Counts count(const int* ids,int n) {
  Counts out{};
  std::vector<int> seen(n);
  for(int y=0;y<n;++y) {
    int entries[M]{}, m=-1, shared=0;
    for(int lane=0;lane<(M==8?32:1);++lane) {
      threadIdx.x=lane;
      int answer=MoeGroupEntries<M>(ids,n,y,entries,&shared);
      if(!lane) m=answer;
      assert(m==answer);
    }
    const bool lead=std::find(ids,ids+y,ids[y])==ids+y;
    assert(lead==(m>0));
    if(!lead) continue;
    int slot=0;
    for(int j=y;j<n;++j) if(ids[j]==ids[y]) {
      assert(slot<m && entries[slot++]==j && !seen[j]++);
    }
    assert(slot==m && m<=M);
    out.add({1,M,m,m==1});
  }
  assert(out.used==n && std::all_of(seen.begin(),seen.end(),[](int s){return s==1;}));
  return out;
}

void groups() {
  std::mt19937 rng(88);
  Routes pool(kExperts);
  std::iota(pool.begin(),pool.end(),0);
  for(int n=5;n<=8;++n) {
    int extra=0,base=0,slots=0,splitSlots=0,singles=0,splitSingles=0;
    for(int seed=0;seed<258;++seed) {
      Routes ids;
      for(int r=0;r<n;++r) {
        if(seed<2) {
          for(int i=0;i<kUsed;++i) ids.push_back(i+seed*r*kUsed);
        } else {
          int span=16+((seed-2)%32)*16;
          // Reproducible across standard libraries.
          std::iota(pool.begin(),pool.begin()+span,0);
          for(int i=0;i<kUsed;++i) {
            std::swap(pool[i],pool[i+rng()%(span-i)]);
            ids.push_back(pool[i]);
          }
        }
      }
      auto wide=count<8>(ids.data(),n*kUsed);
      auto split=count<4>(ids.data(),4*kUsed);
      auto rest=ids.data()+4*kUsed;
      switch(n) {
        case 5: split.add(count<1>(rest,kUsed)); break;
        case 6: split.add(count<2>(rest,2*kUsed)); break;
        case 7: split.add(count<3>(rest,3*kUsed)); break;
        case 8: split.add(count<4>(rest,4*kUsed)); break;
      }
      std::set<int> left(ids.data(),rest), right(rest,ids.data()+n*kUsed);
      int shared=0;
      for(int e:left) shared+=right.contains(e);
      assert(split.groups==static_cast<int>(left.size()+right.size()));
      assert(split.groups-wide.groups==shared && split.used==wide.used);
      if(seed==0) assert(wide.groups==10 && split.groups==20);
      if(seed==1) assert(wide.groups==split.groups && wide.groups==10*n);
      if(seed>=2) {
        base+=wide.groups; extra+=shared; slots+=wide.slots; splitSlots+=split.slots;
        singles+=wide.singles; splitSingles+=split.singles;
      }
    }
    std::cout<<"rows="<<n<<" synthetic=256 assignments="<<n*256*kUsed
             <<" groups="<<base<<" split_extra="<<extra<<" capacity="<<slots
             <<" split_capacity="<<splitSlots<<" singles="<<singles
             <<" split_singles="<<splitSingles<<"\n";
  }
}

int main() {
  Engine e;
  std::vector<float> logs(layers*kLogStride);
  e.logs_=logs.data();
  Store a,b;
  compare(e,a,b);
  ownership(e,a,b);
  groups();
}
