#pragma once
#include <atomic>
#include <chrono>
#include <cstdint>
#include <limits>
#include <memory>
#include <stdexcept>
#include <thread>
#include <unordered_map>
#include <vector>

// Single measurement at a time. Only the detached builder allocates index
// storage. Wait for the last owner to release it before the next case.
namespace meter {
constexpr auto unlimited = std::numeric_limits<std::size_t>::max();
inline std::atomic<std::size_t> live{}, peak{}, limit{unlimited}, refused{};

inline void drain() {
  auto until = std::chrono::steady_clock::now() + std::chrono::seconds(3);
  while (live.load() && std::chrono::steady_clock::now() < until)
    std::this_thread::yield();
  if (live) throw std::runtime_error("index still owned after teardown");
}

inline void start(std::size_t bytes = unlimited) {
  drain();
  peak = 0;
  refused = 0;
  limit = bytes;
}

template<class T>
struct Alloc {
  using value_type = T;
  Alloc() = default;
  template<class U> Alloc(const Alloc<U>&) {}
  template<class U> bool operator==(const Alloc<U>&) const { return true; }
  T* allocate(std::size_t count) {
    auto before = live.load();
    if (count > (limit.load() - before) / sizeof(T)) {
      ++refused;
      throw std::bad_alloc();
    }
    auto* p = std::allocator<T>{}.allocate(count);
    auto now = live.fetch_add(count * sizeof(T)) + count * sizeof(T);
    if (now > peak) peak = now;
    return p;
  }
  void deallocate(T* p, std::size_t count) {
    std::allocator<T>{}.deallocate(p, count);
    live -= count * sizeof(T);
  }
};
}  // namespace meter

template<class T> using Tracked = std::vector<T, meter::Alloc<T>>;
using TrackedMap = std::unordered_map<std::uint64_t, std::uint32_t, std::hash<std::uint64_t>,
    std::equal_to<std::uint64_t>, meter::Alloc<std::pair<const std::uint64_t, std::uint32_t>>>;
