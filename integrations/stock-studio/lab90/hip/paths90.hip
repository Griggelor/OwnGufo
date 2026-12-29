// Isolated Windows qualification. No model, persistent state or background work.
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <chrono>
#include <string>
#include <thread>
#ifdef GPU90
#include <hip/hip_runtime.h>
#include <windows.h>
#endif
#include "gather90.hpp"
#include "stage90.hpp"

#ifdef GPU90
namespace paths90 {
#include "registration90.inc"

void check(bool ok) {
  if (!ok) throw 90;
}
void hipCheck(hipError_t code) {
  check(code == hipSuccess);
}
constexpr std::size_t size = 2ull << 20;
void room() {
  std::size_t available = 0, total = 0;
  hipCheck(hipMemGetInfo(&available, &total));
  check(available <= total && available >= (5ull << 30));
}

// Keep the real Windows host range alive until successful HIP unregistration.
// On uncertain DMA completion the isolated process exits with all pages held.
const char* transfer() {
  auto* p = static_cast<std::uint32_t*>(VirtualAlloc(nullptr,size,MEM_COMMIT | MEM_RESERVE,PAGE_READWRITE));
  check(p != nullptr);
  for (std::size_t i = 0; i < size / 4; ++i) p[i] = unsigned(i * 673u + 17u);
  auto release = [p]() { check(VirtualFree(p,0,MEM_RELEASE) != 0); };
  if (hipHostRegister(p, size, hipHostRegisterDefault) != hipSuccess) {
    release();
    return "denied_register";
  }
  void* alias = nullptr;
  void* reservation = nullptr;
  const auto status = hipHostGetDevicePointer(&alias,p,0);
  if (status == hipSuccess && alias && alias != p) reservation = ReserveCacheAlias(alias,size);
  if (status != hipSuccess || !alias || (alias != p && !reservation)) {
    UnregisterCachePages(p,"rollback");
    release();
    return "denied_address";
  }
  void* gpu = nullptr;
  hipCheck(hipMalloc(&gpu,size));
  hipCheck(hipMemcpy(gpu,p,size,hipMemcpyHostToDevice));
  hipCheck(hipDeviceSynchronize());
  for (std::size_t i = 0; i < size / 4; ++i) p[i] = 0;
  hipCheck(hipMemcpy(p,gpu,size,hipMemcpyDeviceToHost));
  hipCheck(hipDeviceSynchronize());
  bool equal = true;
  for (std::size_t i = 0; i < size / 4; ++i)
    if (p[i] != unsigned(i * 673u + 17u)) equal = false;
  hipCheck(hipFree(gpu));
  UnregisterCachePages(p,"release");
  if (reservation) check(ReleaseCacheAlias(reservation));
  release();
  check(equal);
  return reservation ? "held" : "same";
}

template<class Call> long long run(Call function) {
  using Clock = std::chrono::steady_clock;
  room();
  const auto start = Clock::now();
  function();
  hipCheck(hipDeviceSynchronize());
  return std::chrono::duration_cast<std::chrono::microseconds>(Clock::now()-start).count();
}

void device() {
  hipCheck(hipSetDevice(0));
  hipDeviceProp_t prop{};
  hipCheck(hipGetDeviceProperties(&prop,0));
  const std::string arch(prop.gcnArchName);
  check(arch.substr(0,arch.find(':'))=="gfx1151" && prop.warpSize==32);
  // Make runtime usage visible to several Windows monitor polls.
  room();
  void* visibility = nullptr;
  hipCheck(hipMalloc(&visibility, size));
  hipCheck(hipMemset(visibility, 0, size));
  hipCheck(hipDeviceSynchronize());
  std::this_thread::sleep_for(std::chrono::milliseconds(1250));
  hipCheck(hipFree(visibility));
  const auto gather = run([] { gather90::device(); });
  const auto stage = run([] { stage90::device(); });
  room();
  const auto registration = transfer();
  std::printf("GATHER checked=1 wall_us=%lld\nSTAGE checked=1 wall_us=%lld\n",gather,stage);
  std::printf("REGISTER bytes=2097152 result=%s\n", registration);
  std::puts("END paths90 gfx1151 wave=32");
}
} // namespace paths90
#endif

int main(int argc, char** argv) try {
  if (argc != 2) return 2;
  gather90::host();
  stage90::host();
  if (std::string(argv[1]) == "--check-install") {
    std::puts("PATHS90 READY");
    return 0;
  }
#ifdef GPU90
  if (std::string(argv[1]) == "--run-gfx1151") {
    paths90::device();
    return 0;
  }
#endif
  return 2;
} catch (...) {
  // Do not retry failed transfers or reuse possibly registered pointers.
  return 1;
}
