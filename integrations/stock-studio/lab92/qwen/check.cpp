// CPU simulation of the emitted body. One wave executes lane 0 last.
#include <array>
#include <bit>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <vector>

#define __launch_bounds__(...)
#define __global__
#define QK8_0 32
#define QK8_1 32
using half = _Float16;
struct block_q8_0 { half d; int8_t qs[32]; };
struct block_q8_1 { alignas(4) half ds[2]; int8_t qs[32]; };
static_assert(sizeof(block_q8_0) == 34 && sizeof(block_q8_1) == 36);
struct Dim { unsigned x; } threadIdx, blockIdx, gridDim{16};
float __half2float(half h) { return h; }
float __low2float(const half* ds) { return ds[0]; }
float Q8Materialize(float f) { return f; }
#ifndef __clang__
#define __builtin_nontemporal_load(p) (*(p))
#endif
int ggml_hip_dp4a(int a, int b, int c) {
  for (int i = 0; i < 32; i += 8)
    c += int8_t(a >> i) * int8_t(b >> i);
  return c;
}

int call;
std::array<std::array<float, 32>, 1024> waves;
template<int N> float warp_reduce_sum(float sum) {
  auto& v = waves.at(call++);
  int lane = threadIdx.x % N;
  v[lane] = sum;
  if (lane != 0)
    return 0;
  for (int step = N / 2; step; step /= 2)
    for (int i = 0; i < step; ++i)
      v[i] += v[i + step];
  return v[0];
}

#include "device.inc"

int selected;
bool gfx;
bool is_gfx1151_wave32() { return gfx; }
template<int K> void LaunchG83(const void*, const block_q8_1*, float*, int,
                               int, int) {
  selected = K;
}
void dispatch(const void* gate, int k, int rows, int tokens, int input_stride) {
  const void* weights = nullptr;
  const block_q8_1* input = nullptr;
  float* output = nullptr;
  int stream = 0;
#include "dispatch.inc"
  selected = -1;
}

// Independent byte-level reference, one block followed by its four quarters.
template<int K>
float reference(const block_q8_0* w, const block_q8_1* x) {
  float lanes[32]{};
  for (int b = 0; b < K / 32; ++b) {
    for (int q = 0; q < 4; ++q) {
      int dot = 0;
      for (int i = 8 * q; i < 8 * q + 8; ++i)
        dot += w[b].qs[i] * x[b].qs[i];
      float& v = lanes[(4 * b + q) % 32];
      v = std::fma(float(w[b].d) * dot, float(x[b].ds[0]), v);
    }
  }
  for (int offset : {16, 8, 4, 2, 1})
    for (int i = 0; i < offset; ++i)
      lanes[i] += lanes[i + offset];
  return lanes[0];
}

template<int K, int T>
void compare(int rows) {
  constexpr int B = K / 32;
  std::vector<block_q8_0> w(rows * B);
  std::vector<block_q8_1> x(T * B);
  std::vector<float> y(rows * T, NAN);
  std::mt19937 rng(K + T + rows);
  auto scale = [&] { return half((int(rng() % 8192) - 4096) * 0.000317f); };
  for (auto& b : w) {
    b.d = scale();
    for (auto& c : b.qs) c = int8_t(rng());
  }
  for (auto& b : x) {
    b.ds[0] = scale();
    b.ds[1] = NAN;
    for (auto& c : b.qs) c = int8_t(rng());
  }
  for (blockIdx.x = 0; blockIdx.x < gridDim.x; ++blockIdx.x)
    for (int tid = 255; tid >= 0; --tid) {
      threadIdx.x = tid;
      call = 0;
      mul_mat_vec_q8_g83<K, T>(w.data(), x.data(), y.data(), rows);
      if (call * 128 != rows * T) std::exit(2);
    }
  for (int t = 0; t < T; ++t)
    for (int r = 0; r < rows; ++r) {
      float want = reference<K>(&w[r * B], &x[t * B]);
      float got = y[t * rows + r];
      if (std::bit_cast<uint32_t>(want) != std::bit_cast<uint32_t>(got)) {
        std::fprintf(stderr, "mismatch K=%d T=%d row=%d t=%d %a != %a\n",
                     K, T, r, t, want, got);
        std::exit(3);
      }
    }
  std::printf("K=%d T=%d rows=%d exact\n", K, T, rows);
}

int main() {
  int count = 0;
  for (auto [k, rows] : {std::pair{2048, 9216}, {2048, 11264}, {2048, 12288},
                         {4096, 2048}, {2560, 16384}, {6144, 2560}})
    for (int delta : {-1, 0, 1})
      for (int stride : {k/32 - 1, k/32, k/32 + 1})
        for (int t = 0; t <= 9; ++t)
          for (int flags = 0; flags < 4; ++flags) {
            gfx = flags & 1;
            selected = 0;
            dispatch(flags & 2 ? &count : nullptr, k, rows + delta, t, stride);
            bool eligible = flags == 1 && delta == 0 && stride == k/32 &&
                            t > 0 && ((k == 2048 && t <= 8) ||
                                      (k == 4096 && t <= 3));
            if (selected != (eligible ? k : -1)) return 4;
            ++count;
          }
  std::printf("%d dispatch cases\n", count);
  compare<2048, 1>(12288);
  compare<2048, 2>(11264);
  compare<2048, 3>(9216);
  compare<2048, 4>(11264);
  compare<2048, 5>(9216);
  compare<2048, 6>(12288);
  compare<2048, 7>(11264);
  compare<2048, 8>(12288);
  compare<4096, 1>(2048);
  compare<4096, 2>(2048);
  compare<4096, 3>(2048);
}
