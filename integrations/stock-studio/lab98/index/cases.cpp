#include <algorithm>
#include <array>
#include <bit>
#include <cassert>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <immintrin.h>
#include <memory>
#include <optional>
#include <random>
#include <span>
#include <stdexcept>
#include <string_view>
#include <vector>
namespace sampling { using TokenId = std::uint32_t; }
struct Engine {
  static constexpr int kDraftDepth=3, kLookupDepth=7, kMaxVerifyRows=8;
};
// @g88
namespace sse {
// @sse2
}

using Id=std::int32_t;
using End=std::uint32_t;
using History=std::span<const Id>;
using Tokens=std::vector<sampling::TokenId>;
using Context=std::vector<Id>;
using std::size_t;
static_assert(kLookupMinMatch==8 && kLookupMaxMatch==32 && kLookupWindow==262144);

// Own the history to make in-place edits without rollback impossible. Links
// carry offsets only. Forking produces disjoint storage by copying the vectors.
class Slot {
  Context h;
  std::vector<End> head,previous;
  size_t capacity;

  static End bucket(const Id* seven,Id tail,size_t buckets) {
    End v=0;
    for(int j=0;j<7;++j) v=std::rotl(v,5)^static_cast<End>(seven[j]);
    v=(v^static_cast<End>(tail))*2654435761u;
    return (v^(v>>16))&(buckets-1);
  }
  End key() const {
    return bucket(h.data()+h.size()-8,h.back(),head.size());
  }
 public:
  Slot(History history,size_t max,size_t buckets=65536):head(buckets),capacity(max) {
    if(!std::has_single_bit(buckets) || max>UINT32_MAX || history.size()>max)
      throw std::invalid_argument("invalid geometry");
    h.reserve(max);
    previous.reserve(max);
    for(auto id:history) append(id);
  }
  Slot(const Slot& src):head(src.head),capacity(src.capacity) {
    h.reserve(capacity); previous.reserve(capacity);
    h.assign(src.h.begin(),src.h.end());
    previous.assign(src.previous.begin(),src.previous.end());
  }
  Slot& operator=(const Slot&)=delete;
  History history() const { return h; }
  size_t bytes() const { return sizeof(End)*(head.capacity()+previous.capacity()); }
  void append(Id id) {
    if(h.size()>=capacity) throw std::length_error("slot full");
    h.push_back(id);
    End older=0;
    if(h.size()>=8) {
      auto& newest=head[key()];
      older=newest;
      newest=static_cast<End>(h.size());
    }
    previous.push_back(older);
  }
  void rollback(size_t len) {
    if(len>h.size()) throw std::out_of_range("future checkpoint");
    while(h.size()>len) {
      if(h.size()>=8) {
        auto& newest=head[key()];
        assert(newest==h.size());
        newest=previous.back();
      }
      h.pop_back();
      previous.pop_back();
    }
  }

  template<size_t Limit>
  [[gnu::noinline]] Match81 find(Id current,size_t depth,bool* fallback=nullptr) const {
    static_assert(Limit==8 || Limit==32);
    if(fallback) *fallback=false;
    if(!depth || depth>h.size() || h.size()-depth<8) return {};
    const auto n=h.size()+1, lo=n>kLookupWindow?n-kLookupWindow:0;
    const auto* suffix=h.data()+n-8;
    auto end=head[bucket(suffix,current,head.size())];
    unsigned examined=0;
    Match81 best{};
    for(;end>=lo+8;end=previous[end-1]) {
      if(++examined>32) {
        if(fallback) *fallback=true;
        return Find81<Limit>(h,static_cast<End>(current),depth);
      }
      if(end>n-depth || h[end-1]!=current ||
         !std::equal(suffix,suffix+7,h.data()+end-8)) continue;
      size_t len=8;
      while(len<Limit && len<end-lo && h[end-1-len]==h[n-1-len]) ++len;
      if(len>best.length) best={len,end};
      if(len==Limit) break;
    }
    return best;
  }
  Tokens drafts(Id current,size_t depth,size_t longer) const {
    auto [len,end]=find<32>(current,depth);
    if(!len) return {};
    Tokens out;
    auto take=std::min(len>=16?longer:depth,h.size()+1-end);
    out.reserve(take);
    for(size_t j=end;j<end+take;++j)
      out.push_back(j<h.size()?h[j]:current);
    return out;
  }
};

