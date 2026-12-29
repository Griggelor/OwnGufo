// CPU probe, no HIP linkage. Extracts in alloc.inc and state.inc are from
// gufo contributors (2026, MIT, see LICENSE). All resources here are fake.
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <memory>
#include <new>
#include <string>
#include <vector>

enum Failure { none, device, host, event, registry };
Failure fault;
bool pending, early_free;
int hipSuccess = 0, hipEventDisableTiming = 0;
int device_count, host_count, event_count;
_Float16 buf[512];
int table[16], marker;

int hipMalloc(void** ptr, std::size_t n) {
  if (fault == device) return 1;
  assert(n <= sizeof(buf) && !device_count);
  ++device_count;
  *ptr = buf;
  return 0;
}
int hipHostMalloc(void** ptr, std::size_t n) {
  if (fault == host) return 1;
  assert(n <= sizeof(table) && !host_count);
  ++host_count;
  *ptr = table;
  return 0;
}
int hipEventCreateWithFlags(void** ptr, int) {
  if (fault == event) return 1;
  assert(!event_count);
  ++event_count;
  *ptr = &marker;
  return 0;
}
void hipFree(void* ptr) {
  assert(ptr == buf && device_count == 1);
  early_free |= pending;
  --device_count;
}
void hipHostFree(void* ptr) {
  assert(ptr == table && host_count == 1);
  early_free |= pending;
  --host_count;
}
void hipEventDestroy(void* ptr) {
  assert(ptr == &marker && event_count == 1);
  early_free |= pending;
  --event_count;
}
void Check(int rc, const char*) {
  if (rc) throw rc;
}
template<class T>
struct Inject : std::allocator<T> {
  T* allocate(std::size_t n) {
    if (fault == registry) throw std::bad_alloc();
    return std::allocator<T>::allocate(n);
  }
};
struct Impl {
  std::vector<void*, Inject<void*>> allocs;
  void ClearGraphs() {}
  struct Upload { void Finish(std::string*) {} };
  Upload* upload{};
  void *h_in{}, *h_out{};
  struct Shape { int kv() { return 2; } } sh;
  int next_state_id{};
  struct CountingSink {
    template<class T> T* Take(std::size_t) { return nullptr; }
  };
  CountingSink* counter{};
#include "alloc.inc"
};
struct Dflash2 {
  static constexpr int kLayers = 5, kWindow = 4, kRingRows = 8, kTableRows = 16;
  struct State {
    _Float16 *k[kLayers]{}, *v[kLayers]{}, *ctx{}, *restore{};
    std::int32_t *table{}, *host_table{};
    void *memory{}, *stored{};
    int width{}, table_count{}, first{}, valid{}, pending{}, pending_end{}, graph_id{};
  };
  Impl impl;
  Impl* impl_ = &impl;
  int width_ = 4;
  std::size_t StateBytes() const { return sizeof(buf); }
  bool NewState(State*, std::string*) const;
  static void FreeState(State&) noexcept;
};
#include "state.inc"

void empty() {
  assert(!device_count && !host_count && !event_count);
}
int main() {
  for (auto f : {none, device, registry}) {
    fault = f;
    try {
      Impl owner;
      owner.Alloc<float>(4);
      assert(f == none && device_count == 1);
    } catch (int rc) {
      assert(f == device && rc == 1);
    } catch (const std::bad_alloc&) {
      assert(f == registry);
    }
    if (f == registry) {
      std::printf("registry_orphans=%d\n", device_count);
      if (device_count) hipFree(buf);  // Reset the fake pool after observation.
    }
    empty();
  }
  Dflash2 engine;
  for (auto f : {device, host, event, none}) {
    fault = f;
    Dflash2::State st;
    std::string msg;
    bool ok = engine.NewState(&st, &msg);
    assert(ok == (f == none) && ok == msg.empty());
    if (!ok) empty();
    if (f == host)
      std::printf("stale_view=%d\n", st.ctx != nullptr);
    if (ok) assert(device_count == 1 && host_count == 1 && event_count == 1);
    engine.FreeState(st);
    engine.FreeState(st);
    empty();
    assert(!early_free);
  }
  Dflash2::State st;
  assert(engine.NewState(&st, nullptr));
  pending = true;  // Adversarial precondition, not an observed driver event.
  // Owner completion boundary.
  engine.FreeState(st);
  empty();
  std::printf("pending_at_release=%d\n", early_free);
}
