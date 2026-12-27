// CPU feasibility experiment only. No HIP dispatch, model data or enabled codec.
// g++ -std=c++20 -O3 -march=native -ffp-contract=off lab80/index80.cpp -o /tmp/index80
// A scalar FP32 FMA chain, deliberately not an AMD WMMA emulation.
#include <algorithm>
#include <array>
#include <bit>
#include <cassert>
#include <cmath>
#include <cfenv>
#include <type_traits>
#ifdef NDEBUG
#error "Run with assertions enabled"
#endif
#include <cstdint>
#include <iostream>
#include <limits>
#include <numeric>
#include <random>
#include <stdexcept>
#include <string>
#include <vector>

using Half = _Float16;
using U = std::uint32_t;
using H = std::uint16_t;
constexpr int D=128, Heads=4, K=2048;
using Key=std::array<Half,D>;
using Query=std::array<Key,Heads>;
using Weights=std::array<float,Heads>;
static_assert(sizeof(Half)==2 && sizeof(float)==4 && std::numeric_limits<float>::is_iec559);

double norm(const Key& x) {
  double s=0;
  for (Half h:x) s+=double(h)*double(h);
  return std::sqrt(s);
}
float up(double x) { return std::nextafter(float(x),INFINITY); }
float down(double x) { return std::nextafter(float(x),-INFINITY); }
float dot(const Key& q,const Key& x) {
  float s=0;
  for(int j=0;j<D;++j) s=std::fma(float(q[j]),float(x[j]),s);
  return s;
}
U ordered(float s) {
  U x=std::bit_cast<U>(s);
  return (x>>31) ? ~x : (x|0x80000000u);
}
float add(float dotprod,float weight,float acc) {
  return std::fma(std::fmax(0.f,dotprod),weight,acc);
}
float score(const Query& q,const Weights& w,const Key& x) {
  float s=0;
  for(int h=0;h<Heads;++h) s=add(dot(q[h],x),w[h],s);
  return s;
}

// A contiguous low plane per key, plus separate contiguous upper planes.
// N is the number of bits omitted during the first pass, 4, 6 or 8.
template<int N> struct Plane {
  static_assert(N>=2 && N<=8 && D*N%8==0);
  std::array<unsigned char,D*N/8> b{};
  void put(int i,U v) {
    int pos=i*N, j=pos/8, shift=pos%8;
    U u=(v&((1u<<N)-1))<<shift;
    b[j]|=u;
    if(shift+N>8) b[j+1]|=u>>8;
  }
  U get(int i) const {
    int pos=i*N, j=pos/8, shift=pos%8;
    U u=b[j];
    if(shift+N>8) u|=U(b[j+1])<<8;
    return (u>>shift)&((1u<<N)-1);
  }
};
template<int N> struct Codec {
  static constexpr int scan=4+D*(16-N)/8, extra=4;
  using Tail=Plane<N>;
  std::array<unsigned char,D> hi{};
  struct Empty {};
  [[no_unique_address]] std::conditional_t<N==8,Empty,Plane<8-N>> mid{};
  void pack(const Key& x,Tail& low) {
    low={};
    if constexpr(N<8) mid={};
    for(int i=0;i<D;++i) {
      U u=std::bit_cast<H>(x[i]);
      hi[i]=u>>8;
      if constexpr(N<8) mid.put(i,u>>N);
      low.put(i,u);
    }
  }
  Key unpack(const Tail* low) const {
    Key y;
    for(int i=0;i<D;++i) {
      U u=U(hi[i])<<8;
      if constexpr(N<8) u|=mid.get(i)<<N;
      u|=low ? low->get(i) : (1u<<(N-1));
      y[i]=std::bit_cast<Half>(H(u));
    }
    return y;
  }
};
// A separate 160 B/key index requires retaining the full 256 B/key FP16 source.
template<> struct Codec<0> {
  static constexpr int scan=160, extra=160;
  using Tail=Key;
  std::array<signed char,D> codes{};
  std::array<Half,D/16> scales{};
  void pack(const Key& x,Tail& raw) {
    raw=x;
    for(int g=0;g<D;g+=16) {
      float peak=0;
      for(int i=g;i<g+16;++i) peak=std::max(peak,std::abs(float(x[i])));
      Half scale=Half(peak/127.f);
      scales[g/16]=scale;
      for(int i=g;i<g+16;++i)
        codes[i]=scale==0 ? 0 : std::clamp(int(std::nearbyint(float(x[i])/float(scale))),-127,127);
    }
  }
  Key unpack(const Tail* raw) const {
    if(raw) return *raw;
    Key y;
    for(int i=0;i<D;++i)
      y[i]=Half(std::clamp(codes[i]*float(scales[i/16]),-65504.f,65504.f));
    return y;
  }
};
template<int N> void roundtrip() {
  for(U block=0;block<65536;block+=D) {
    Key x;
    for(int j=0;j<D;++j) x[j]=std::bit_cast<Half>(H(block+j));
    Codec<N> c;
    typename Codec<N>::Tail low{};
    Key previous;
    previous.fill(std::bit_cast<Half>(H(0x3fff)));
    c.pack(previous,low);  // adversarial slot reuse
    c.pack(x,low);
    auto y=c.unpack(&low);
    for(int i=0;i<D;++i) assert(std::bit_cast<H>(x[i])==std::bit_cast<H>(y[i]));
  }
}

