#pragma once
#include <bit>
#include <chrono>
#include <cstdio>
#include <stdexcept>

inline void require(bool ok) {
  if (!ok)
    throw std::runtime_error("invariant");
}

#include "chain83.hpp"
#include "oracle83.hpp"

namespace mtp83 {
struct Counts {
  int cases = 0, heads = 0, handoffs = 0, transferred = 0;
};

struct Options {
  bool chain = true;
  bool known_stops = true;
  int second_stop = -1;
  int fail_before = -1;
  bool cancel_after = false;
};

// One exclusive scope per tree. No publication of scratch on error, no
// automatic retry. A subsequent call starts with an empty packet and new epoch.
template <class Submit>
Result replay(Engine &e, int scenario, Options opt, unsigned &epoch,
              Submit &submit, Counts &counts) {
  Packet scratch{};
  int used = 0;
  e.extra_stop = opt.second_stop;
  struct Reset {
    Engine &engine;
    ~Reset() { engine.fetch = {}; }
  } reset{e};
  e.fetch = [&](int token, int step) {
    if (used == scratch.count) {
      const bool eligible = opt.chain && !step && opt.known_stops;
      const int width = eligible ? std::min(e.limit - 1, 3) : 1;
      require(++epoch && width >= 1 && e.limit <= 8 && step < e.limit - 1 &&
              token >= 0 && token < 100000 && e.shape >= 0 && e.shape < 100);
      Job j{epoch, token, step, e.limit, e.shape, e.stop, width,
            opt.second_stop, opt.fail_before};
      Packet pending = submit(j);
      if (opt.cancel_after || pending.error)
        throw std::runtime_error("discard");
      require(pending.epoch == j.epoch && pending.step == step &&
              pending.count >= 1 && pending.count <= width);
      int next = token;
      for (int i = 0; i < pending.count; ++i) {
        const Row &r = pending.rows[i];
        require(r.input == next && valid(r));
        next = r.ids[0];
        require(i + 1 == pending.count || !e.is_stop(next));
      }
      scratch = pending;
      used = 0;
      ++counts.handoffs;
      counts.transferred += static_cast<int>(bytes(width));
    }
    const Row &r = scratch.rows[used++];
    require(scratch.step + used - 1 == step && r.input == token);
    Top result{};
    result.input = token;
    std::copy_n(r.ids, 8, result.ids.begin());
    std::copy_n(r.scores, 8, result.logits.begin());
    e.slots.at(step) = result;
    return result;
  };
  auto result = execute(e, scenario);
  require(used == scratch.count);
  ++counts.cases;
  counts.heads += e.calls;
  return result;
}

// The original scalar head and untouched Gufo planner compute the golden
// result. Compare every input, ordered token ID and float bit, including
// unaccepted proposals. Check rows/positions/acceptance even if output agrees.
template <class Submit>
void trial(int shape, int limit, int stop, int scenario, Options opt,
           unsigned &epoch, Submit &submit, Counts &counts) {
  Engine base(shape, limit, stop, 1, false), candidate(shape, limit, stop, 2, false);
  base.extra_stop = opt.second_stop;
  const auto expected = execute(base, scenario);
  const auto before = counts.handoffs;
  require(replay(candidate, scenario, opt, epoch, submit, counts) == expected);
  for (int i = 0, input = 42; i < base.calls; ++i) {
    auto t = base.head(input, i);
    const auto &r = candidate.slots[i];
    require(t.input == r.input && t.ids == r.ids);
    for (int k = 0; k < 8; ++k)
      require(std::bit_cast<unsigned>(t.logits[k]) == std::bit_cast<unsigned>(r.logits[k]));
    input = t.ids[0];
  }
  if (!opt.chain || !opt.known_stops)
    require(counts.handoffs - before == base.calls);
}

template <class Submit>
Counts matrix(Submit &submit, unsigned &epoch, bool chain, int shapes, int scenarios) {
  Counts counts{};
  for (int shape = 0; shape < shapes; ++shape)
    for (int limit = 1; limit <= 8; ++limit)
      for (int stop = -1; stop < 7; ++stop)
        for (int scenario = 0; scenario < scenarios; ++scenario)
          trial(shape, limit, stop, scenario, Options{chain}, epoch, submit, counts);
  return counts;
}

struct Report {
  Counts single, chained;
  int errors = 0, fallbacks = 0;
};

template <class Submit>
void edge_cases(Submit &submit, unsigned &epoch, Report &report) {
  Counts aux{};
  int next = 42;
  for (int i = 0; i < 3; ++i) {
    next = Engine(0, 8, -1, 1, false).head(next, i).ids[0];
    for (bool known : {true, false}) {
      auto before = aux;
      trial(0, 8, -1, 4, Options{true, known, next}, epoch, submit, aux);
      require(aux.heads - before.heads == i + 1);
      require(aux.handoffs - before.handoffs == (known ? 1 : i + 1));
      report.fallbacks += !known;
    }
  }
  for (int fault = 0; fault < 10; ++fault) {
    Engine aborted(0, 8, -1, 2, false);
    Options opt{};
    if (fault < 3)
      opt.fail_before = fault;
    opt.cancel_after = fault == 3;
    auto inject = [&](Job j) {
      Packet p = submit(j);
      if (fault == 4) --p.epoch;
      if (fault == 5) p.step++;
      if (fault == 6) p.rows[1].input++;
      if (fault == 7) p.count = 4;
      if (fault == 8) p.rows[1].scores[3] = std::numeric_limits<float>::quiet_NaN();
      if (fault == 9) p.rows[0].ids[0] = 0;
      return p;
    };
    bool caught = false;
    try {
      replay(aborted, 4, opt, epoch, inject, aux);
    } catch (const std::runtime_error &ex) {
      // A real backend failure is never accepted as an injected failure.
      caught = std::string_view(ex.what()) == (fault < 4 ? "discard" : "invariant");
    }
    require(caught && aborted.verified.empty() && aborted.accepted == -1 && !aborted.calls &&
            !aborted.fetch);
    ++report.errors;
    trial(0, 8, -1, 4, {}, epoch, submit, aux);
  }
}

inline void boundaries() {
  Row r{};
  for (int i = 0; i < 8; ++i)
    r.ids[i] = 42 + i;
  for (float a : {0.F, 1.5F, 3.F, 7.F, 9.F, 1000.F})
    for (float b : {0.F, 1.5F, 3.F, 7.F, 9.F, 1000.F})
      for (float dir : {-1e9F, 1e9F})
        for (float x : {a, std::nextafter(a, dir)})
          for (float y : {b, std::nextafter(b, dir)}) {
            if (x < 0 || y < x)
              continue;
            std::fill_n(r.scores, 8, -y);
            r.scores[0] = 0;
            r.scores[1] = -x;
            auto p = GreedyDraftPick(r.ids, r.scores, 8);
            for (bool later : {false, true})
              require(DraftAcceptance(p.p_best, p.p_alt, later) >=
                      floor_pct(r, later) * 0.01F);
          }
  for (int i = 0; i < 8; ++i) {
    Row bad = r;
    bad.ids[i] = -1;
    require(!valid(bad));
    bad = r;
    bad.scores[i] = std::numeric_limits<float>::infinity();
    require(!valid(bad));
  }
  Entry ties[32];
  for (int i = 0; i < 32; ++i)
    ties[i] = {32 - i, i % 2 ? -0.0F : 0.0F};
  for (int i = 0; i < 32; ++i)
    require(rank_of(ties, i) == i);
}

inline Report qualify_host() {
  unsigned epoch = 0;
  Report r;
  boundaries();
  edge_cases(simulate, epoch, r);
  r.single = matrix(simulate, epoch, false, 100, 5);
  r.chained = matrix(simulate, epoch, true, 100, 5);
  require(r.single.cases == 32000 && r.chained.cases == 32000 &&
          r.single.heads == 51790 && r.single.handoffs == 51790 &&
          r.chained.heads == 51790 && r.chained.handoffs == 30040);
  return r;
}

inline void start_json(const Report &r, const char *backend) {
  std::printf("{\"schema\":\"mtp83.v1\",\"ok\":true,\"backend\":\"%s\","
              "\"cases\":%d,\"heads\":%d,\"single\":%d,\"chained\":%d,"
              "\"extra\":0,\"errors_checked\":%d,\"fallbacks\":%d,",
              backend, r.single.cases, r.single.heads, r.single.handoffs,
              r.chained.handoffs, r.errors, r.fallbacks);
}

inline int fail(const char *phase) {
  std::printf("{\"schema\":\"mtp83.v1\",\"ok\":false,\"phase\":\"%s\"}\n", phase);
  return 1;
}

inline int host_test() {
  try {
    auto r = qualify_host();
    start_json(r, "host");
    std::puts("\"runs\":[]}");
    return 0;
  } catch (...) {
    return fail("host");
  }
}
} // namespace mtp83
