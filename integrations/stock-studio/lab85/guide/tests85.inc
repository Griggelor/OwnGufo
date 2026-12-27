void order85() {
  std::mt19937 rng(115185);
  const auto blocked = state(5, 60000);
  int cases = 0;
  for (int n : {3, 15, 16, 17, 191, 192, 193, 194, 255, 511, 1023, 1024}) {
    for (int trial = 0; trial < 96; ++trial) {
      Row row{};
      row.count = n;
      row.max = -INFINITY;
      for (int i = 0; i < n; ++i) {
        auto bits = std::uint32_t(rng());
        if ((bits & 0x7f800000u) == 0x7f800000u) bits ^= 0x00800000u;
        float v = std::bit_cast<float>(bits);
        const auto id = std::int32_t(rng() % 60000);
        switch (trial % 8) {
          case 0: v = i % 2 ? -0.F : 0.F; break;
          case 1: v = float(int(rng() % 17) - 8); break;
          case 2: v = std::bit_cast<float>(std::uint32_t(i + 1)); break;
          case 3: v = -float(i); break;
          case 4: v = 1.F; break;
          case 5: v = float(i); break;
        }
        row.ids[i] = trial % 8 == 4 ? 12 : id;
        row.values[i] = v;
        row.max = std::max(row.max, v);
      }
      for (int fault : {0, 3, n / 2, n}) {
        const auto a = pick(PickNear, row, blocked, fault);
        const auto b = pick(PickNear85, row, blocked, fault);
        assert(a == b && !b.id && b.failure == bool(fault));
        assert(b.queries == std::size_t(fault ? fault : n));
        ++cases;
      }
    }
  }
  std::printf("order cases=%d\n", cases);
}
