// Placement policy for the Nano trunk. All inputs are in bytes.
#pragma once

#include <algorithm>
#include <cstdint>
#include <limits>
#include <optional>

namespace gufo::models::nemochonk {

struct ExpertStreamingDecision {
  bool automatic{false};
  std::uint64_t needed_bytes{0};
  std::uint64_t available_bytes{0};
  std::uint64_t host_bytes{0};
  std::uint64_t dedicated_free_bytes{0};
  std::uint64_t budget_left_bytes{0};
  std::uint64_t session_bytes{0};
  std::uint64_t vision_extra_bytes{0};
  const char* source{"explicit"};
  bool allocation_fallback{false};
};

struct DedicatedCapacity {
  std::uint64_t free_bytes;
  std::uint64_t budget_bytes;
  std::uint64_t usage_bytes;
};

// A valid zero VRAM reading means the device is full. A missing reading
// preserves Gufo's host policy, including its unknown-host convention.
[[nodiscard]] inline ExpertStreamingDecision PlanNanoResidency(
    std::uint64_t needed, std::uint64_t host, std::uint64_t session,
    std::uint64_t vision_extra, std::optional<DedicatedCapacity> device) {
  ExpertStreamingDecision d;
  d.host_bytes = host;
  d.available_bytes = host;
  d.needed_bytes = needed;
  d.source = "host";
  if (!device) {
    d.automatic = host != 0 && needed > host;
    return d;
  }
  d.source = "dedicated_vram";
  d.dedicated_free_bytes = device->free_bytes;
  d.budget_left_bytes = device->budget_bytes -
                        std::min(device->budget_bytes, device->usage_bytes);
  d.available_bytes = std::min(d.dedicated_free_bytes, d.budget_left_bytes);
  d.session_bytes = session;
  d.vision_extra_bytes = vision_extra;
  constexpr auto limit = std::numeric_limits<std::uint64_t>::max();
  if (session > limit - needed || vision_extra > limit - needed - session) {
    d.automatic = true;
    d.needed_bytes = limit;
    return d;
  }
  d.needed_bytes += session + vision_extra;
  d.automatic = d.needed_bytes > d.available_bytes;
  return d;
}

}  // namespace gufo::models::nemochonk
