// Run the actual seed.inc on 1024 cooperative lanes, preserving block barriers
// and allowing each wave to retire independently between barriers. CPU only.
#include <algorithm>
#include <array>
#include <bit>
#include <coroutine>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <numeric>
#include <random>
#include <vector>

using U = unsigned;
struct uint2 { U x, y; };
inline uint2 make_uint2(U x, U y) { return {x,y}; }
constexpr int kTopKThreads=1024, kWave=32;
inline U OrderedKey(float x) { return std::bit_cast<U>(x) ^ (x<0 ? ~0u : (1u<<31)); }
inline U atomicAdd(U* p, U n) { U v=*p; *p+=n; return v; }
struct Job {
  struct promise_type {
    Job get_return_object() { return {std::coroutine_handle<promise_type>::from_promise(*this)}; }
    std::suspend_always initial_suspend() noexcept { return {}; }
    std::suspend_always final_suspend() noexcept { return {}; }
    void return_void() {}
    void unhandled_exception() { std::abort(); }
  };
  std::coroutine_handle<promise_type> h;
};
struct Sync {
  U mask=0, mailbox[32]{};
  int block=0, votes=0, messages=0;
};
struct Barrier {
  Sync& s;
  bool await_ready() const noexcept { return false; }
  void await_suspend(std::coroutine_handle<>) { ++s.block; }
  void await_resume() {}
};
struct Vote {
  Sync& s; int lane; bool pass;
  bool await_ready() const noexcept { return false; }
  void await_suspend(std::coroutine_handle<>) {
    if (s.votes++%32==0) s.mask=0;
    if (pass) s.mask |= 1u<<lane;
  }
  U await_resume() { return s.mask; }
};
struct Shuffle {
  Sync& s; int lane; U value; int from, width;
  bool await_ready() const noexcept { return false; }
  void await_suspend(std::coroutine_handle<>) {
    ++s.messages; s.mailbox[lane]=value;
  }
  U await_resume() {
    if (width!=32 || from<0 || from>=width) std::abort();
    return s.mailbox[from];
  }
};
#include "ranges84.inc"
#define __shared__ static
#define __syncthreads() (co_await Barrier{sync})
#define __ballot(x) (co_await Vote{sync,lane,(x)})
#define __shfl(x,y,z) (co_await Shuffle{sync,lane,(x),(y),(z)})
#define __popc(x) std::popcount(x)
Job run(Sync& sync,int id,int pos84,int cap84, float* score,U s_prefix,U* cand_count_out) {
  struct { int x; } threadIdx{id};
  int t=1, ld_sample=32*cap84, lane=id%32;
  const float* sr=score+t*ld_sample;
#include "seed.inc"
}

static void require(bool p, const char* text) {
  if (!p) {std::fprintf(stderr,"wave check failed: %s\n",text); std::exit(2);}
}
void trial(int pos,int cap,int pattern,U seed) {
  std::mt19937 rng(seed);
  const int pitch=32*cap;
  constexpr U poison=0xdeadc0de;
  std::vector<uint2> storage(3*pitch/2,{poison,poison});
  auto* base=reinterpret_cast<float*>(storage.data());
  std::vector<float> sample(16384);
  for (auto& f:sample) f=pattern==0 ? 1.f : pattern==1 ? -1.f : float(int(rng()%13)-6);
  std::memcpy(base+pitch,sample.data(),sample.size()*4);
  const U threshold=OrderedKey(0);
  std::array<U,48> counts;
  counts.fill(poison);
  std::array<Sync,32> waves{};
  std::array<Job,1024> jobs{};
  for(int id=0;id<1024;++id) jobs[id]=run(waves[id/32],id,pos,cap,base,threshold,counts.data());
  std::array<int,32> order{}, lanes{};
  std::iota(order.begin(),order.end(),0);
  std::iota(lanes.begin(),lanes.end(),0);
  auto step=[&](int w,bool finish=false) {
    std::shuffle(lanes.begin(),lanes.end(),rng);
    for(int lane:lanes) {
      auto h=jobs[w*32+lane].h;
      require(!h.done(),"premature end");
      h.resume();
      require(h.done()==finish,"phase");
    }
  };
  std::shuffle(order.begin(),order.end(),rng);
  for(int w:order) {
    step(w);
    require(waves[w].block==32 && !waves[w].votes,"read barrier");
  }
  std::shuffle(order.begin(),order.end(),rng);
  for(int w:order) {
    for(int j=1;j<=8;++j) {
      step(w); require(waves[w].votes==32*j,"ballot");
      step(w); require(waves[w].messages==32*j,"shuffle");
    }
    step(w);
    require(waves[w].block==64,"publish barrier");
  }
  for(int w:order) step(w,true);
  for(auto j:jobs) j.h.destroy();
  // Independent oracle from whole 512-key blocks, in key order.
  std::array<U,16> expected{};
  std::vector<int> source(pos,-1);
  int end=pos/16*16;
  for(int first=0;first+512<=end;first+=512) {
    if(first>=4096 && first<end-4096) continue;
    for(int key=first;key<first+512;++key) {
      int i=first<4096 ? key : 16384-(end-key);
      if(sample[i]>=0) { source[key]=i; ++expected[(key/512)%16]; }
    }
  }
  for(int sp=0;sp<16;++sp) {
    require(counts[sp]==poison && counts[32+sp]==poison,"count guard");
    require(counts[16+sp]==expected[sp],"split count");
    for(U i=0;i<std::min(U(cap),expected[sp]);++i) {
      const auto p=storage[pitch/2+sp*cap+i];
      require(p.y<U(end) && int(p.y/512%16)==sp && source[p.y]>=0,"candidate or duplicate");
      require(p.x==OrderedKey(sample[source[p.y]]),"score");
      source[p.y]=-1;
    }
  }
  for(int i=0;i<pitch/2;++i)
    for(int k:{i,i+pitch})
      require(storage[k].x==poison && storage[k].y==poison,"row guard");
}
int main() {
  int n=0;
  for(int r=0;r<8192;r+=16) {
    int pos=114688+r+(r/16)%16;
    trial(pos,512,0,++n);
    trial(pos,4095,2,++n);
  }
  for(int pos:{49152,65024,129967,129536,129983,131071})
    for(int p=0;p<3;++p)
      for(int cap:{512,513,1023,1024,4095,4518})
        trial(pos,cap,p,++n);
  std::printf("PASS wave84 trials=%d\n",n);
}