// Independent chronological search on an explicit sequence including current.
Match81 oracle(History h,Id current,size_t depth,size_t max) {
  if(!depth || depth>h.size() || h.size()-depth<8) return {};
  Context seq(h.begin(),h.end());
  seq.push_back(current);
  const size_t n=seq.size(), lo=n>262144?n-262144:0;
  Match81 result{};
  for(size_t i=lo+8;i<=n-depth;++i) {
    size_t len=0;
    while(len<max && len<i-lo && seq[i-len-1]==seq[n-len-1]) ++len;
    if(len>=8 && len>=result.length) result={len,i};
  }
  return result;
}

size_t cases,found,falls;
template<size_t limit>
void check_match(const Slot& s,Id c,size_t d) {
  bool fallback=false;
  auto got=s.find<limit>(c,d,&fallback);
  auto want=oracle(s.history(),c,d,limit);
  auto g88=Find81<limit>(s.history(),c,d);
  auto sse2=sse::Find81<limit>(s.history(),c,d);
  assert(got.length==want.length && got.end==want.end);
  assert(g88.length==want.length && g88.end==want.end);
  assert(sse2.length==want.length && sse2.end==want.end);
  falls+=fallback; found+=got.length>0;
}
void check(const Slot& s,Id c,size_t depth) {
  check_match<8>(s,c,depth);
  check_match<32>(s,c,depth);
  assert(s.drafts(c,depth,7)==LookupDrafts(s.history(),c,depth,7));
  ++cases;
}

void tests() {
  std::mt19937 rng(88);
  for(unsigned buckets:{1,16,65536}) {
    Slot slot({},2048,buckets);
    for(int n=0;n<1500;++n) {
      Id x=n%19<12?n%5:static_cast<Id>(rng());
      if(n%31==30) {
        size_t old=slot.history().size();
        for(int i=0;i<8;++i) slot.append(x+i);
        check(slot,x,3);
        slot.rollback(old);
        Slot fork(slot);
        fork.rollback(old/2);
        for(int i=0;i<36;++i) fork.append(-5);
        check(fork,-5,1);
        assert(slot.history().size()==old);
        assert(fork.history().data()!=slot.history().data());
      }
      check(slot,x,n%11);
      slot.append(x);
    }
    auto before=slot.history().size();
    try { slot.rollback(before+1); assert(false); }
    catch(const std::out_of_range&) {}
    assert(slot.history().size()==before);
    slot.rollback(0);
    check(slot,-5,SIZE_MAX);
    for(int i=0;i<2048;++i) slot.append(-5);
    try { slot.append(123); assert(false); }
    catch(const std::length_error&) {}
    check(slot,-5,3);
    check(slot,-5,SIZE_MAX);
  }
  for(size_t n:{131072,262143,262144,262145,262152}) {
    Context h(n-1,-50);
    for(int k=0;k<8;++k) h[k]=k+1;
    for(int k=0;k<7;++k) h[n-8+k]=k+1;
    Slot s(h,n+32);
    check(s,8,3);
    assert((s.find<32>(8,3).length==8)==(n<=262144));
    Slot fork(s);
    for(int k=0;k<32;++k) fork.append(42);
    check(fork,42,1);
    fork.rollback(n-1);
    check(fork,8,3);
    check(s,8,3);
  }
  Context dense(131071,7);
  dense[dense.size()-8]=9;
  Slot repeated(dense,131072);
  bool fallback=false;
  auto best=repeated.find<32>(7,3,&fallback);
  assert(fallback && best.length==8);
  check(repeated,7,3);
  assert(cases>4700 && found>500 && falls>100);
  std::printf("L06 avx2=%d cases=%zu hits=%zu fallback=%zu bytes=%zu\n",
              !!__builtin_cpu_supports("avx2"),cases,found,falls,repeated.bytes());
}

