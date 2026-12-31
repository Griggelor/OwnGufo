#include <algorithm>
#include <cassert>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <functional>
#include <map>
#include <mutex>
#include <optional>
#include <set>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

using hipEvent_t = int*;
using hipStream_t = int;
using hipError_t = int;
constexpr int hipSuccess=0, hipErrorOutOfMemory=1, hipMemAttachGlobal=0, hipMemAdviseSetCoarseGrain=0;
constexpr int hipHostMallocDefault=0, hipHostMallocNonCoherent=0, hipEventDisableTiming=0;
constexpr int hipMemcpyHostToDevice=0;
struct int4 { int x,y,z,w; };
int attempts, fail, last_event, managed;
bool allow = true;
std::map<void*, std::size_t> live;
std::set<int*> events;
int pinned; bool reject_host, reject_event;
// Real memory for pointer arithmetic in decode. Score storage is never dereferenced.
int hipMalloc(void** p, std::size_t bytes) {
  if (++attempts == fail) { *p = &attempts; return hipErrorOutOfMemory; }
  *p = std::malloc(bytes > (64u<<20) ? 256 : bytes);
  assert(*p && live.emplace(*p, bytes).second);
  return 0;
}
int hipMallocManaged(void**, std::size_t, int) { ++managed; return 1; }
int hipFree(void* p) {
  if (p) { assert(live.erase(p)==1); std::free(p); }
  return 0;
}
int hipEventCreateWithFlags(int** ev, int) {
  if (reject_event) { *ev = &last_event; return 1; }
  *ev = new int(++last_event);
  assert(events.insert(*ev).second);
  return 0;
}
int hipEventSynchronize(int* ev) { assert(events.contains(ev)); return 0; }
int hipEventDestroy(int* ev) { assert(events.erase(ev)==1); delete ev; return 0; }
void Check(int rc, const char*) { if (rc) throw std::runtime_error("test HIP failure"); }
int hipGetLastError() { return 0; }
int hipMemAdvise(void*, std::size_t, int, int) { return 0; }
int hipMemset(void*, int, std::size_t) { return 0; }
int hipHostGetDevicePointer(void**, void*, int) { std::abort(); }
const char* hipGetErrorString(int) { return "test failure"; }
constexpr int hipMemcpyDeviceToHost=1;
int hipMemcpyAsync(void* dst, const void* src, std::size_t n, int direction, int) {
  assert(direction==hipMemcpyDeviceToHost);
  std::memcpy(dst, src, n);
  return 0;
}
int hipStreamSynchronize(int) { return 0; }
int hipEventRecord(auto...) { std::abort(); }
namespace gufo::hip {
bool IsDeviceLoss(int) { return false; }
struct HostAllocations {
  int n{};
  ~HostAllocations() { pinned -= n; }
  int Allocate(void** p, std::size_t, unsigned) {
    if (reject_host) return 1;
    ++pinned; ++n; *p = nullptr; return 0;
  }
};
namespace mem { int MemGetInfo(auto...) { std::abort(); } }
}
