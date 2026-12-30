// Execute the extracted kernel lane by lane with synchronous wave shuffles.
// No HIP dependency. This tests logic and indexing, not execution on RDNA.
#include <ucontext.h>
#include <algorithm>
#include <array>
#include <bit>
#include <cassert>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <limits>
#include <random>
#include <vector>

struct Index { int x; };
Index threadIdx{}, blockIdx{};
constexpr int threads = 1024;
static ucontext_t contexts[threads], host;
static char stacks[threads][16384];
enum Stop { Shuffle, Barrier, Done };
static Stop stop[threads];
static unsigned mail[threads][2], phase[threads];
static int distance_xor[threads];
static void pause_lane(Stop why) {
  const int t = threadIdx.x;
  stop[t] = why;
  if (swapcontext(&contexts[t], &host)) std::abort();
}
static unsigned __shfl_xor(unsigned a, int d, int width) {
  const int t = threadIdx.x;
  assert(width == 32 && d > 0 && d < width);
  const int p = phase[t]++ & 1;
  mail[t][p] = a;
  distance_xor[t] = d;
  pause_lane(Shuffle);
  return mail[t ^ d][p];
}
static void __syncthreads() { pause_lane(Barrier); }
static unsigned __float_as_uint(float a) { return std::bit_cast<unsigned>(a); }
#define __device__
#define __global__
#define __shared__ static
#define __launch_bounds__(...)
#define __forceinline__ inline
#include "kernel.inc"

static int k, rows, ld;
static std::vector<float> x, vals;
static std::vector<int> table, ids;
static void kernel() {
  if (k == 8) DraftTop86<8>(x.data(), table.data(), ids.data(), vals.data(), ld);
  else DraftTop86<32>(x.data(), table.data(), ids.data(), vals.data(), ld);
  stop[threadIdx.x] = Done;
}
static void start(int t) {
  if (getcontext(&contexts[t])) std::abort();
  contexts[t].uc_link = &host;
  contexts[t].uc_stack.ss_sp = stacks[t];
  contexts[t].uc_stack.ss_size = sizeof stacks[t];
  makecontext(&contexts[t], kernel, 0);
  phase[t] = 0;
}
static void block(int row) {
  blockIdx.x = row;
  for (int i = 0; i < threads; ++i) start(i);
  for (int sync = 0; ; ++sync) {
    for (int wave = 0; wave < threads; wave += 32) {
      do {
        for (int t = wave; t < wave + 32; ++t) {
          threadIdx.x = t;
          if (swapcontext(&host, &contexts[t])) std::abort();
          assert(stop[t] == stop[wave]);
          if (stop[t] == Shuffle) assert(distance_xor[t] == distance_xor[wave]);
        }
      } while (stop[wave] == Shuffle);
      assert(stop[wave] == stop[0]);
    }
    if (stop[0] == Done) { assert(sync == 5); return; }
    assert(sync < 5);
  }
}

static constexpr int n = 2048;
static std::mt19937 rng(86);
static void check(int count, int width, int fixture) {
  k = width;
  rows = count;
  ld = (rows == 1) ? 0 : 64;
  x.resize(rows * n);
  table.resize(rows * n);
  vals.assign(rows * 64, -77);
  ids.assign(rows * 64, -1);
  for (int j = 0; j < rows * n; ++j) {
    const int i = j % n;
    table[j] = 50000 - j;
    switch ((fixture + j / n) % 10) {
      case 0: x[j] = std::bit_cast<float>(static_cast<unsigned>(rng())); break;
      case 1: x[j] = i % 2 ? -0.0f : 0.0f; break;
      case 2: x[j] = NAN; break;
      case 3: x[j] = i < 5 ? -INFINITY : NAN; break;
      case 4: x[j] = i % 41 ? -INFINITY : INFINITY; break;
      case 5: x[j] = i; break;
      case 6: x[j] = -i; break;
      case 7: x[j] = (i % 1024 < 32) ? i : -1; break;
      case 8:
        x[j] = static_cast<int>(rng() % 9) - 5;
        table[j] = i % 17;
        break;
      default: x[j] = (i % 11) ? -1 : std::numeric_limits<float>::denorm_min();
    }
  }
  std::vector<int> ref_ids = ids;
  std::vector<float> ref = vals;
  for (int r = rows - 1; r >= 0; --r) {
    block(r);
    std::vector<int> indices;
    for (int j = r*n; j < (r+1)*n; ++j)
      if (!std::isnan(x[j])) indices.push_back(j);
    std::stable_sort(indices.begin(), indices.end(), [](int a, int b) { return x[a] > x[b]; });
    for (int i = 0; i < k; ++i) {
      const bool valid = i < static_cast<int>(indices.size());
      ref_ids[r*ld + i] = valid ? table[indices[i]] : 0x7fffffff;
      ref[r*ld + i] = valid ? x[indices[i]] : -INFINITY;
    }
  }
  if (ids != ref_ids) {
    std::cerr << "MTP86 token mismatch\n";
    std::exit(86);
  }
  for (std::size_t i = 0; i < vals.size(); ++i)
    assert(std::bit_cast<unsigned>(vals[i]) == std::bit_cast<unsigned>(ref[i]));
}
int main() {
  for (int width : {8, 32}) {
    check(1, width, 0);
    check(8, width, 0);
    check(4, width, 8);
  }
  std::cout << "MTP86: 26 rows, 1024 simulated threads each, IDs and float bits exact\n";
}
