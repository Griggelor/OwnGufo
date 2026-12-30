"""G83 Nano weight loads on a disposable G82R3 build tree.

Adapted from gufo-org/gufo #2704 at 9b20e2b6915db2b305389d35e0cc267d7c6b5812.
Copyright (c) 2026 gufo contributors, MIT (see repository LICENSE).
"""
import hashlib
from pathlib import Path
import sys

HIP = Path("src/models/nemochonk_nano/hip")
HEADER = "nemochonk_load_once.hpp"
COMMON = "nemochonk_kernels_common.hpp"
GDP = "nemochonk_mega_gdp.hip"
SPARSE = "nemochonk_sparse_gemv.hip"
# Include the two other dispatchers: the single-token-block proof depends
# on their template arguments even though their code does not change.
PINS = {
    COMMON: "d7339306e55b959eb3c55d673a61bc2c0a859079a9b89b7ec3cd778f59a0066d",
    GDP: "ef03f937ca7d32ebae4c9de4c175a10b1f65d959ecbaef832ec2225e4408a5ad",
    SPARSE: "d31a0f7b9ba875f92d46c7247228513dddcba4a8e0f836a705f0fcb2451ba084",
    "nemochonk_kernels.hip": "cea97ef0d778992f38e72e3169d1d494f73e7f1629d580b4891e4e959586e321",
    "nemochonk_mega_batch.hip": "6e2768ef04d5b7fd54cb6e6403b55b1a906ca81c02d67db058fbd50e4177b456",
}

LOAD = """// Copyright (c) 2026 gufo contributors. MIT, see LICENSE.
// G83 adaptation of gufo-org/gufo #2704, NemoChonk decode weights only.
#pragma once

#include <hip/hip_runtime.h>

#include <cstdint>
#include <type_traits>

namespace gufo::models::nemochonk::hipk {

template<class T>
__device__ __forceinline__ T LoadOnce(const T* p) {
  static_assert(std::is_trivially_copyable_v<T>);
  static_assert(sizeof(T) == 4 || sizeof(T) == 8 || sizeof(T) == 16);
#if defined(__HIP_DEVICE_COMPILE__) && defined(__gfx1151__) && defined(__clang__)
#if __has_builtin(__builtin_nontemporal_load)
  T v;
  if constexpr (sizeof(T) == 4) {
    static_assert(alignof(T) >= alignof(std::uint32_t));
    typedef std::uint32_t Word __attribute__((may_alias));
    const Word w = __builtin_nontemporal_load(reinterpret_cast<const Word*>(p));
    __builtin_memcpy(&v, &w, sizeof(T));
  } else {
    typedef std::uint32_t Words __attribute__((
        ext_vector_type(sizeof(T) / 4), may_alias, aligned(alignof(T))));
    const Words w =
        __builtin_nontemporal_load(reinterpret_cast<const Words*>(p));
    __builtin_memcpy(&v, &w, sizeof(T));
  }
  return v;
#else
  return *p;
#endif
#else
  return *p;
#endif
}

}  // namespace gufo::models::nemochonk::hipk
"""


def once(src, before, after):
    if src.count(before) != 1:
        raise ValueError(f"G83 Nano memory anchor drift: {before[:60]}")
    return src.replace(before, after)


def include(src, name):
    anchor = f'#include "{HIP.as_posix()}/{name}"'
    return once(src, anchor, anchor + f'\n#include "{HIP.as_posix()}/{HEADER}"')


def apply(root):
    base = Path(root) / HIP
    if (base / HEADER).exists() or (base / HEADER).is_symlink():
        raise ValueError(f"G83 Nano memory: {HEADER} already present")
    sources = {}
    for name, pin in PINS.items():
        path = base / name
        data = path.read_bytes().replace(b"\r\n", b"\n")
        if path.is_symlink() or hashlib.sha256(data).hexdigest() != pin:
            raise ValueError(f"G83 Nano memory: expected G82R3 input {name}")
        sources[name] = data.decode("utf-8")

    common = once(
        include(sources[COMMON], "nemochonk_kernels.hpp"),
        """        q[r] = *reinterpret_cast<const int4*>(
            qs + static_cast<std::size_t>(row) * ldq + off);""",
        """        // Inexact blocks of eight may share weights across token
        // chunks. Keep their ordinary loads, including the last chunk.
        constexpr bool kOnce = kTokens != 8 || kExact;
        const auto* p = reinterpret_cast<const int4*>(
            qs + static_cast<std::size_t>(row) * ldq + off);
        q[r] = kOnce ? LoadOnce(p) : *p;""",
    )
    gdp = once(
        include(sources[GDP], COMMON),
        "q[g][it] = *reinterpret_cast<const int4*>(qs + row * ldq + off);",
        "q[g][it] = LoadOnce(reinterpret_cast<const int4*>(qs + row * ldq + off));",
    )
    sparse = once(
        include(sources[SPARSE], "nemochonk_sparse_gemv.hpp"),
        """                 ? *reinterpret_cast<const std::uint32_t*>(
                       qs + static_cast<std::size_t>(off + i) * n + r0)""",
        """                 ? LoadOnce(reinterpret_cast<const std::uint32_t*>(
                       qs + static_cast<std::size_t>(off + i) * n + r0))""",
    )
    with (base / HEADER).open("xb") as out:
        out.write(LOAD.encode("utf-8"))
    for name, source in ((COMMON, common), (GDP, gdp), (SPARSE, sparse)):
        (base / name).write_bytes(source.encode("utf-8"))
    print("G83 Nano three guarded weight sites applied (gfx1151 device build)")


if __name__ == "__main__":
    apply(Path(sys.argv[1]))
