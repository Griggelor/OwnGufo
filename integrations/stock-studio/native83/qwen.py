"""G83 dense Qwen4 decode. Apply once to a disposable G82R3 source tree."""
import hashlib
from pathlib import Path
import sys

SOURCE = "src/families/qwen/qwen4exp_mmq/mmvq.hip.cpp"
PIN = "092b9d975c88181e29ac1bfbd30280f56d7d166534c25598fd9912f8d08859d1"

# Adapted from gufo-org/gufo #2701, dense_fused.hip.cpp and row_formats.hpp
# at 5f3c6a5721b7cb63f217790db2dae860f9b4ff2d. MIT, see root LICENSE.
KERNEL = r"""// G83: fixed wave ownership, no counters or inter-block dependencies.
// Adapted from gufo-org/gufo #2701, Copyright (c) 2026 gufo contributors (MIT).
template<int K, int T>
__launch_bounds__(256) static __global__
    void mul_mat_vec_q8_g83(const block_q8_0* __restrict__ w,
                            const block_q8_1* __restrict__ x,
                            float* __restrict__ y, int rows) {
  static_assert(QK8_0 == 32 && QK8_1 == 32 && K % 256 == 0);
  constexpr int B = K / 32, S = B / 8, R = K == 2048 && T <= 3 ? 2 : 1;
  const int lane = threadIdx.x % 32, offset = lane % 4 * 8;
  const int step = gridDim.x * 8 * R;
  int row = (blockIdx.x * 8 + threadIdx.x / 32) * R;
  // 34-byte weight blocks guarantee only two-byte alignment.
  using Pair = int __attribute__((vector_size(8), aligned(2), may_alias));
  using Bits = uint16_t __attribute__((may_alias));
  Pair codes[R][S];
  half scales[R][S];
  const auto load = [&](int first) {
#pragma unroll
    for (int r = 0; r < R; ++r)
#pragma unroll
      for (int s = 0; s < S; ++s) {
        const auto& b = w[(first + r) * B + lane / 4 + 8 * s];
        codes[r][s] = __builtin_nontemporal_load(
            reinterpret_cast<const Pair*>(b.qs + offset));
        scales[r][s] = __builtin_bit_cast(
            half, __builtin_nontemporal_load(reinterpret_cast<const Bits*>(&b.d)));
      }
  };
  load(row);
  int input[T][S][2];
  float scale[T][S];
#pragma unroll
  for (int t = 0; t < T; ++t)
#pragma unroll
    for (int s = 0; s < S; ++s) {
      const auto& b = x[t * B + lane / 4 + 8 * s];
      __builtin_memcpy(input[t][s], b.qs + offset, 8);
      scale[t][s] = __low2float(b.ds);
    }
#pragma unroll 1
  for (; row < rows; row += step) {
    float sums[R][T] = {};
#pragma unroll
    for (int t = 0; t < T; ++t)
#pragma unroll
      for (int s = 0; s < S; ++s)
#pragma unroll
        for (int r = 0; r < R; ++r) {
          const auto v = codes[r][s];
          const int a = ggml_hip_dp4a(v[0], input[t][s][0], 0);
          const int dot = ggml_hip_dp4a(v[1], input[t][s][1], a);
          const float p = Q8Materialize(__half2float(scales[r][s]) * float(dot));
          sums[r][t] = Q8Materialize(__builtin_fmaf(p, scale[t][s], sums[r][t]));
        }
    if (row + step < rows)
      load(row + step);
#pragma unroll
    for (int r = 0; r < R; ++r)
#pragma unroll
      for (int t = 0; t < T; ++t) {
        const float result = warp_reduce_sum<32>(sums[r][t]);
        if (lane == 0)
          y[t * rows + row + r] = result;
      }
  }
}

template<int K, int T = 1>
static void LaunchG83(const void* w, const block_q8_1* x, float* y,
                      int rows, int tokens, hipStream_t stream) {
  if constexpr (T < (K == 2048 ? 8 : 3)) {
    if (tokens != T)
      return LaunchG83<K, T + 1>(w, x, y, rows, tokens, stream);
  }
  mul_mat_vec_q8_g83<K, T><<<16, 256, 0, stream>>>(
      static_cast<const block_q8_0*>(w), x, y, rows);
}

"""

DISPATCH = """  // Full QKV, QKVZ with/without the separate Z tail, and output.
  if (!gate && tokens >= 1 && input_stride == k / 32 &&
      ((k == 2048 && tokens <= 8 &&
        (rows == 9216 || rows == 11264 || rows == 12288)) ||
       (k == 4096 && tokens <= 3 && rows == 2048)) &&
      is_gfx1151_wave32()) {
    if (k == 2048)
      return LaunchG83<2048>(weights, input, output, rows, tokens, stream);
    return LaunchG83<4096>(weights, input, output, rows, tokens, stream);
  }
"""


def transform(source):
    start = source.index("void mul_mat_vec_q8_dispatch(")
    switch = source.index("  switch (tokens) {", start)
    return source[:start] + KERNEL + source[start:switch] + DISPATCH + source[switch:]


def apply(root):
    path = root.resolve(strict=True) / SOURCE
    if path.resolve(strict=True) != path:
        raise ValueError(f"G83 linked source {SOURCE}")
    raw = path.read_bytes()
    lf = raw.replace(b"\r\n", b"\n")
    if hashlib.sha256(lf).hexdigest() != PIN:
        raise ValueError(f"G82R3 input mismatch {SOURCE}")
    data = transform(lf.decode()).encode()
    path.write_bytes(data if raw == lf else data.replace(b"\n", b"\r\n"))
    print("G83 Qwen4 dense Q8_0 wave kernel applied", hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    apply(Path(sys.argv[1]))
