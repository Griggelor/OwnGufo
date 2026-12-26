#pragma once
#include "src/runtime/hip/strict_vram.hpp"

namespace gufo::platform {
std::uint64_t StrictAvailableBytes();
}

namespace gufo::hip::strict71 {
using strict68::Bytes;

// An instantaneous rejection test, never a reservation. Every new pinned
// buffer is checked, including the first upload slots before the model walk.
inline bool HostFits(Bytes bytes, const char* phase) {
  if (!strict68::Enabled()) return true;
  const auto available = platform::StrictAvailableBytes();
  if (available >= strict68::kHostFloor &&
      bytes <= available - strict68::kHostFloor)
    return true;
  std::fprintf(stderr,
               "event=strict_vram phase=%s result=deny reason=host "
               "bytes=%llu host_free=%llu\n",
               phase, static_cast<unsigned long long>(bytes),
               static_cast<unsigned long long>(available));
  return false;
}
}  // namespace gufo::hip::strict71
