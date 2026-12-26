#pragma once

#include <stdexcept>
#include "src/runtime/hip/strict_vram.hpp"

namespace gufo::hip::strict70 {
using strict68::Bytes;

inline Bytes Add(Bytes a, Bytes b) {
  if (b > UINT64_MAX - a) {
    std::fprintf(stderr, "event=nano_plan result=deny reason=overflow\n");
    throw std::runtime_error("Nano weight plan overflow");
  }
  return a + b;
}

// The upload scratch is reused, so charge one staging buffer and one flag.
// Additional workspace, vision and KV are still checked on allocation.
inline void Admit(Bytes trunk, Bytes mtp, Bytes other, Bytes staging) {
  if (!strict68::Enabled()) return;
  if (!trunk || !mtp || !staging) {
    std::fprintf(stderr, "event=nano_plan result=deny reason=incomplete\n");
    throw std::runtime_error("Incomplete strict Nano MTP plan");
  }
  const Bytes total = Add(Add(trunk, mtp), Add(other, staging));
  auto& gate = strict68::Policy();
  std::lock_guard guard(gate.lock);
  const bool fits = gate.Check("nano_plan", total, false, true);
  std::fprintf(stderr,
               "event=nano_plan result=%s trunk_bytes=%llu mtp_bytes=%llu "
               "other_bytes=%llu staging_bytes=%llu total_bytes=%llu\n",
               fits ? "allow" : "deny", static_cast<unsigned long long>(trunk),
               static_cast<unsigned long long>(mtp),
               static_cast<unsigned long long>(other),
               static_cast<unsigned long long>(staging),
               static_cast<unsigned long long>(total));
  if (!fits) throw std::runtime_error("Strict VRAM refused combined Nano MTP plan");
}
}  // namespace gufo::hip::strict70
