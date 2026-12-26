#pragma once
#include "src/runtime/hip/strict_vram.hpp"

namespace gufo::platform {
std::uint64_t StrictAvailableBytes();
}

namespace gufo::hip::strict71 {
using strict68::Bytes;

inline std::mutex& HostLock() {
  static std::mutex lock;
  return lock;
}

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

// Keep HIP's original allocation and matching hipHostFree. Direct pinned
// buffers do not pass through HostAllocations on the DFlash2 path.
template<class T>
inline hipError_t Pin(T** pointer, std::size_t bytes, unsigned flags = 0) {
  if (!strict68::Enabled()) return hipHostMalloc(pointer, bytes, flags);
  std::lock_guard guard(HostLock());
  if (!HostFits(bytes, "pin_direct")) return hipErrorOutOfMemory;
  return hipHostMalloc(pointer, bytes, flags);
}
}  // namespace gufo::hip::strict71
