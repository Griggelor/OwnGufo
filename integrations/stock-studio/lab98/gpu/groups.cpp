// K02 host prototype. A slot references up to four input rows for one expert.
// The first occurrence owns the list. Repeated occurrences publish count zero.
#include <array>
#include <random>
struct Slots {
  std::uint8_t indices[4]{};
  std::uint8_t count{};
};
static_assert(sizeof(Slots) == 5);
template<int Rows>
void slots(const std::array<int, 40>& ids) {
  constexpr int n = Rows * 10;
  std::array<Slots, n> leaders{};
  std::array<int, 512> owner;
  owner.fill(-1);
  for (int j = 0; j < n; ++j) {
    const int id = ids[j];
    assert(id >= 0 && id < 512);
    if (owner[id] < 0) owner[id] = j;
    Slots& list = leaders[owner[id]];
    assert(list.count < Rows);
    list.indices[list.count++] = static_cast<std::uint8_t>(j);
  }
  std::array<int, n> hits{};
  for (int y = 0; y < n; ++y) {
    // The production short-list scanner uses only lane 0 before its barrier.
    int entry[Rows]{}, count = -1;
    const int m = MoeGroupEntries<Rows>(ids.data(), n, y, entry, &count);
    const auto& list = leaders[y];
    assert(m == count && count == list.count);
    assert(std::equal(entry, entry+m, list.indices));
    for (int j = 0; j < m; ++j) {
      assert(ids[entry[j]] == ids[y]);
      ++hits[entry[j]];
    }
    if (m > 1)
      assert(!std::equal(entry, entry+m, std::make_reverse_iterator(list.indices+m)));
  }
  for (int h : hits) assert(h == 1);
}

void groups() {
  std::mt19937 gen(88);
  for (int rows = 2; rows <= 4; ++rows) {
    for (int i = 0; i < 1003; ++i) {
      std::array<int, 40> ids{};
      std::array<int, 512> pool;
      std::iota(pool.begin(), pool.end(), 0);
      constexpr int pools[] = {10, 14, 24, 512};
      for (int r = 0; r < rows; ++r) {
        if (i == 0) std::iota(pool.begin(), pool.end(), 10*r);
        if (i == 2 && r) std::reverse(pool.begin(), pool.begin()+10);
        if (i >= 3) std::shuffle(pool.begin(), pool.begin()+pools[i%4], gen);
        std::copy_n(pool.begin(), 10, ids.begin()+10*r);
      }
      if (rows == 2) slots<2>(ids);
      if (rows == 3) slots<3>(ids);
      if (rows == 4) slots<4>(ids);
    }
  }
}
