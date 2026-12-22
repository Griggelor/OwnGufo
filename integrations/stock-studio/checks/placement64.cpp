// CPU contract test for the G64 Studio deployment on a single device.
#include <cassert>
#include <cstdint>
#include <iostream>

#include "src/models/nemochonk_nano/nemochonk_residency.hpp"
#include "src/runtime/hip/admission_memory.hpp"

int main() {
  using namespace gufo::models::nemochonk;
  using gufo::hip::DedicatedFreeBytes;
  using gufo::hip::PrefersDedicatedMemory;
  constexpr std::uint64_t mib = 1ull << 20;
  constexpr std::uint64_t host = 22765 * mib;
  constexpr std::uint64_t needed = 61954 * mib;
  const auto free = DedicatedFreeBytes(104041 * mib, 110505 * mib, 98130 * mib);
  assert(free == 91666 * mib);
  assert(PrefersDedicatedMemory(98130 * mib, host));
  assert(!PrefersDedicatedMemory(512 * mib, host));
  assert(DedicatedFreeBytes(10, 100, 80) == 0);
  assert(PlanNanoResidency(needed, host, 0, 0, std::nullopt).automatic);
  assert(!PlanNanoResidency(needed, 0, 0, 0, std::nullopt).automatic);
  const DedicatedCapacity ample{free, 90000 * mib, 1000 * mib};
  const auto resident =
      PlanNanoResidency(needed, host, 4096 * mib, 2048 * mib, ample);
  assert(!resident.automatic);
  assert(resident.available_bytes == 89000 * mib);
  assert(resident.needed_bytes == needed + 6144 * mib);
  for (std::uint64_t device = 0; device <= 50; ++device) {
    for (std::uint64_t budget = 0; budget <= 50; ++budget) {
      for (std::uint64_t used = 0; used <= 50; ++used) {
        const DedicatedCapacity cap{device, budget, used};
        const auto d = PlanNanoResidency(24, 200, 3, 4, cap);
        assert(d.automatic == (device < 31 || budget < used + 31));
      }
    }
  }
  assert(PlanNanoResidency(UINT64_MAX, host, 1, 0, ample).automatic);
  assert(PlanNanoResidency(1, host, 2, UINT64_MAX, ample).automatic);
  std::cout << "G64 placement PASS 132651 capacity cases and boundary checks\n";
}