using Clock=std::chrono::steady_clock;
using Times=std::vector<double>;
double median(Times t) {
  std::sort(t.begin(),t.end());
  return t.at(t.size()/2);
}
template<class F>
double time_us(F f,size_t count=1) {
  const auto start=Clock::now();
  f();
  return std::chrono::duration<double,std::micro>(Clock::now()-start).count()/count;
}

using Call=Match81(*)(const Slot&,Id);
template<int version>
[[gnu::noinline]] Match81 search(const Slot& s,Id c) {
  if constexpr(version==0) return Find81<32>(s.history(),c,3);
  if constexpr(version==1) {
    auto m=sse::Find81<32>(s.history(),c,3);
    return {m.length,m.end};
  }
  return s.find<32>(c,3);
}
void bench() {
  std::mt19937 rng(92);
  constexpr size_t n=131072, count=8, updates=4096, repeats=8;
  const char* names[]={"miss","near32","old16","dense8","uniform_gap","distant32","ties8"};
  std::puts("case,build_us,fork_us,append_us,rollback_us,release_us,g88_us,sse2_us,index_us,falls");
  for(int mode=0;mode<7;++mode) {
    std::array<Context,count> inputs;
    std::array<std::unique_ptr<Slot>,count> slots;
    int fall_count=0;
    for(size_t i=0;i<count;++i) {
      auto& c=inputs[i];
      c.resize(n);
      for(auto& id:c) id=rng()%(mode==3?8:131071);
      if(mode==0) c.back()=-1;
      if(mode==1) std::fill_n(c.end()-64,64,7);
      if(mode==2) std::copy_n(c.end()-16,16,c.end()-4112-i);
      if(mode==4) {
        std::fill(c.begin(),c.end(),7); c[n-2-i%6]=9;
      }
      if(mode==5) std::copy_n(c.end()-32,32,c.begin()+i);
      if(mode==6) {
        std::fill(c.begin(),c.end(),7); c[n-9]=9;
      }
      slots[i]=std::make_unique<Slot>(History(c).first(n-1),n);
      check(*slots[i],c.back(),3);
      bool fell=false;
      slots[i]->find<32>(c.back(),3,&fell);
      fall_count+=fell;
    }
    Times duration[3],build,fork,append,rollback,release;
    Call fn[]={search<0>,search<1>,search<2>};
    for(int r=0;r<=9;++r) {
      auto i=r%count;
      std::unique_ptr<Slot> test,copy;
      double init=time_us([&]{test=std::make_unique<Slot>(History(inputs[i]).first(n-1),n);});
      double dup=time_us([&]{copy=std::make_unique<Slot>(*test);});
      double back=time_us([&]{copy->rollback(n-1-updates);},updates);
      double add=time_us([&]{
        for(auto id:History(inputs[i]).subspan(n-1-updates,updates)) copy->append(id);
      },updates);
      auto now=copy->find<32>(inputs[i].back(),3);
      auto was=test->find<32>(inputs[i].back(),3);
      assert(now.length==was.length && now.end==was.end);
      double drop=time_us([&]{copy.reset(); test.reset();},2);
      if(r) {
        build.push_back(init); fork.push_back(dup); append.push_back(add);
        rollback.push_back(back); release.push_back(drop);
      }
      std::array<std::uint64_t,3> sums{};
      for(int j=0;j<3;++j) {
        int idx=(j+r)%3;
        Call volatile call=fn[idx];
        auto elapsed=time_us([&]{
          for(size_t k=0;k<repeats;++k) for(size_t t=0;t<count;++t) {
            auto m=call(*slots[t],inputs[t].back());
            sums[idx]=sums[idx]*31+m.end*64+m.length;
          }
        },repeats*count);
        if(r) duration[idx].push_back(elapsed);
      }
      assert(sums[0]==sums[1] && sums[1]==sums[2]);
    }
    std::printf("%s,%.3f,%.3f,%.5f,%.5f,%.3f,%.4f,%.4f,%.4f,%d\n",
       names[mode],median(build),median(fork),median(append),median(rollback),
       median(release),median(duration[0]),median(duration[1]),median(duration[2]),fall_count);
  }
}
int main(int argc,char**) { tests(); if(argc==2) bench(); }
