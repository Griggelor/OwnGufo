// Two fixed gfx1151 operators. No weights, sockets, user input or file access.
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>
#include <cmath>
#include <algorithm>
#include <stdexcept>
#ifdef GPU92
#include <hip/hip_runtime.h>
#include <hip/hip_fp16.h>
#else
using half = _Float16;
#endif
constexpr int QK8_0 = 32, QK8_1 = 32;
struct block_q8_0 { half d; int8_t qs[32]; };
struct block_q8_1 { alignas(4) half ds[2]; int8_t qs[32]; };
static_assert(sizeof(block_q8_0)==34 && sizeof(block_q8_1)==36);
static void check(bool ok) { if (!ok) throw 92; }
#ifdef GPU92
static __device__ __forceinline__ float Q8Materialize(float v) {
  asm volatile("" : "+v"(v));
  return v;
}
static __device__ __forceinline__ float __low2float(const half (&d)[2]) {
  return __half2float(d[0]);
}
static __device__ __forceinline__ int ggml_hip_dp4a(int a, int b, int c) {
#if defined(__HIP_DEVICE_COMPILE__)
  return __builtin_amdgcn_sudot4(true, a, true, b, c, false);
#else
  return c;
#endif
}
template<int W> static __device__ __forceinline__ float warp_reduce_sum(float x) {
#pragma unroll
  for (int s=W/2; s; s/=2) x+=__shfl_xor(x,s,W);
  return x;
}
#include "current.inc"
#include "rolled.inc"
#endif

