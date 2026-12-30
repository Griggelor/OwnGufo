// Simulate one block. Each wave runs to its next block barrier, alternating
// wave order. All shuffles read frozen inputs. No GPU timing assumptions.
#include <ucontext.h>
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <functional>
#include <numeric>
#include <vector>

using namespace std;
struct int4 { int x,y,z,w; };
struct float4 { float x,y,z,w; };
struct float2 { float x,y; };
struct uint4 { unsigned x,y,z,w; };
struct uint2 { unsigned x,y; };
struct Dim { int x; } threadIdx, blockIdx, blockDim, gridDim{1};
using __half = float;
float __half2float(float x) { return x; }
#define __global__
#define __launch_bounds__(...)
#define __shared__ static
#define __align__(x) __attribute__((aligned(x)))
#define __host__
#define __device__
#define __forceinline__ inline

enum Stop { End, Barrier, Count, ShuffleInt, ShuffleFloat, Ballot };
struct Fiber {
  ucontext_t ctx;
  alignas(16) char stack[32768];
  Stop stop;
  int i, out;
  float f, result;
};
static Fiber fibers[1024];
static ucontext_t main_ctx;
static function<void()> body;
static Fiber& self() { return fibers[threadIdx.x]; }
static void pause_at(Stop s) {
  self().stop = s;
  assert(swapcontext(&self().ctx, &main_ctx) == 0);
}
static void worker() {
  body();
  pause_at(End);
}
void __syncthreads() { pause_at(Barrier); }
int __syncthreads_count(bool x) {
  self().i = x;
  pause_at(Count);
  return self().out;
}
int __shfl_xor(int x, int d, int width) {
  assert(width == 32);
  self().i = x;
  pause_at(ShuffleInt);
  return fibers[threadIdx.x ^ d].out;
}
float __shfl_xor(float x, int d, int width) {
  assert(width == 32);
  self().f = x;
  pause_at(ShuffleFloat);
  return fibers[threadIdx.x ^ d].result;
}
unsigned __ballot(bool x) {
  self().i = x;
  pause_at(Ballot);
  return unsigned(self().out);
}
static void block(int size, function<void()> fn) {
  blockDim.x = size;
  body = fn;
  for (int j = 0; j < size; ++j) {
    auto& t = fibers[j];
    assert(getcontext(&t.ctx) == 0);
    t.ctx.uc_stack = {t.stack, 0, sizeof(t.stack)};
    t.ctx.uc_link = &main_ctx;
    makecontext(&t.ctx, worker, 0);
  }
  for (int epoch = 0; ; ++epoch) {
    assert(epoch < 1000);
    Stop last = End;
    int count = 0;
    for (int w = 0; w < size; w += 32) {
      int base = epoch % 2 ? size - 32 - w : w;
      for (;;) {
        unsigned mask = 0;
        for (int lane = 0; lane < 32; ++lane) {
          threadIdx.x = base + lane;
          assert(swapcontext(&main_ctx, &self().ctx) == 0);
          assert(self().stop == fibers[base].stop);
          if (self().i) mask |= 1u << lane;
        }
        auto op = fibers[base].stop;
        if (op == Barrier || op == End || op == Count) {
          assert(w == 0 || last == op);
          last = op;
          if (op == Count) count += __builtin_popcount(mask);
          break;
        }
        for (int i = base; i < base + 32; ++i) {
          fibers[i].out = op == Ballot ? int(mask) : fibers[i].i;
          fibers[i].result = fibers[i].f;
        }
      }
    }
    if (last == End) break;
    if (last == Count)
      for (int i = 0; i < size; ++i) fibers[i].out = count;
  }
}
#include "generated.hpp"

static_assert(kSignDims == 1536 && kSignLead == 512 && kSignChunk == 2048);
static_assert(kSignDims * sizeof(float) == 6144);
constexpr int N = 4096, D = 1536, L = 8, stride = D + 16, pitch = 37;
static int dims[D];
static float spread[D], scale[N], x[L * stride];
static unsigned bits[N * 48 + 1];

static void pack() {
  // Synthetic Q8 weights chosen so each column has unit normalized magnitude.
  vector<int8_t> qs(N * D);
  vector<float> d(N * D / 32, 1);
  for (int c = 0; c < D; ++c) {
    dims[c] = D - c - 1;
    spread[c] = 1 + c % 3;
  }
  for (int row = 0; row < N; ++row)
    for (int c = 0; c < D; ++c)
      qs[row * D + dims[c]] = ((row * 11 + c * 3 + c / 13) % 17 < 8 ? 1 : -1) * int(spread[c]);
  bits[N * 48] = 0xbeeffeed;
  for (int b : {0, 1, 255, 256, 511}) {
    blockIdx.x = b;
    block(256, [&]{ BuildSignKernel(qs.data(), d.data(), N, D, D, dims, spread, bits, scale); });
    for (int slot = b * 8; slot < b * 8 + 8; ++slot) {
      assert(scale[slot] == 1);
      int row = 2 * (slot % 2048) + slot / 2048;
      for (int c = 0; c < D; ++c) {
        int address = c < 512 ? (c / 32) * N + slot : 16 * N + slot * 32 + (c - 512) / 32;
        assert(((bits[address] >> (c % 32)) & 1u) == unsigned(qs[row * D + dims[c]] > 0));
      }
    }
  }
  assert(bits[N * 48] == 0xbeeffeed);
  blockIdx.x = 0;
  vector<float> stats(D * 2 + 1, -999);
  for (int j = 0; j < D; ++j) {
    threadIdx.x = j;
    ColumnEnergyKernel(qs.data(), d.data(), N, D, D, stats.data(), stats.data() + D);
    float m = 0, e = 0;
    for (int row = 0; row < N; row += 16) {
      float val = qs[row * D + j];
      m += val;
      e += val * val;
    }
    assert(stats[j] == e && stats[D+j] == m);
  }
  assert(stats.back() == -999);
}

