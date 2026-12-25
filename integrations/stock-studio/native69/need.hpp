#pragma once

#include <gufo/ext/memory_need.hpp>
#include "src/platform/os/os_info.hpp"
#include "src/runtime/hip/strict_vram.hpp"

namespace gufo::hip::strict69 {
using strict68::Bytes;
struct Denied { const char* reason; };

inline Bytes Add(Bytes a, Bytes b) {
  if (strict68::Enabled() && b > UINT64_MAX - a)
    throw Denied{"overflow"};
  return a + b;
}

inline Bytes Multiply(Bytes n, Bytes size) {
  if (strict68::Enabled() && n && size > UINT64_MAX / n)
    throw Denied{"overflow"};
  return n * size;
}

// The announced managed share already belongs to weight_bytes. The optional
// measured error is neither a bound nor a prerequisite for this rejection gate.
inline void Require(const ext::MemoryNeed& need) {
  if (!strict68::Enabled()) return;
  const Bytes gpu = Add(Add(need.weight_bytes, need.buffer_bytes),
                        Add(need.state_bytes, need.growth_bytes));
  if (!need.weight_bytes || need.managed_bytes > need.weight_bytes)
    throw Denied{"invalid_plan"};
  auto& gate = strict68::Policy();
  std::lock_guard guard(gate.lock);
  const auto host = platform::QueryHostMemory();
  if (!host || host->available_bytes < strict68::kHostFloor ||
      need.host_bytes > host->available_bytes - strict68::kHostFloor)
    throw Denied{"host"};
  if (!gate.Check("qwen_plan", gpu, false, true))
    throw Denied{"device"};
  std::fprintf(stderr, "event=qwen_plan result=allow gpu_bytes=%llu host_bytes=%llu\n",
               static_cast<unsigned long long>(gpu),
               static_cast<unsigned long long>(need.host_bytes));
}
}  // namespace gufo::hip::strict69
