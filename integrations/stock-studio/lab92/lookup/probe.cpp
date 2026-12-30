// run.py inserts the production lookup and both decision blocks. Stub only
// the surrounding session, tracing, configuration and feedback.
namespace gufo::hip::strict68 {
bool Enabled() { return true; }
}
struct Engine {
  static constexpr int kDraftDepth = 3, kLookupDepth = 7;
  struct Cost79 {
    static bool Fast81() { return true; }
    bool lookup81 = false;
  };
  Cost79* solo79_;
};
struct Session {
  History h;
  History history() const { return h; }
  int batch_sessions() const { return 1; }
};
struct NanoFeedback73 {
  enum class Source { Mtp, Lookup };
  Source source = Source::Mtp;
  bool expanded = false;
  bool* Expansion() { return &expanded; }
};

std::optional<int> tree(Session s, Engine& e, unsigned current_token, std::size_t pos0) {
  // TREE
  return 1;
}

Tokens draft(Session s, unsigned token, std::size_t current_pos, bool sampled, unsigned room) {
  auto* shared_ = &s;
  auto hist = s.history();
  Tokens hit, prompt_tokens{token};
  NanoFeedback73 feedback73;
  bool guide_ = false, coupled_ = false;
  auto at_most = [=](unsigned n) { return std::min(room, n); };
  // DRAFT
  assert((feedback73.source == NanoFeedback73::Source::Lookup) == !hit.empty());
  return hit;
}

void paths() {
  Context c(25000, -1);
  for (int i = 0; i < 7; ++i) c[100 + i] = c[c.size() - 7 + i] = i;
  c[107] = 7;
  c[99] = c[19999] = -9;  // stop both matches at exactly eight IDs
  std::fill_n(c.begin() + 108, 7, 42);
  assert(r3::LookupDrafts(c, 7, 3, 7).empty());
  for (bool fast : {false, true}) {
    Engine::Cost79 cost;
    Engine engine{fast ? &cost : nullptr};
    assert(tree({c}, engine, 7, c.size() - 1));
    assert(!cost.lookup81);
    assert(!tree({c}, engine, 7, c.size()));
    assert(cost.lookup81 == fast);
    assert(tree({c}, engine, 8, c.size()));
  }
  assert(draft({c}, 7, c.size() - 1, false, 7).empty());
  assert(draft({c}, 7, c.size(), false, 0).empty());
  std::copy_n(c.begin() + 100, 8, c.begin() + 20000);
  std::fill_n(c.begin() + 20008, 7, 99);
  assert(draft({c}, 7, c.size(), false, 7) == Tokens(7, 99));
  c[20004] = -2;
  for (unsigned room = 1; room <= 7; ++room) {
    assert(draft({c}, 7, c.size(), false, room) == Tokens(room, 42));
    assert(draft({c}, 7, c.size(), true, room) == Tokens(std::min(3u, room), 42));
  }
}

// Scan in chronological order over an explicit context including current.
// Compare ranges from their first token and overwrite ties.
struct Match {
  std::size_t len = 0, end = 0, probe = 0;
};
Match reference(History ctx, std::size_t depth) {
  Match m;
  const auto n = ctx.size();
  if (!depth || depth >= n || n - 1 - depth < 8) return m;
  const auto lo = n > 262144 ? n - 262144 : 0;
  for (auto e = lo + 8; e <= n - depth; ++e) {
    if (ctx[e - 1] != ctx.back()) continue;
    for (std::size_t k = 8; k <= 32 && k <= e - lo; ++k) {
      if (!std::equal(ctx.begin() + e - k, ctx.begin() + e, ctx.end() - k)) break;
      m.probe = e;
      if (k >= m.len) m = {k, e, e};
    }
  }
  return m;
}

unsigned cases = 0, far_hits = 0;
void check(History ctx, std::size_t d, std::size_t l) {
  auto hist = ctx.first(ctx.size() - 1);
  auto token = static_cast<unsigned>(ctx.back());
  Match m = reference(ctx, d);
  auto full = Find81<32>(hist, token, d);
  auto probe = Find81<8>(hist, token, d);
  assert(full.length == m.len && full.end == m.end);
  assert(probe.length == (m.len ? 8u : 0u) && probe.end == m.probe);
  for (bool expand : {false, true}) {
    bool flag = true, far = true;
    auto got = LookupDrafts(hist, token, d, l, expand ? &flag : nullptr, &far);
    Tokens expected;
    if (m.len) {
      auto count = std::min(expand || m.len >= 16 ? l : d, ctx.size() - m.end);
      expected.assign(ctx.begin() + m.end, ctx.begin() + m.end + count);
    }
    assert(got == expected);
    if (expand) assert(flag == (m.len < 16 && expected.size() > d));
    assert(far == (!got.empty() && ctx.size() - (m.end - m.len) > 16384));
    if (!expand) far_hits += far;
    bool control = false;
    assert(got == wide::LookupDrafts(hist, token, d, l, expand ? &control : nullptr));
    if (expand) assert(flag == control);
    if (ctx.size() <= 16384)
      assert(got == r3::LookupDrafts(hist, token, d, l, expand ? &control : nullptr));
  }
  ++cases;
}

void cases83() {
  std::mt19937 rng(83);
  for (int alphabet : {1, 2, 8, 131071}) {
    for (int n = 1; n <= 256; ++n) {
      Context c(n);
      for (auto& id : c) id = int(rng() % alphabet) - 5;
      for (unsigned d = 0; d <= 7; ++d)
        for (auto l : {0u, d, 7u}) check(c, d, l);
    }
  }
  for (unsigned n : {16383, 16384, 16385, 65536, 131072, 262143, 262144, 262145, 262177}) {
    Context c(n + 1, -1);
    auto h = History(c).subspan(1);
    for (unsigned k = 1; k <= 33; ++k) c[c.size() - k] = k;
    for (unsigned shift = 0; shift < 33; ++shift) {
      unsigned len = 7 + shift % 27;
      auto p = c.begin() + 1 + shift;
      std::copy_n(c.end() - len, len, p);
      check(h, 3, 7);
      std::copy_n(p, len, c.end() - 100);
      check(h, 3, 7);
      c[c.size() - 100] = -2;
      check(h, 3, 7);
      std::fill_n(c.end() - 100, len, -1);
      std::fill_n(p, len, -1);
    }
    check(h, std::size_t(-1), 7);
    check(h, 1, std::size_t(-1));
    for (unsigned alphabet : {2, 8, 65536}) {
      for (auto& id : c) id = int(rng() % alphabet) - 3;
      for (unsigned d : {1, 3, 7}) check(h, d, 7);
    }
  }
  Context c(262145, -1);
  for (unsigned i = 0; i < 8; ++i) c[i] = c[c.size() - 8 + i] = i;
  check(c, 3, 7);
  assert(!Find81<8>(History(c).first(262144), 7, 3).length);
  std::copy_n(c.end() - 8, 8, c.begin() + 1);
  check(c, 3, 7);
  assert(Find81<8>(History(c).first(262144), 7, 3).end == 9);
  c[4] = -1;
  check(c, 3, 7);
  assert(far_hits > 0);
  std::printf("PASS %u cases, %u beyond16k\n", cases, far_hits);
}

#include "bench.inc"

int main(int argc, char**) {
  paths();
  cases83();
  if (argc > 1) bench();
}
