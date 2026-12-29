// Frozen per engine process. A missing or malformed Studio plan cannot
// discount admission. All original per-allocation checks remain in force.
namespace gufo::hip::strict82 {
using strict68::Bytes;
struct Plan {
  Bytes cap;
  bool active;
  Bytes Admission() const { return cap < (1ull << 30) ? (1ull << 30) : cap; }
  Bytes WithMargin(Bytes bytes) const {
    constexpr Bytes margin = 512ull << 20;
    if (!active) return bytes;
    return bytes > UINT64_MAX - margin ? UINT64_MAX : bytes + margin;
  }
};

inline Plan Parse(const char* raw) {
  constexpr Plan full{2ull << 30, false};
  if (!raw || !*raw) return full;
  Bytes mib = 0;
  const std::string_view value(raw);
  if (value.size() > 4) return full;
  for (const char digit : value) {
    if (digit < '0' || digit > '9') return full;
    mib = 10 * mib + static_cast<Bytes>(digit - '0');
  }
  if (mib > 2048) return full;
  return {mib << 20, true};
}

inline const Plan& Current() {
  static const Plan plan = Parse(strict68::Enabled() ?
      std::getenv("OWNGUFO_NANO_CACHE82") : nullptr);
  return plan;
}
}  // namespace gufo::hip::strict82