static int expected[L][32];
static void fixture() {
  // Four disjoint columns per lane, with the last one in the last rest word.
  // Counters on both sides of 16, concentrated winners, ties and refills.
  fill_n(bits, N * 48, 0);
  fill_n(scale, N, 1);
  for (int l = 0; l < L; ++l) {
    int col[] = {l, 511-l, 512+l, 1535-l};
    for (int i = 0; i < 4; ++i) {
      spread[col[i]] = 1 << i;
      x[l * stride + dims[col[i]]] = 1;
    }
    for (int chunk = 0; chunk < 2; ++chunk) {
      vector<pair<int,int>> scored;
      int winners[] = {1, 15, 16, 17, 64, 2048, 30, 32};
      int target = winners[(l + chunk) % L];
      int positive_threads = 0;
      for (int s = 0; s < 2048; ++s) {
        int slot = chunk * 2048 + s;
        bool lead = target <= 17 ? s % 2 == 0 && s / 2 < target : s < target;
        if (lead && s % 2 == 0) ++positive_threads;
        bool flags[] = {lead, lead, (s % 3) == 1, (s % 5) == 3};
        int score = 0;
        for (int i = 0; i < 4; ++i) {
          int c = col[i];
          score += (flags[i] ? 1 : -1) * (1 << i);
          if (flags[i]) {
            int idx = c < 512 ? c / 32 * N + slot : 16 * N + slot * 32 + (c - 512) / 32;
            bits[idx] |= 1u << (c % 32);
          }
        }
        scored.emplace_back(-score, s);
      }
      sort(scored.begin(), scored.end());
      int count = 0;
      for (auto [neg, s] : scored) {
        bool lead = target <= 17 ? s % 2 == 0 && s / 2 < target : s < target;
        if (positive_threads >= 16 && !lead) continue;
        expected[l][chunk * 16 + count++] = 2 * s + chunk;
        if (count == 16) break;
      }
      assert(count == 16);
    }
  }
}

static void verify(const int* ids, int lane) {
  for (int i = 0; i < 32; ++i) {
    if (ids[i] != expected[lane][i]) {
      fprintf(stderr, "lane %d position %d: got %d expected %d\n", lane, i, ids[i], expected[lane][i]);
      exit(2);
    }
  }
  for (int i = 32; i < pitch; ++i) assert(ids[i] == -42);
}

template<int R>
void batch_test(int rows) {
  int ids[(R + 1) * pitch];
  fill_n(ids, (R + 1) * pitch, -42);
  block(1024, [&]{ SignChunkTopLanesKernel<R>(bits, scale, dims, spread, N, x,
                                               stride, rows, 16, ids, pitch); });
  for (int l = 0; l < rows; ++l) verify(ids + l * pitch, l);
  for (int i = rows * pitch; i < (R + 1) * pitch; ++i) assert(ids[i] == -42);
}

void rank_columns();
int main() {
  rank_columns();
  for (int slot = 0; slot < 262144; ++slot)
    assert(SignRow(slot, 262144) == (slot % 2048) * 128 + slot / 2048);
  pack();
  fixture();
  for (int l = 0; l < L; ++l) {
    int ids[pitch];
    fill_n(ids, pitch, -42);
    block(1024, [&]{ SignScoresChunkTopKernel<true>(bits, scale, dims, spread,
                                                     N, x + l * stride, 16, ids); });
    verify(ids, l);
  }
  batch_test<1>(1);
  batch_test<2>(2);
  batch_test<4>(3);
  batch_test<6>(5);
  batch_test<8>(7);
  batch_test<8>(8);
  puts("G83 draft CPU block simulation passed");
}

// Exercise the actual energy ranking, 512/1024 split, sorting and spread
// calculation. Only the transfer and synchronization are simulated.
namespace hipk {
using ::kSignDims;
using ::kSignLead;
}
namespace C {
constexpr int kEmbd = 3072, kVocab = 262144;
}
constexpr int hipMemcpyHostToDevice = 1, stream_ = 0;
int sign_dims_[1536];
int hipMemcpyAsync(int* dst, const int* src, size_t bytes, int direction, int) {
  assert(direction == hipMemcpyHostToDevice && bytes == sizeof(sign_dims_));
  copy_n(src, 1536, dst);
  return 0;
}
int hipStreamSynchronize(int) { return 0; }
void Check(int rc, const char*) { assert(rc == 0); }

void rank_columns() {
  vector<float> energy(2 * C::kEmbd);
  // 512 strongest reversed in the high half, 512 equal next best, then
  // 512 zero-energy columns (stable tie at the truncation boundary).
  for (int i = 0; i < 512; ++i) {
    energy[2560 + i] = (4 + i) * 16384.0f;
    energy[1024 + i] = 16384.0f;
    energy[1024 + i + C::kEmbd] = 16384.0f;
  }
#include "preparation.hpp"
  assert(spread.size() == 1536);
  for (int i = 0; i < 512; ++i) {
    assert(sign_dims_[i] == 2560 + i && spread[i] == sqrtf(4 + i));
    assert(sign_dims_[512 + i] == i && spread[512 + i] == 1);
    assert(sign_dims_[1024 + i] == 1024 + i && spread[1024 + i] == 1.0f / 32);
  }
}
