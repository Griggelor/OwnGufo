#pragma once

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <mutex>

#include "src/runtime/hip/admission_query.hpp"
#include "src/runtime/hip/heap_placement.hpp"

namespace gufo::hip::strict68 {
using Bytes = std::uint64_t;
inline constexpr Bytes kHostFloor = 8ull << 30;
inline constexpr Bytes kWindow = 64ull << 20;

// A process has one immutable policy. Only an absent switch or "0" opts out.
inline bool Enabled() {
  static const bool enabled = [] {
    const char* s = std::getenv("OWNGUFO_STRICT_VRAM");
    return s && std::string_view(s) != "0";
  }();
  return enabled;
}

inline Bytes Remaining(Bytes capacity, Bytes used) {
  return capacity > used ? capacity - used : 0;
}

struct Gate {
  std::mutex lock;
  using Clock = std::chrono::steady_clock;
  Clock::time_point expiry{};
  int device = -1;
  Bytes credit = 0;
  bool mapping = false;
  bool announced = false;

  // A context page can materialize an existing promise. Charge uncommitted
  // state only against unrelated allocations, never twice against that page.
  bool Check(const char* phase, Bytes bytes, bool page, bool plan) {
    int current = -1;
    if (hipGetDevice(&current) != hipSuccess) {
      credit = 0;
      std::fprintf(stderr, "event=strict_vram result=deny reason=device\n");
      return false;
    }
    const auto now = Clock::now();
    if (!plan && bytes < kWindow && device == current && mapping == page &&
        now < expiry && bytes <= credit) {
      credit -= bytes;
      return true;
    }
    credit = 0;
    std::size_t free = 0, total = 0;
    const bool hip_ok = hipMemGetInfo(&free, &total) == hipSuccess;
    const auto local = QueryDeviceLocalBudget();
    const auto host = platform::QueryHostMemory();
    if (!hip_ok || total == 0 || free > total || !local || !host || !local->dedicated_bytes) {
      std::fprintf(stderr, "event=strict_vram phase=%s result=deny reason=unknown "
                   "hip=%d dxgi=%d dedicated=%d host=%d\n", phase, int(hip_ok),
                   int(bool(local)), int(local && local->dedicated_bytes), int(bool(host)));
      return false;
    }
    const Bytes available = Remaining(
        std::min(local->budget_bytes, local->dedicated_bytes), local->usage_bytes);
    // HIP's heap can include shared system RAM above the firmware carve-out.
    const Bytes dedicated = DedicatedFreeBytes(free, total, local->dedicated_bytes);
    const Bytes raw = std::min(dedicated, available);
    const Bytes usable = page ? raw : mem::LessOutstanding(raw);
    const bool ok = host->available_bytes >= kHostFloor &&
                    HeapFitsAboveReserve(usable, bytes);
    if (!announced || !ok || plan || bytes >= (1ull << 30)) {
      std::fprintf(stderr, "event=strict_vram phase=%s result=%s bytes=%llu "
                   "hip_free=%llu hip_dedicated_free=%llu local_free=%llu usable=%llu host_free=%llu\n",
                   phase, ok ? "allow" : "deny", (unsigned long long)bytes,
                   (unsigned long long)free, (unsigned long long)dedicated,
                   (unsigned long long)available,
                   (unsigned long long)usable, (unsigned long long)host->available_bytes);
      announced = true;
    }
    if (ok && !plan && bytes < kWindow) {
      device = current;
      mapping = page;
      expiry = now + std::chrono::milliseconds(100);
      credit = std::min(kWindow, usable - kDispatchReserve) - bytes;
    }
    return ok;
  }
};

inline Gate& Policy() {
  static Gate gate;
  return gate;
}

inline bool WeightsFit(Bytes bytes) {
  if (!Enabled()) return true;
  auto& gate = Policy();
  std::lock_guard guard(gate.lock);
  return gate.Check("weight_plan", bytes, false, true);
}

template<class Allocate>
inline hipError_t Checked(const char* phase, Bytes bytes, bool page, Allocate fn) {
  if (!Enabled()) return fn();
  auto& gate = Policy();
  std::lock_guard guard(gate.lock);
  if (!gate.Check(phase, bytes, page, false)) return hipErrorOutOfMemory;
  const auto status = fn();
  static bool reported = false;
  if (!reported || status != hipSuccess || bytes >= (1ull << 30)) {
    std::fprintf(stderr, "event=strict_vram phase=%s result=%s bytes=%llu status=%d\n",
                 phase, status == hipSuccess ? "device" : "failed",
                 (unsigned long long)bytes, int(status));
    reported = true;
  }
  if (status != hipSuccess) gate.credit = 0;
  return status;
}

template<class T>
inline hipError_t Device(T** p, std::size_t bytes, const char* phase = "device") {
  return Checked(phase, bytes, false, [&] { return hipMalloc(p, bytes); });
}

template<bool Context, class H, class P>
inline hipError_t Pages(H* handle, std::size_t bytes, P* props, unsigned flags) {
  return Checked("pages", bytes, Context, [&] {
    return hipMemCreate(handle, bytes, props, flags);
  });
}
}  // namespace gufo::hip::strict68
