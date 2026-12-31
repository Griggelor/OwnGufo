#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <stdexcept>
#include <string_view>
#include <vector>

// Single host lane. The spy distinguishes value and exponent accesses by
// address and leaves bytes untouched. Device builtins and timing are synthetic.
#define __device__
#define __host__
#define __global__
#define __forceinline__ inline
#define __shared__ static
#define __launch_bounds__(...)
using std::min;
struct { int x{}, y{}, z{}; } blockIdx, threadIdx;
struct alignas(8) uint2 { unsigned x, y; };
struct alignas(16) uint4 { unsigned x, y, z, w; };
struct alignas(16) float4 { float x, y, z, w; };
constexpr int kWave = 32, kUsed = 10, kLatent = 768, kExpertFf = 4096;
void __syncthreads() {}
void __syncwarp() {}
int __builtin_amdgcn_readfirstlane(int x) { return x; }
unsigned __builtin_amdgcn_ballot_w32(bool b) { return b; }
int __builtin_amdgcn_readlane(int x, int) { return x; }
float Fp4(unsigned x) { return float(x & 15); }
void Fp4x4(unsigned, float (&v)[4]) { for (auto& x : v) x = 1; }
float E8m0Half(unsigned) { return 1; }
float Relu2(float x) { return x*x; }
const std::uint8_t* RawMxfp4Chunk(const std::uint8_t* p, int, int, int) { return p; }
unsigned RawMxfp4E(const std::uint8_t*) { return 0; }
uint4 RawMxfp4Q(const std::uint8_t*, int) { return {}; }

alignas(16) std::uint8_t values[2<<20], scales[1<<17];
int loads;
template<class T> T LoadOnce(const T* p) {
  const auto addr = reinterpret_cast<std::uintptr_t>(p);
  assert(addr % alignof(T) == 0);
  const auto a = reinterpret_cast<std::uintptr_t>(values);
  const auto b = reinterpret_cast<std::uintptr_t>(scales);
  if (addr >= a && addr + sizeof(T) <= a + sizeof(values)) loads |= 1;
  else if (addr >= b && addr + sizeof(T) <= b + sizeof(scales)) loads |= 2;
  else std::abort();
  return *p;
}

using hipStream_t = int;
using hipEvent_t = int*;
void Check(int rc, const char*) { assert(!rc); }
int hipEventCreate(int**) { std::abort(); }
int hipEventElapsedTime(float* t, int* a, int* b) { *t = float(*b-*a)/1000; return 0; }
int hipEventRecord(int* ev, int st) { *ev = st; return 0; }
namespace gufo::hip::strict68 { bool Enabled() { return true; } }