// Small signed integers and powers of two. Every partial sum times four
// has magnitude <= 4*4096*7*7, within the exact range of FP32.
static uint32_t step(uint32_t& seed) {
  seed = 1664525u*seed + 1013904223u;
  return seed;
}
template<class V> void fill(V& data, uint32_t& seed) {
  for (auto& b : data) {
    for (auto& q : b.qs) q = int((step(seed)>>16)%15)-7;
    const half v = half((step(seed)>>31) ? 1.f : .5f);
    if constexpr (sizeof(b)==34) b.d=v;
    else { b.ds[0]=v; b.ds[1]=half(-3.f); }
  }
}
// Decode only the two exact factors used by this fixture. The MSVC
// link has no Clang runtime for a host-side half-to-float conversion.
static int twice(const half& value) {
  uint16_t bits=0;
  static_assert(sizeof(half)==sizeof(bits));
  std::memcpy(&bits,&value,sizeof(bits));
  check(bits==0x3800 || bits==0x3c00);
  return bits==0x3800 ? 1 : 2;
}
template<int K,int T>
std::vector<float> reference(const std::vector<block_q8_0>& w,
                             const std::vector<block_q8_1>& x,int rows) {
  constexpr int B=K/32;
  std::vector<float> out(rows*T);
  for(int t=0;t<T;++t) for(int r=0;r<rows;++r) {
    int total=0;
    for(int s=0;s<B;++s) {
      auto& a=w[r*B+s]; auto& b=x[t*B+s];
      int dot=0;
      for(int q=0;q<32;++q) dot+=int(a.qs[q])*int(b.qs[q]);
      total+=dot*twice(a.d)*twice(b.ds[0]);
    }
    out[t*rows+r]=float(total)*.25f;
  }
  return out;
}
static bool same(const std::vector<float>& a, const std::vector<float>& b) {
  return a.size()==b.size() && !a.empty() &&
      std::memcmp(a.data(),b.data(),a.size()*sizeof(float))==0;
}
static void selftest() {
  std::vector<block_q8_0> w(2);
  std::vector<block_q8_1> x(2);
  uint32_t seed=92; fill(w,seed); fill(x,seed);
  std::memset(w[0].qs,1,32); std::memset(w[1].qs,-2,32);
  std::memset(x[0].qs,-3,32); std::memset(x[1].qs,4,32);
  w[0].d=half(1.f); w[1].d=half(.5f);
  x[0].ds[0]=half(.5f); x[1].ds[0]=half(1.f);
  auto y=reference<32,2>(w,x,2);
  check(same(y,{-48,48,128,-128}));
  auto bad=y; bad[2]+=1; check(!same(y,bad));
}
#ifdef GPU92
static void ok(hipError_t e){check(e==hipSuccess);}
template<class E> struct Buffer {
  E* p=nullptr;
  explicit Buffer(size_t n) {ok(hipMalloc(reinterpret_cast<void**>(&p),n*sizeof(E)));}
  Buffer(const Buffer&)=delete;
  ~Buffer(){if(p) (void)hipFree(p);}
  void release(){ok(hipFree(p));p=nullptr;}
};
template<int K,int T> void compare(int rows) {
  const size_t count=size_t(K/32)*rows;
  std::vector<block_q8_0> w(count);
  std::vector<block_q8_1> x(T*(K/32));
  std::vector<float> y(rows*T);
  uint32_t seed=K+T+rows;
  fill(w,seed); fill(x,seed);
  auto expected=reference<K,T>(w,x,rows);
  Buffer<block_q8_0> weights(count);
  Buffer<block_q8_1> inputs(x.size());
  Buffer<float> output(y.size());
  ok(hipMemcpy(weights.p,w.data(),count*sizeof(*weights.p),hipMemcpyHostToDevice));
  ok(hipMemcpy(inputs.p,x.data(),x.size()*sizeof(*inputs.p),hipMemcpyHostToDevice));
  auto run = [&](char which) {
    if(which=='A') current<K,T><<<16,256>>>(weights.p,inputs.p,output.p,rows);
    else rolled<K,T><<<16,256>>>(weights.p,inputs.p,output.p,rows);
    ok(hipGetLastError());
  };
  auto verify = [&]() {
    ok(hipMemcpy(y.data(),output.p,y.size()*sizeof(float),hipMemcpyDeviceToHost));
    check(same(y,expected));
  };
  hipEvent_t start{},end{};
  ok(hipEventCreate(&start)); ok(hipEventCreate(&end));
  float times[8]{};
  const char* order="ABBABAAB";
  for(int i=0;i<8;++i) {
    ok(hipMemset(output.p,0xff,y.size()*sizeof(float)));
    run(order[i]);verify();
    ok(hipMemset(output.p,0xff,y.size()*sizeof(float)));
    ok(hipEventRecord(start,nullptr));
    for(int j=0;j<32;++j) run(order[i]);
    ok(hipEventRecord(end,nullptr)); ok(hipEventSynchronize(end));
    ok(hipEventElapsedTime(&times[i],start,end));
    check(times[i]>0.f && times[i]<10000.f);
    verify();
  }
  ok(hipEventDestroy(end)); ok(hipEventDestroy(start));
  output.release(); inputs.release(); weights.release();
  std::printf("Q92 k=%d rows=%d tokens=%d verified=16 ns",K,rows,T);
  for(float t : times) std::printf(" %lld",static_cast<long long>(t*1000000.0+.5));
  std::puts("");
}
static void gpu() {
  hipDeviceProp_t prop{};ok(hipGetDeviceProperties(&prop,0));
  std::string arch(prop.gcnArchName);
  check(arch.substr(0,arch.find(':'))=="gfx1151" && prop.warpSize==32);
  ok(hipSetDevice(0));
  size_t free=0,total=0;ok(hipMemGetInfo(&free,&total));
  check(total>=free && free>=(5ull<<30));
  compare<2048,1>(12288);compare<2048,4>(11264);compare<2048,8>(9216);
  compare<4096,1>(2048);compare<4096,2>(2048);compare<4096,3>(2048);
  ok(hipDeviceSynchronize());
  std::puts("END qwen92 gfx1151 wave=32 order=ABBABAAB repeats=32");
}
#endif
int main(int argc,char** argv) try {
  if(argc!=2) return 2;
  selftest();
  if(std::string(argv[1])=="--check-install"){std::puts("QWEN92 READY");return 0;}
#ifdef GPU92
  if(std::string(argv[1])=="--run-gfx1151"){gpu();return 0;}
#endif
  return 2;
} catch (...) {return 1;}
