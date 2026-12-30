"""Install the exact Nano MTP shortlist selector on pinned G85 sources."""
from hashlib import sha256
from pathlib import Path
import sys

BASE = Path("src/models/nemochonk_nano/hip")
PINS = {
    "nemochonk_mega_spec.hip": "9880ce252984b056d3220644ce8fddea4e21ab80d9d96f4b27b5d6ec8f2442c5",
    "nemochonk_mega_spec.hpp": "73f1f42d1617a888d366fd91d1b617855ef54682213b402a11048536357d68ab",
}

KERNEL = r"""
using Rank86 = std::uint64_t;
constexpr int kThreads86 = 1024;
static_assert(kWave == 32 && kTopSmallN == 2 * kThreads86);

__device__ __forceinline__ Rank86 RankAt86(const float* x, int i) {
  const float v = x[i];
  if (v != v)
    return 0;
  return (static_cast<Rank86>(TopKey(v)) << 32) | ~static_cast<std::uint32_t>(i);
}

__device__ __forceinline__ Rank86 Exchange86(Rank86 a, int offset, bool high) {
  const auto lo = __shfl_xor(static_cast<unsigned>(a), offset, kWave);
  const auto hi = __shfl_xor(static_cast<unsigned>(a >> 32), offset, kWave);
  const Rank86 b = (static_cast<Rank86>(hi) << 32) | lo;
  return high == (a > b) ? a : b;
}

template <int width>
__device__ __forceinline__ Rank86 Merge86(Rank86 a, int lane) {
#pragma unroll
  for (int d = width / 2; d; d >>= 1)
    a = Exchange86(a, d, (lane & d) == 0);
  return a;
}

// The two halves of each wave's input sort in opposite directions.
// A compare-split keeps their upper half, then a bitonic merge orders it.
// Truncation is exact: every discarded entry already has K better entries
// in its own list. Equal scores sort by shortlist position, never token ID.
template <int K>
__global__ __launch_bounds__(kThreads86) void DraftTop86(
    const float* __restrict__ x, const std::int32_t* __restrict__ table,
    std::int32_t* __restrict__ ids, float* __restrict__ vals, int ld_out) {
  constexpr int waves = kThreads86 / kWave;
  __shared__ Rank86 lists[waves][K];
  const int t = threadIdx.x, wave = t / kWave, lane = t % kWave;
  const auto base = static_cast<std::size_t>(blockIdx.x) * kTopSmallN;
  x += base;
  table += base;
  Rank86 a = RankAt86(x, t), b = RankAt86(x, t + kThreads86);
#pragma unroll
  for (int span = 2; span <= kWave; span <<= 1) {
#pragma unroll
    for (int d = span / 2; d; d >>= 1) {
      const bool high = ((lane & span) == 0) == ((lane & d) == 0);
      a = Exchange86(a, d, high);
      b = Exchange86(b, d, !high);
    }
  }
  a = Merge86<kWave>(a > b ? a : b, lane);
  // A surviving wave overwrites only its own list, after its partner has
  // published its list. All waves participate in every barrier.
#pragma unroll
  for (int half_count = waves / 2; half_count; half_count >>= 1) {
    if (wave < 2 * half_count && lane < K)
      lists[wave][lane] = a;
    __syncthreads();
    if (wave < half_count) {
      b = lists[wave + half_count][K - 1 - (lane % K)];
      a = Merge86<K>(a > b ? a : b, lane);
    }
  }
  if (wave == 0 && lane < K) {
    const auto dst = static_cast<std::size_t>(blockIdx.x) * ld_out + lane;
    if (a == 0) {
      ids[dst] = 0x7FFFFFFF;
      vals[dst] = -INFINITY;
    } else {
      const int i = static_cast<int>(~static_cast<std::uint32_t>(a));
      ids[dst] = table[i];
      vals[dst] = x[i];
    }
  }
}

"""

DISPATCH = r"""  if (n == kTopSmallN && rows >= 1 && (k == 8 || k == 32)) {
    if (k == 8) {
      DraftTop86<8><<<rows, kThreads86, 0, s>>>(x, table, ids, vals, ld_out);
      [[maybe_unused]] static const int first8 =
          std::fprintf(stderr, "event=nano_mtp86 k=8 phase=launch\n");
    } else {
      DraftTop86<32><<<rows, kThreads86, 0, s>>>(x, table, ids, vals, ld_out);
      [[maybe_unused]] static const int first32 =
          std::fprintf(stderr, "event=nano_mtp86 k=32 phase=launch\n");
    }
    return true;
  }
"""


def apply(root):
    paths = {k: root / BASE / k for k in PINS}
    src = {k: p.read_text(encoding="utf-8") for k, p in paths.items()}
    for key, pin in PINS.items():
        if sha256(src[key].encode()).hexdigest() != pin:
            raise ValueError("G86 MTP input drift " + key)

    def edit(ext, old, new):
        key = "nemochonk_mega_spec." + ext
        if src[key].count(old) != 1:
            raise ValueError("G86 MTP anchor " + old)
        src[key] = src[key].replace(old, new)

    edit("hip", "#include <cmath>", "#include <cmath>\n#include <cstdio>")
    marker = "/// One wave: each lane keeps"
    edit("hip", marker, KERNEL + marker)
    marker = "  if (n < 1 || n > kTopSmallN"
    edit("hip", marker, DISPATCH + marker)
    edit("hpp", "(n <= 2048, k <= 8):", "(n <= 2048, k <= 8\n/// or n == 2048, k == 32):")
    edit("hpp", "one-wave launch.", "launch.")
    edit("hpp", "a wave each", "a block each")
    for key, path in paths.items():
        path.write_bytes(src[key].encode())
    print("G86 Nano MTP shortlist top-8/32 installed")


if __name__ == "__main__":
    apply(Path(sys.argv[1]))
