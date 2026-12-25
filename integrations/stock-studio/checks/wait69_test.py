"""python -B checks/wait69_test.py <clean Gufo checkout> (C++20 CPU).

Exercise the real poll and host recovery code with deterministic HIP stand-ins.
This does not test device scheduling, visibility across agents, or kernel output.
Run nemochonk_nano.waits on the GPU for the five launch cases.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def extract(path, start, end):
    source = path.read_text(encoding="utf-8")
    if source.count(start) != 1:
        raise ValueError(f"{path.name}: expected one {start!r}")
    first = source.index(start)
    last = source.index(end, first)
    return source[first:last + len(end)]


STUBS = r"""
#include <atomic>
#include <cassert>
#include <cstring>
#include <iostream>
#include <stdexcept>
#include <string>

#define __device__
#define __HIP_MEMORY_SCOPE_AGENT 1
#define __HIP_MEMORY_SCOPE_SYSTEM 2
unsigned loads, sleeps, stores, fences, ready_on, expected_sleep;

unsigned __hip_atomic_load(const unsigned* p, int order, int scope) {
  assert(order == __ATOMIC_ACQUIRE && scope == __HIP_MEMORY_SCOPE_AGENT);
  return ++loads == ready_on ? 10 : *p;
}
void __hip_atomic_store(unsigned* p, unsigned value, int order, int scope) {
  assert(order == __ATOMIC_RELEASE && scope == __HIP_MEMORY_SCOPE_SYSTEM);
  assert(value == 1);
  ++stores;
  *p = value;
}
void __builtin_amdgcn_s_sleep(unsigned delay) {
  assert(delay == expected_sleep);
  ++sleeps;
}
#define __atomic_thread_fence(order) do { \
  assert((order) == __ATOMIC_SEQ_CST && stores == 1); ++fences; \
} while (false)

namespace gufo::models::nemochonk::hipk {
"""

HOST = r"""
unsigned resets;
void ResetAttentionCounters(int) { ++resets; }
}
namespace hipk = gufo::models::nemochonk::hipk;

int fail_sync, syncs, logs, cleared;
bool fail_memset;
int hipStreamSynchronize(int) { return ++syncs == fail_sync; }
int hipMemsetAsync(unsigned* p, int value, size_t n, int) {
  if (fail_memset) return 1;
  std::memset(p, value, n);
  return 0;
}
int hipGetLastError() { return ++cleared; }
void Check(int rc, const char* message) {
  if (rc) throw std::runtime_error(message);
}
namespace server {
struct Logger {
  static void Error(const char*, const char* message) {
    assert(std::strstr(message, "event=gpu_wait_gave_up"));
    ++logs;
  }
};
}
struct Engine {
  struct Host { unsigned wait_gave_up; } host{}, *host_out_ = &host;
  unsigned buf[16]{}, *gdp_sync_ = buf;
  size_t gdp_sync_bytes_ = sizeof(buf);
  int stream_ = 0;
  void Synchronize(const char*);
  void Settle() noexcept;
  bool TakeWaitError();
};
"""

CASES = r"""
template<int delay> void polls() {
  expected_sleep = delay;
  unsigned cases = 0;
  for (unsigned limit = 0; limit < 8; ++limit)
    for (ready_on = 0; ready_on < 10; ++ready_on)
      for (unsigned start : {0u, 10u, 11u})
        for (unsigned sticky : {0u, 1u}) {
          loads = sleeps = stores = fences = 0;
          unsigned gave_up = sticky;
          hipk::WaitAtLeast<delay>(&start, 10, {&gave_up, limit});
          // ready_on == 0 means the producer never runs.
          unsigned first = start >= 10 ? 1 : ready_on;
          bool success = first && first <= limit;
          assert(loads == (success ? first : limit));
          assert(sleeps == (success ? first - 1 : limit));
          assert(stores == !success && fences == !success);
          assert(gave_up == (sticky || !success));
          ++cases;
        }
  std::cout << "sleep=" << delay << " cases=" << cases << " passed\n";
}

int main() {
  polls<1>();
  polls<2>();
  assert(hipk::WaitBound{}.rounds == 16777216);
  // A normal timeout, failure of either synchronization, or failed GDP reset.
  for (int fault : {0, 1, 2, 3}) {
    Engine e;
    syncs = logs = hipk::resets = 0;
    fail_sync = fault;
    fail_memset = fault == 3;
    e.host.wait_gave_up = 1;
    e.buf[15] = 77;
    bool caught = false;
    try {
      e.Synchronize("test");
    } catch (const std::runtime_error&) {
      caught = true;
    }
    assert(caught);
    assert(e.host.wait_gave_up == (fault != 0));
    assert(logs == (fault != 1) && hipk::resets == (fault != 1));
    fail_memset = false;
    fail_sync = 0;
    e.Settle();
    assert(!e.host.wait_gave_up && !e.buf[15]);
    const unsigned before = hipk::resets;
    e.Synchronize("clean");
    assert(hipk::resets == before);
  }
  Engine e;
  fail_memset = true;
  e.host.wait_gave_up = 1;
  e.Settle();
  assert(cleared == 1 && e.host.wait_gave_up);
  fail_memset = false;
  e.gdp_sync_ = nullptr;
  e.Settle();
  assert(!e.host.wait_gave_up);
  std::cout << "5 host recovery cases passed\n";
}
"""


def run(root):
    nano = root / "src/models/nemochonk_nano"
    hip = nano / "hip"
    engine = nano / "nemochonk_engine.cpp"
    units = [
        STUBS,
        extract(hip / "nemochonk_kernels.hpp", "struct WaitBound {", "\n};"),
        extract(hip / "nemochonk_waits.hpp", "template<int kSleep>", "\n}"),
        HOST,
        extract(engine, "void Engine::Synchronize(", "\n}"),
        extract(engine, "void Engine::Settle(", "\n}"),
        extract(engine, "bool Engine::TakeWaitError(", "\n}"),
        CASES,
    ]
    with tempfile.TemporaryDirectory() as work:
        source = Path(work) / "wait.cpp"
        binary = Path(work) / "wait.exe"
        source.write_text("\n".join(units), encoding="utf-8")
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++20", "-Wall", "-Wextra", "-Werror", "-O2",
                        str(source), "-o", str(binary)], check=True, timeout=60)
        subprocess.run([str(binary)], check=True, timeout=10)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
