// MIT, Copyright (c) 2026 gufo contributors, see ../../../../LICENSE.
// gufo-org/gufo 4da5cd87, committed_backing.cpp excerpt.
namespace gufo::hip {
namespace detail {
namespace {
struct CommittedPages {
  void* data{};
  int pin{-1};
  explicit operator bool() const { return data != nullptr; }
};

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
  mem::ReleasableMemory::Process().Add(bytes);
  return {data, pin};
}
bool HeapFree(std::size_t& free_bytes) {
  std::size_t total_bytes = 0;
  return mem::MemGetInfo(&free_bytes, &total_bytes) == hipSuccess;
}
void ReleasePages(CommittedPages pages, std::size_t bytes) {
  (void)hipHostUnregister(pages.data);
  platform::UnpinHostPages(pages.pin);
  platform::ReleaseCommittedPages(pages.data, bytes);
  mem::ReleasableMemory::Process().Remove(bytes);
}
}  // namespace

