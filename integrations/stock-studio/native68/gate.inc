// Compiled once as C++20 in gufo_mem_hip. Keep all C++20 OS and admission
// dependencies out of the C++17 HIP translation units.
#include "src/runtime/hip/admission_query.hpp"
namespace gufo::hip::strict68 {
bool Gate::Check(const char* phase, Bytes bytes, bool page, bool plan) {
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
}  // namespace gufo::hip::strict68
