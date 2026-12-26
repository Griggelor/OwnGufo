#pragma once
#include "src/runtime/hip/strict_vram.hpp"

namespace gufo::platform {
std::uint64_t LiveCommitBytes();
std::uint64_t StrictAvailableBytes();
}

namespace gufo::hip::strict71 {
using strict68::Bytes;
// Gufo #2615, adapted to the local policy. Do not rely on a page file
// growing later. A failed Windows query returns zero. On other platforms
// the commit check is disabled and the normal host checks still apply.
inline bool CacheFits(Bytes available, Bytes requested, Bytes reserve) {
  return available >= reserve && requested <= available - reserve;
}

inline const char* CacheLimit(Bytes bytes) {
#if defined(_WIN32)
  const auto available = platform::LiveCommitBytes();
  const auto reserve = strict68::Enabled() ? strict68::kHostFloor : 4ull << 30;
  if (!CacheFits(available, bytes, reserve)) return "commit_reserve";
  if (strict68::Enabled() &&
      !CacheFits(platform::StrictAvailableBytes(), bytes, reserve))
    return "host_reserve";
#else
  (void)bytes;
#endif
  return nullptr;
}
}  // namespace gufo::hip::strict71
