// Simulate production dispatch, barriers and shuffles on one host thread.
#include "lanes.inc"
#include <cstdio>
#include <cstring>
#include <optional>

using hipStream_t = int;
using __half = _Float16;
using std::min;
#define __device__
#define __global__
#define __shared__ static
#define __launch_bounds__(...)
#define __forceinline__ inline
struct float4 { float x,y,z,w; };
struct float2 { float x,y; };
struct int4 { int x,y,z,w; };
struct uint2 { unsigned x,y; };
struct dim3 { unsigned x,y; };
static float2 make_float2(float x,float y) { return {x,y}; }
inline void Neighbours(float2&) {}
static float __half2float(__half v) { return v; }
static __half __float2half(float v) { return static_cast<__half>(v); }
static float __uint_as_float(unsigned v) { return std::bit_cast<float>(v); }
static float __shfl_xor(float a,int d,int width) {
  return __uint_as_float(__shfl_xor(std::bit_cast<unsigned>(a),d,width));
}
static int loads, fmas;
static int4 LoadOnce(const int4* p) { ++loads; return *p; }
static float counted_fma(float a,float b,float c) { ++fmas; return std::fma(a,b,c); }
namespace gufo::hip::strict68 {
bool strict = true;
bool Enabled() { return strict; }
}
namespace hipk {
#include "types.inc"
#include "kernel.inc"
struct Choice {
  int tokens, rows, waves;
  bool exact, tail;
  bool operator==(const Choice&) const = default;
};
static Choice launched;
static int calls;
template<int T, int R, int W, bool E, int K = 0, bool Tail = false, int Ahead = K / 512>
void Recorded(dim3 grid, hipStream_t stream, const std::int8_t*, const __half*,
              int n,int,int,const float*,int,float*,int,int rows,int ep) {
  assert(stream == 87 && grid.x == unsigned((rows + T - 1) / T));
  assert(grid.y == unsigned((n + R*W - 1)/(R*W)) && ep == 0);
  ++calls;
  launched = {T,R,W,E,Tail};
}
#include "dispatch.inc"
constexpr int kScreenRows = 8;
template<class... Args> void ScreenHead(Args...) { launched = {-1,0,0,false,false}; ++calls; }
}
using namespace hipk;
struct Config { static constexpr int kEmbd = 3072, kVocab = 262144; };
struct Scratch { bool prefill = false, log = true; };
struct Engine {
  static constexpr int kMaxBatchRows = 16;
  int stream_ = 87, verify_rows_ = 3, screen_scratch_ = 0;
  Engine* verify_session_ = this;
  float* cp_logits_ = nullptr;
  struct { Engine* first; } screen_head_{this};
  Q8Matrix output_{};
  void Head(Scratch&,const float*,float*,int,std::optional<float>);
  template<class... Args> void Mm(Args...) { std::abort(); }
};
#include "engine.inc"

constexpr int k = Config::kEmbd, n = Config::kVocab, ld = Q8RowStride(k);
constexpr int outputs = 32;
static std::int8_t q[outputs * ld];
static __half scales[outputs * (k/32)];
static float x[3*k];
static std::vector<float> y(4*n);
static void kernel() {
  auto f = launched.tokens == 3 ? GemvQ8Kernel<3,2,8,true> : GemvQ8Kernel<4,2,8,false>;
  f(q,scales,n,k,ld,x,k,y.data(),n,3,0);
  stop[threadIdx.x] = Done;
}
#include "schedule.inc"

// Independent per-lane scalar dot and fixed tree for lane 0.
static float reference(int row,int token) {
  float sums[32]{};
  for (int i=0; i<k; i+=16) {
    float dot = 0;
    for (int j=i;j<i+16;++j)
      dot = std::fma(float(q[row*ld+j]),x[token*k+j],dot);
    float& lane = sums[(i/16)%32];
    lane = std::fma(float(scales[row*(k/32)+i/32]),dot,lane);
  }
  for (int d=16;d>0;d/=2)
    for (int j=0;j<d;++j) sums[j] += sums[j+d];
  return sums[0];
}
static Choice select_head(bool enabled) {
  Engine e;
  e.output_ = {q,scales,n,k,ld};
  Scratch sc;
  auto test = [&](int rows,Choice want,std::optional<float> screen = {}) {
    calls = 0;
    e.Head(sc,x,y.data(),rows,screen);
    assert(calls == 1 && launched == want);
  };
  const Choice base{4,2,8,false,false}, exact{3,2,8,true,false};
  for (int r=1;r<=8;++r)
    if (r != 3) test(r,{r,r<=2 ? 1 : 2,8,true,false});
  test(3,{-1,0,0,false,false},0.f);
  sc.prefill = true; test(3,base); sc.prefill = false;
  sc.log = false; test(3,base); sc.log = true;
  e.verify_session_ = nullptr; test(3,base); e.verify_session_ = &e;
  e.verify_rows_ = 4; test(3,base); e.verify_rows_ = 3;
  e.cp_logits_ = y.data(); test(3,base); e.cp_logits_ = nullptr;
  gufo::hip::strict68::strict = false; test(3,base); gufo::hip::strict68::strict = true;
  e.output_.tail = true; test(3,{3,2,8,true,true}); e.output_.tail = false;
  e.output_.ldq = k; test(3,base); e.output_.ldq = ld;
  e.output_.n = n-1; test(3,base); e.output_.n = n;
  test(3,enabled ? exact : base);
  test(3,enabled ? exact : base);
  return launched;
}
int main(int argc,char** argv) {
  assert(argc == 2);
  const Choice selected = select_head(argv[1][0] == '1');
  std::mt19937 rng(87);
  for (int trial=0;trial<5;++trial) {
    for (auto& v:q) v = std::int8_t(rng());
    for (auto& s:scales) s = static_cast<__half>((int(rng()%2049)-1024)/8192.f);
    for (auto& a:x) a = (int(rng()%20001)-10000)/357.f;
    if (trial==1) std::fill_n(x,k,-0.f);
    if (trial==2) std::fill_n(q,ld,std::int8_t(-128));
    if (trial==3) x[2*k+17] = std::numeric_limits<float>::denorm_min();
    if (trial==4) std::copy_n(x,k,x+k);
    for (auto choice : {Choice{4,2,8,false,false}, selected}) {
      launched = choice;
      loads = fmas = 0;
      std::fill(y.begin(),y.end(),-999999.f);
      for (int by : {1,0}) { blockIdx.y = by; block(0); }
      if (choice.tokens == 3 && std::getenv("MUTATE_HEAD87"))
        y[2*n + outputs-1] = -999999.f;
      assert(loads == outputs*k/16);
      assert(fmas == outputs*(k+k/16)*choice.tokens);
      for (int t=0;t<4;++t) {
        for (int r=0;r<outputs;++r) {
          float ref = t==3 ? -999999.f : reference(r,t);
          assert(std::bit_cast<unsigned>(ref) == std::bit_cast<unsigned>(y[t*n+r]));
        }
        assert(y[t*n+outputs] == -999999.f && y[t*n+n-1] == -999999.f);
      }
    }
  }
  std::cout << "Head87 tokens=" << selected.tokens << ", 480 logits vs reference, "
            << loads << " int4 reads, " << fmas << " FMA per 32 outputs PASS\n";
}
