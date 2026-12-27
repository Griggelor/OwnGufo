// Standalone experiment. Only the ordering, gap test and device-side token
// dependency are under test. The synthetic shortlist replaces the MTP network.
#pragma once

#include <cstddef>
#include <cstdint>
#include <type_traits>

#if defined(__HIP__) || defined(__HIPCC__)
#define MTP83_HD __host__ __device__
#else
#define MTP83_HD
#endif

namespace mtp83 {
struct Job {
  unsigned epoch;
  int token, step, limit, shape, eos, width;
  int second_stop, fail_before;
};

struct Row {
  int input;
  int ids[8];
  float scores[8];
};

struct Packet {
  unsigned epoch;
  int step, count, error;
  Row rows[3];
};

static_assert(std::is_trivially_copyable_v<Packet> && sizeof(Row) == 68);
constexpr size_t bytes(int width) {
  return offsetof(Packet, rows) + width * sizeof(Row);
}

MTP83_HD inline bool valid(const Row &r) {
  for (int j = 0; j < 8; ++j) {
    if (r.ids[j] < 0 || r.ids[j] >= 100000 ||
        !__builtin_isfinite(r.scores[j]) ||
        (j && r.scores[j] > r.scores[j - 1]))
      return false;
  }
  return true;
}

// The G80R2 lower bound for GreedyDraftPick + DraftAcceptance. No device
// exponentiation. The original host planner still chooses ALL verification rows.
MTP83_HD inline int floor_pct(const Row &r, bool later) {
  if (!valid(r))
    return 0;
  const float gap = r.scores[0] - r.scores[1];
  if (gap >= 7)
    return later ? 75 : 82;
  if (r.scores[0] - r.scores[2] < 9)
    return 0;
  if (gap >= 3)
    return later ? 73 : 80;
  return gap >= 1.5F ? (later ? 55 : 64) : (later ? 35 : 45);
}

struct Cursor {
  int token, reach, count, error;

  MTP83_HD bool begin(const Job &j) {
    if (j.fail_before == j.step + count) {
      error = 1;
      return false;
    }
    return true;
  }

  MTP83_HD bool advance(const Job &j, const Row &row) {
    if (row.input != token || !valid(row)) {
      error = 2;
      return false;
    }
    token = row.ids[0];
    ++count;
    if (j.step || count >= j.width || count + 1 >= j.limit ||
        token == 0 || token == j.second_stop)
      return false;
    reach *= floor_pct(row, count > 1);
    return reach >= (count == 1 ? 45 : 4000);
  }
};

// Derive each 32-way shortlist from the actual previous winner. The top
// eight occupy scattered positions, the rest are distractors. Ties use the
// smaller shortlist position, not the numerical token ID (Engine::MtpDraftTop).
struct Entry {
  int id;
  float score;
};

MTP83_HD inline Entry entry(const Job &j, int input, int step, int lane) {
  if (lane % 4 != 1)
    return {90000 - lane, -40.0F - lane};
  const int rank = lane / 4;
  const int kind = j.shape < 3 ? j.shape :
      (11 * j.shape + step * (step + j.shape / 5)) % 5;
  int id = 10 + (41 * input + 137 * step) % 50000 + rank;
  if (j.eos == step && rank == 0)
    id = 0;
  constexpr float second[] = {-12.0F, -0.02F, 0.0F, -1.6F, -3.2F};
  return {id, !rank || kind == 2 ? 0.0F :
              rank == 1 ? second[kind] : -20.0F - rank};
}

MTP83_HD inline int rank_of(const Entry *entries, int lane) {
  int rank = 0;
  for (int i = 0; i < 32; ++i) {
    const float a = entries[i].score, b = entries[lane].score;
    rank += a > b || (a == b && i < lane);
  }
  return rank;
}

inline Packet simulate(const Job &j) {
  Cursor c{j.token, 1, 0, 0};
  Packet p{};
  while (c.begin(j)) {
    auto &r = p.rows[c.count];
    r.input = c.token;
    Entry entries[32];
    for (int i = 0; i < 32; ++i)
      entries[i] = entry(j, c.token, j.step + c.count, i);
    for (int i = 0; i < 32; ++i) {
      int pos = rank_of(entries, i);
      if (pos < 8) {
        r.ids[pos] = entries[i].id;
        r.scores[pos] = entries[i].score;
      }
    }
    if (!c.advance(j, r))
      break;
  }
  p.epoch = j.epoch;
  p.step = j.step;
  p.count = c.count;
  p.error = c.error;
  return p;
}
} // namespace mtp83
#undef MTP83_HD