// ||q|| * (||x-y|| + gamma128 (||x|| + ||y||)) bounds the difference
// between both FP32 dot products. The inputs are binary16, so the products
// never underflow FP32. Margin also covers FP64 norm evaluation. Do not
// transfer the arithmetic assumption to a GPU without a separate proof.
float error(const Key& x,const Key& y) {
  double sum=0;
  for(int j=0;j<D;++j) {
    double d=double(x[j])-double(y[j]);
    sum+=d*d;
  }
  constexpr double u=0x1p-24, gamma=D*u/(1-D*u);
  return up((std::sqrt(sum)+gamma*(norm(x)+norm(y)))*1.000001);
}
struct Interval { float lo,hi,mid; };
Interval estimate(const Query& q,const Weights& w,const Weights& lengths,
                  const Key& y,float error) {
  float lo=0,hi=0,s=0;
  for(int h=0;h<Heads;++h) {
    float a=dot(q[h],y);
    float radius=up(double(lengths[h])*error);
    float left=down(double(a)-radius),right=up(double(a)+radius);
    if(w[h]<0) std::swap(left,right);
    lo=add(left,w[h],lo);
    hi=add(right,w[h],hi);
    s=add(a,w[h],s);
  }
  return {down(lo),up(hi),s};
}
int misses(std::vector<int> a,std::vector<int> b) {
  std::sort(a.begin(),a.end()); std::sort(b.begin(),b.end());
  std::vector<int> diff;
  std::set_difference(a.begin(),a.end(),b.begin(),b.end(),std::back_inserter(diff));
  return int(diff.size());
}
float kth(std::vector<float> x) {
  std::nth_element(x.begin(),x.begin()+K-1,x.end(),std::greater<float>());
  return x[K-1];
}
void choose(std::vector<int>& ids,const std::vector<float>& s,int count) {
  assert(int(ids.size())>=count && count>=0);
  auto better=[&](int a,int b) {
    auto x=ordered(s[a]),y=ordered(s[b]);
    return x==y ? a<b : x>y;
  };
  if(count<int(ids.size())) std::nth_element(ids.begin(),ids.begin()+count,ids.end(),better);
  ids.resize(count);
}
template<int N> void simulate(const std::vector<Key>& keys,const std::string& kind,
                             std::mt19937 rng,int queries,bool mutant=false) {
  using C=Codec<N>;
  const int n=int(keys.size());
  std::vector<C> coarse(n);
  std::vector<typename C::Tail> tail(n);
  std::vector<float> err(n);
  bool finite=true;
  for(int i=0;i<n;++i) {
    const auto& x=keys[i];
    for(Half h:x) finite=finite && std::isfinite(float(h));
    if(!finite) break;
    coarse[i].pack(x,tail[i]);
    auto y=coarse[i].unpack(nullptr);
    assert(coarse[i].unpack(&tail[i])==x);
    err[i]=mutant ? 0 : error(x,y);
  }
  if(!finite) {
    assert(kind=="nonfinite");
    return;
  }
  std::vector<int> touched(n);
  long long naive=0,reloads=0,pruned=0,total=0,maybe=0;
  int dense=0;
  for(int r=0;r<queries;++r) {
    Query q;
    Weights w={1,-.5f,.25f,.125f},lengths;
    for(int h=0;h<Heads;++h) {
      for(auto& v:q[h]) v=Half((int(rng()%2049)-1024)/1024.f);
      lengths[h]=up(norm(q[h])*1.000001);
    }
    if(kind=="zero") w.fill(0);
    if(kind=="cancel") { q[1]=q[0]; lengths[1]=lengths[0]; w[1]=-1; w[2]=w[3]=0; }
    // Causal prefixes of increasing length with an optional branch hole.
    int prefix=n-queries+r+1;
    std::vector<float> lo,hi,mid(n),truth(n);
    std::vector<int> valid,in,uncertain;
    std::vector<Interval> iv(n);
    for(int i=0;i<prefix;++i) {
      if(kind=="holes" && i%5==1) continue;
      valid.push_back(i);
      auto b=estimate(q,w,lengths,coarse[i].unpack(nullptr),err[i]);
      float s=score(q,w,keys[i]);  // oracle only
      if(!(b.lo<=s && s<=b.hi)) throw std::runtime_error("interval violation");
      assert(std::isfinite(b.lo) && std::isfinite(b.hi));
      truth[i]=s; iv[i]=b; mid[i]=b.mid;
      lo.push_back(b.lo); hi.push_back(b.hi);
    }
    assert(valid.size()>=K);
    total+=valid.size();
    float floor=kth(lo),ceil=kth(hi);
    assert(floor<=ceil);
    for(int i:valid) {
      if(iv[i].lo>ceil) in.push_back(i);
      else if(iv[i].hi>=floor) uncertain.push_back(i);
      else ++pruned;
    }
    // A dense replay caps irregular work, not the bytes already scanned.
    maybe+=uncertain.size();
    if(uncertain.size()*256>=valid.size()*(256-C::scan)) {
      ++dense;
      in.clear(); uncertain=valid;
    }
    std::vector<float> exact(n);
    reloads+=uncertain.size();
    for(int i:uncertain) {
      ++touched[i];
      exact[i]=score(q,w,coarse[i].unpack(&tail[i]));
      assert(ordered(exact[i])==ordered(truth[i]));
    }
    choose(uncertain,exact,K-int(in.size()));
    in.insert(in.end(),uncertain.begin(),uncertain.end());
    auto plain=valid;
    choose(plain,mid,K);
    std::stable_sort(valid.begin(),valid.end(),[&](int a,int b){return ordered(truth[a])>ordered(truth[b]);});
    valid.resize(K);
    std::sort(in.begin(),in.end()); // Nano consumes keys in ascending index order.
    std::sort(valid.begin(),valid.end());
    assert(in.size()==K && in==valid);
    naive+=misses(plain,valid);
  }
  if(kind=="zero" || kind=="cancel") assert(dense==queries && reloads==total);
  if(mutant) throw std::logic_error("undetected mutation");
  int unique=int(std::count_if(touched.begin(),touched.end(),[](int k){return k>0;}));
  std::cout<<kind<<','<<n<<','<<queries<<','<<(N?16-N:0)<<','<<C::scan<<','<<C::extra<<','
           <<total<<','<<naive<<','<<reloads<<','<<unique<<','<<dense<<','<<pruned<<','<<maybe<<'\n';
}
int main() {
  assert(std::fegetround()==FE_TONEAREST);
  static_assert(sizeof(Codec<4>)==192 && sizeof(Codec<6>)==160 && sizeof(Codec<8>)==128);
  roundtrip<4>(); roundtrip<6>(); roundtrip<8>();
  std::cout<<"distribution,keys,queries,upper_bits,scan_bytes,extra_bytes,valid,coarse_misses,exact_reads,unique_reads,dense_rows,below_bound_before_fallback,ambiguous_before_fallback\n";
  auto run=[](const std::string& kind,int n,int rows) {
    std::mt19937 rng(8060);
    std::vector<Key> keys(n);
    for(auto& x:keys) for(auto& v:x) v=Half((int(rng()%2049)-1024)/1024.f);
    if(kind=="broad")
      for(auto& x:keys) for(auto& v:x) v=Half(std::ldexp(float(v),int(rng()%24)-15));
    if(kind=="ties") for(int i=0;i<n;++i) keys[i]=keys[i%7];
    if(kind=="nonfinite") keys[n-1][0]=Half(INFINITY);
    if(kind=="mixed") {
      try { simulate<6>(keys,kind,rng,1,true); assert(false); }
      catch(const std::runtime_error& e) { assert(std::string(e.what())=="interval violation"); }
    }
    simulate<0>(keys,kind,rng,rows);
    simulate<4>(keys,kind,rng,rows);
    simulate<6>(keys,kind,rng,rows);
    simulate<8>(keys,kind,rng,rows);
  };
  run("mixed",131072,8);
  run("mixed",65536,1);
  run("mixed",262144,1);
  run("broad",65536,4);
  run("ties",8192,4);
  run("cancel",4096,2);
  run("zero",2049,2);
  run("holes",16384,3);
  run("nonfinite",4096,1);
}
