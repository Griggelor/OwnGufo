#pragma once
#include <gufo/ext/memory_need.hpp>
#include <stdexcept>

namespace gufo::hip::strict71 {
struct Refusal : std::runtime_error {
  explicit Refusal(const char* why) : std::runtime_error(why) {}
};

inline Bytes Add(Bytes a, Bytes b) {
  if (strict68::Enabled() && b > UINT64_MAX - a)
    throw Refusal("overflow");
  return a + b;
}

inline Bytes Multiply(Bytes n, Bytes size) {
  if (strict68::Enabled() && n && size > UINT64_MAX / n)
    throw Refusal("overflow");
  return n * size;
}

// These are concurrent ready-state components. Scratch used only for the
// upload belongs to the separate weight gate, not to the session lifetime.
inline void Require(const ext::MemoryNeed& need, bool nano) {
  if (!strict68::Enabled()) return;
  const char* profile = nano ? "nano" : "qwen";
  if (!need.weight_bytes || !need.buffer_bytes || need.managed_bytes ||
      (!need.state_bytes && !need.growth_bytes) ||
      need.error_bytes != ext::kCountedNeedErrorBytes)
    throw Refusal("invalid_plan");
  const auto gpu = Add(Add(need.weight_bytes, need.buffer_bytes),
                       Add(Add(need.state_bytes, need.growth_bytes),
                           *need.error_bytes));
  // Leave the maximum adapter checkpoint allowance free even when the
  // requested cache is smaller. Actual pinned buffers are checked again.
  const auto host = Add(need.host_bytes, 2ull << 30);
  auto& gate = strict68::Policy();
  std::lock_guard guard(gate.lock);
  if (!HostFits(host, "host_plan")) throw Refusal("host");
  if (!gate.Check("capacity_plan", gpu, false, true)) throw Refusal("device");
  const auto u = [](Bytes b) { return static_cast<unsigned long long>(b); };
  std::fprintf(stderr,
               "event=capacity_plan profile=%s result=allow weight_bytes=%llu "
               "buffer_bytes=%llu state_bytes=%llu growth_bytes=%llu "
               "host_bytes=%llu error_bytes=%llu gpu_bytes=%llu\n",
               profile, u(need.weight_bytes), u(need.buffer_bytes),
               u(need.state_bytes), u(need.growth_bytes), u(need.host_bytes),
               u(*need.error_bytes), u(gpu));
  if (!nano)
    std::fprintf(stderr, "event=qwen_plan result=allow gpu_bytes=%llu host_bytes=%llu\n",
                 u(gpu), u(need.host_bytes));
}
}  // namespace gufo::hip::strict71
