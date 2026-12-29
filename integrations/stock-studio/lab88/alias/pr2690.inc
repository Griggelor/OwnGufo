// MIT, Copyright (c) 2026 gufo contributors, see ../../../../LICENSE.
// gufo-org/gufo 1dcfdf5c, page_pin_windows.cpp + committed_backing.cpp excerpts.
namespace gufo::platform {
namespace {

// Reservations start on an allocation granularity boundary (64 KiB).
void* ReservationBase(const void* address) noexcept {
  SYSTEM_INFO info{};
  GetSystemInfo(&info);
  const auto value = reinterpret_cast<std::uintptr_t>(address);
  return reinterpret_cast<void*>(value - value % info.dwAllocationGranularity);
}

}  // namespace

bool HoldAddresses(const void* address, std::size_t bytes) noexcept {
  void* const base = ReservationBase(address);
  const auto offset = static_cast<std::size_t>(
      static_cast<const char*>(address) - static_cast<const char*>(base));
  return VirtualAlloc(base, offset + bytes, MEM_RESERVE, PAGE_NOACCESS) !=
         nullptr;
}

void ReleaseHeldAddresses(const void* address) noexcept {
  VirtualFree(ReservationBase(address), 0, MEM_RELEASE);
}

}  // namespace gufo::platform

namespace gufo::hip {
namespace detail {
namespace {
struct CommittedPages {
  void* data{};
  int pin{-1};
  // The device address of registered pages, held while they are registered.
  // Null for hipHostMalloc pages.
  void* device{};
  explicit operator bool() const { return data != nullptr; }
};

// The device address of just-registered pages, or null when it cannot be held.
// On Windows it is a number in a low range that HIP does not reserve for the
// CPU. If the process later gets ordinary memory at that number, every
// hipMemcpy given that memory uses these pages instead: a capture overwrites
// cached state without an error, or fails where the pages end (#2679).
void* HoldDeviceAddress(void* data, std::size_t bytes) {
  void* device = nullptr;
  if (hipHostGetDevicePointer(&device, data, 0) != hipSuccess)
    return nullptr;
  return device == data || platform::HoldAddresses(device, bytes) ? device
                                                                  : nullptr;
}

// Ordinary anonymous pages, then registered with the GPU. The platform leaf
// commits, opts out of THP and populates; registration stays here.
CommittedPages CommitPages(std::size_t bytes) {
  void* data = platform::CommitZeroedPages(bytes);
  if (data == nullptr)
    return {};
  const int pin = platform::PinHostPages(data, bytes);
  if (hipHostRegister(data, bytes, hipHostRegisterDefault) != hipSuccess) {
    platform::UnpinHostPages(pin);
    platform::ReleaseCommittedPages(data, bytes);
    return {};
  }
  void* device = HoldDeviceAddress(data, bytes);
  if (device == nullptr) {
    // The process already uses these numbers, and registering again would get
    // the same ones. hipHostMalloc has one address for the CPU and the GPU,
    // but HIP keeps part of such memory when it is freed, so it is only the
    // fallback.
    (void)hipHostUnregister(data);
    platform::UnpinHostPages(pin);
    platform::ReleaseCommittedPages(data, bytes);
    if (hipHostMalloc(&data, bytes, hipHostMallocDefault) != hipSuccess)
      return {};
    mem::ReleasableMemory::Process().Add(bytes);
    return {data};
  }
  mem::ReleasableMemory::Process().Add(bytes);
  return {data, pin, device};
}
bool HeapFree(std::size_t& free_bytes) {
  std::size_t total_bytes = 0;
  return mem::MemGetInfo(&free_bytes, &total_bytes) == hipSuccess;
}
void ReleasePages(CommittedPages pages, std::size_t bytes) {
  if (pages.device == nullptr) {
    (void)hipHostFree(pages.data);
  } else {
    if (hipHostUnregister(pages.data) == hipSuccess &&
        pages.device != pages.data)
      platform::ReleaseHeldAddresses(pages.device);
    platform::UnpinHostPages(pages.pin);
    platform::ReleaseCommittedPages(pages.data, bytes);
  }
  mem::ReleasableMemory::Process().Remove(bytes);
}
}  // namespace

