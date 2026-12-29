"""Protect Windows HIP cache aliases after G82R2. See lab90/registration."""
import hashlib
from pathlib import Path
import sys

BACKING = "src/runtime/hip/committed_backing.cpp"
WINDOWS = "src/platform/os/page_pin_windows.cpp"
HEADER = "src/platform/os/page_pin.hpp"
PINS = {
    BACKING: "1e37f265f28f6d9243891658341f9bc384735f275d730f960ceacfb4f31fb0cf",
    WINDOWS: "230ee211875ba9de11537dd77279798b393c2d72ff8ba48a77a189bbc93ac7ee",
    HEADER: "697eb715886a75f276961beb37bc0d5634411b18050b28b906111a3332aeb21e",
}

# Gufo #2690, adapted to reject an unsafe optional segment. Keep the actual
# reservation base so a release never has to reconstruct it from an alias.
API = """
#if defined(_WIN32)
inline constexpr bool kGuardCacheAlias = true;
void* ReserveCacheAlias(void* address, std::size_t bytes) noexcept;
bool ReleaseCacheAlias(void* base) noexcept;
#else
inline constexpr bool kGuardCacheAlias = false;
inline void* ReserveCacheAlias(void*, std::size_t) noexcept { return nullptr; }
inline bool ReleaseCacheAlias(void*) noexcept { return true; }
#endif
"""
LEAF = """
void* ReserveCacheAlias(void* address, std::size_t bytes) noexcept {
  SYSTEM_INFO info{};
  GetSystemInfo(&info);
  const auto value = reinterpret_cast<std::uintptr_t>(address);
  const auto offset = value % info.dwAllocationGranularity;
  if (value == offset || !bytes || bytes > UINTPTR_MAX - value)
    return nullptr;
  auto* base = reinterpret_cast<void*>(value - offset);
  return VirtualAlloc(base, offset + bytes, MEM_RESERVE, PAGE_NOACCESS);
}

bool ReleaseCacheAlias(void* base) noexcept {
  return VirtualFree(base, 0, MEM_RELEASE) != 0;
}
"""
UNREGISTER = r"""
// A live or ambiguous registration can alias unrelated transfers. Do not
// unwind the owner, return its credit, retry the address or free CPU pages.
void UnregisterCachePages(void* data, const char* phase) noexcept {
  const auto status = hipHostUnregister(data);
  if (status != hipSuccess) {
    std::fprintf(stderr,
                 "event=cache_registration82 result=fatal reason=unregister "
                 "phase=%s hip_status=%d exit=82\n",
                 phase, static_cast<int>(status));
    std::fflush(stderr);
    std::_Exit(82);
  }
}
"""
GUARD = r"""  void* reservation = nullptr;
  if constexpr (platform::kGuardCacheAlias) {
    void* device = nullptr;
    const auto status = hipHostGetDevicePointer(&device, data, 0);
    if (status == hipSuccess && device && device != data)
      reservation = platform::ReserveCacheAlias(device, bytes);
    if (status != hipSuccess || !device || (device != data && !reservation)) {
      UnregisterCachePages(data, "rollback");
      platform::UnpinHostPages(pin);
      platform::ReleaseCommittedPages(data, bytes);
      std::fprintf(stderr, "event=cache_registration82 result=denied reason=address hip_status=%d\n",
                   static_cast<int>(status));
      return {};
    }
    std::fprintf(stderr, "event=cache_registration82 result=%s bytes=%llu\n",
                 reservation ? "held" : "same", static_cast<unsigned long long>(bytes));
  }
  mem::ReleasableMemory::Process().Add(bytes);
  return {data, pin, reservation};"""


def transform(name, src):
    if name == HEADER:
        return src.replace("namespace gufo::platform {", "namespace gufo::platform {\n" + API)
    if name == WINDOWS:
        return src.replace("namespace gufo::platform {",
                           "#include <windows.h>\n\nnamespace gufo::platform {\n" + LEAF)
    if name != BACKING:
        raise ValueError(name)
    src = src.replace("#include <atomic>", "#include <atomic>\n#include <cstdio>\n#include <cstdlib>")
    src = src.replace("  int pin{-1};", "  int pin{-1};\n  void* reservation{};")
    src = src.replace("// Ordinary anonymous", UNREGISTER + "\n// Ordinary anonymous")
    src = src.replace("  if (hipHostRegister(data, bytes, hipHostRegisterDefault) != hipSuccess) {",
                      r'''  const auto registration = hipHostRegister(data, bytes, hipHostRegisterDefault);
  if (registration != hipSuccess) {
    std::fprintf(stderr, "event=cache_registration82 result=denied reason=register hip_status=%d\n",
                 static_cast<int>(registration));''')
    src = src.replace("  mem::ReleasableMemory::Process().Add(bytes);\n  return {data, pin};", GUARD)
    return src.replace("  (void)hipHostUnregister(pages.data);", r'''  UnregisterCachePages(pages.data, "release");
  if (pages.reservation && !platform::ReleaseCacheAlias(pages.reservation))
    std::fprintf(stderr, "event=cache_registration82 result=retained reason=reservation\n");''')


def apply(root: Path):
    root = root.resolve(strict=True)
    changes = {}
    for name, digest in PINS.items():
        path = root / name
        raw = path.read_bytes()
        lf = raw.replace(b"\r\n", b"\n")
        if path.resolve() != path or hashlib.sha256(lf).hexdigest() != digest:
            raise ValueError(f"G82R3 cache registration input mismatch {name}")
        out = transform(name, lf.decode()).encode()
        changes[path] = out if raw == lf else out.replace(b"\n", b"\r\n")
    for path, data in changes.items():
        path.write_bytes(data)
    print("G82R3 cache registration ownership and Windows alias guard applied")


if __name__ == "__main__":
    apply(Path(sys.argv[1]))
