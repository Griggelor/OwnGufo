// Device boundaries for the original GuidedSelect. The first Near row
// represents screened logits, the second is queried after FullLogits.
namespace select85 {
struct Session {
  bool screened{};
  int position() const { return 130000; }
  bool logits_screened() const { return screened; }
  float logits_margin() const { return 0.F; }
  const float* logits() const { return nullptr; }
};
struct Engine {
  int full = 0;
  int stream() const { return 0; }
  void FullLogits(Session&) { ++full; }
};
struct CoupledPicker : ::CoupledPicker {
  std::vector<float> windows;
  std::vector<float> host;
  int transfers = 0;
  const Row* Near(int, const float*, int count, unsigned vocab, float window) {
    assert(count == 1 && vocab == Config::kVocab);
    windows.push_back(window);
    return input + (window == kWholeWindow ? 1 : 0);
  }
  std::span<const float> HostRow(int, const float*, unsigned vocab) {
    assert(vocab == host.size());
    ++transfers;
    return host;
  }
};

// @select

struct Result {
  std::optional<int> token;
  std::vector<unsigned> calls;
  std::vector<float> windows;
  std::size_t rows{}, queries{}, unproven{}, host_rows{};
  int full{}, transfers{}, error{};
  bool cached{};
  bool operator==(const Result&) const = default;
};

Result run(decltype(&GuidedSelect) select, int n, int route, int fault, bool cached) {
  Engine engine;
  Session session{route == 4};
  std::array<Row, 2> rows{};
  CoupledPicker picker;
  picker.input = rows.data();
  picker.host.assign(Config::kVocab, -INFINITY);
  // 59999 % 7 != 3. Its score controls which window first contains it.
  constexpr unsigned target = 59999;
  auto s = state(route == 5 ? 0 : 5, route == 6 ? 60000 : target);
  s.Accept(route == 5 ? 34 : 42);
  if (cached) (void)s.NeedsConstraintMask();
  const auto rule = NemoChonkGuided(s, Config::kVocab).value();
  for (int i = 0; i < n; ++i) {
    const auto value = -float(i) / n;
    picker.host[i] = value;
    for (auto& row : rows) {
      const auto j = (i * (n - 1) + 71) % n;
      row.ids[j] = i;
      row.values[j] = value;
      ++row.count;
    }
  }
  const float value = route == 0 ? -1.F : route == 1 ? -5.F : -30.F;
  picker.host[target] = value;
  for (int index = 0; index != 2; ++index) {
    auto& row = rows[index];
    if (route <= index) {
      if (n < hipk::kNearCap) {
        row.ids[n] = target;
        row.values[n] = value;
      }
      ++row.count;
    }
  }
  Result out;
  sampling::Trace trace{{}, fault};
  sampling::trace84 = &trace;
  try {
    out.token = select(engine, session, picker, rule, s);
  } catch (sampling::QueryError&) {
    out.error = 1;
  } catch (sampling::NonfiniteLogits&) {
    out.error = 2;
  }
  sampling::trace84 = nullptr;
  out.calls = std::move(trace.calls);
  out.windows = picker.windows;
  out.full = engine.full;
  out.transfers = picker.transfers;
  out.rows = picker.stats.rows;
  out.queries = picker.stats.queries;
  out.unproven = picker.stats.unproven;
  out.host_rows = picker.stats.host_rows;
  out.cached = bool(s.constraint_mask_);
  assert(out.host_rows == std::size_t(out.transfers));
  if (route != 5) {
    assert(out.cached == (cached || bool(out.transfers)));
    if (out.cached) {
      assert(s.constraint_restricts_ && s.constraint_mask_->size() == Config::kVocab);
      assert(s.constraint_mask_->at(target) == unsigned(route != 6));
    }
    assert(s.constraint_state_ == 1);
    if (out.token) {
      s.Accept(*out.token);
      assert(!s.constraint_mask_ && s.constraint_state_ == 2);
    }
  }
  return out;
}

void cases() {
  int count = 0, faults = 0, hosts = 0;
  for (int n : {3, 191, 192, 193, 511, 1023, 1024})
    for (int route : {0, 1, 2, 4, 5, 6})
      for (bool cached : {false, true})
        for (int fault : {0, 3, n, n + 1, 2 * n, 2 * n + 1, 3 * n + 1}) {
          const auto a = run(GuidedSelect, n, route, fault, cached);
          const auto b = run(GuidedSelect85, n, route, fault, cached);
          assert(a == b);
          if (!fault) {
            if (route == 5) {
              assert(b.token == 35 && b.calls.empty() && !b.rows && !b.full);
            } else {
              assert(route == 6 ? b.error == 2 : b.token == 59999);
              const bool overflow = n == hipk::kNearCap;
              const bool full = route != 0 || overflow;
              const bool host = route >= 2 || overflow;
              assert(b.rows == 1 && b.full == full && b.transfers == host);
              assert(b.unproven == (full && route != 4));
              assert(b.windows.size() == std::size_t(1 + full - (route == 4)));
              assert(b.calls.size() == b.queries + (host ? n + 1 : 0));
            }
          }
          ++count;
          faults += b.error == 1;
          hosts += b.transfers;
        }
  assert(faults && hosts);
  std::printf("select cases=%d faults=%d hosts=%d\n", count, faults, hosts);
}
}
