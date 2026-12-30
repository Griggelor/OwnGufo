using Call = std::uint64_t (*)(History, unsigned);

template <int version, bool full>
std::uint64_t invoke(History h, unsigned token) {
  if constexpr (!full) {
    if constexpr (version == 0) return r3::Find81<8>(h, token, 3).length != 0;
    if constexpr (version == 1) return wide::Find81<8>(h, token, 3).length != 0;
    return Find81<8>(h, token, 3).length != 0;
  }
  Tokens v;
  if constexpr (version == 0) v = r3::LookupDrafts(h, token, 3, 7);
  if constexpr (version == 1) v = wide::LookupDrafts(h, token, 3, 7);
  if constexpr (version == 2) v = LookupDrafts(h, token, 3, 7);
  std::uint64_t sum = v.size();
  for (auto id : v) sum = 31 * sum + id;
  return sum;
}

void bench() {
  std::mt19937 rng(92);
  const char* names[] = {"miss", "near32", "old16", "dense8", "uniform_gap", "distant32"};
  std::puts("n,input,path,variant,min_us,median_us,max_us");
  for (unsigned n : {8192, 131072, 262144}) {
    for (int mode = 0; mode < 6; ++mode) {
      std::vector<Context> inputs;
      for (int i = 0; i < 8; ++i) {
        Context c(n);
        for (auto& id : c) id = rng() % (mode == 3 ? 8 : 131071);
        if (mode == 0) c.back() = -1;
        if (mode == 1) std::fill_n(c.end() - 64, 64, 7);
        if (mode == 2) std::copy_n(c.end() - 16, 16, c.end() - 4112 - i);
        if (mode == 4) {
          std::fill(c.begin(), c.end(), 7);
          c[n - 2 - i % 6] = 9;
        }
        if (mode == 5) std::copy_n(c.end() - 32, 32, c.begin() + i);
        check(c, 3, 7);
        inputs.push_back(std::move(c));
      }
      for (bool full : {false, true}) {
        Call fn[] = {full ? invoke<0, true> : invoke<0, false>,
                     full ? invoke<1, true> : invoke<1, false>,
                     full ? invoke<2, true> : invoke<2, false>};
        constexpr int repeats = 8;
        std::uint64_t sums[3]{};
        for (int v = 0; v < 3; ++v)
          for (const auto& c : inputs) sums[v] += fn[v](History(c).first(n - 1), c.back());
        assert(sums[1] == sums[2]);
        if (mode == 5 && n > 16384) assert(!sums[0] && sums[1]);
        std::vector<double> samples[3];
        for (int r = 0; r <= 9; ++r) {
          for (int j = 0; j < 3; ++j) {
            int v = (r + j) % 3;
            Call volatile call = fn[v];
            std::uint64_t sum = 0;
            auto start = std::chrono::steady_clock::now();
            for (int k = 0; k < repeats; ++k)
              for (const auto& c : inputs) sum += call(History(c).first(n - 1), c.back());
            auto elapsed = std::chrono::steady_clock::now() - start;
            assert(sum == repeats * sums[v]);
            if (r) samples[v].push_back(std::chrono::duration<double, std::micro>(elapsed).count()
                                        / (repeats * inputs.size()));
          }
        }
        for (int v = 0; v < 3; ++v) {
          auto& s = samples[v];
          std::sort(s.begin(), s.end());
          std::printf("%u,%s,%s,%s,%.4f,%.4f,%.4f\n", n, names[mode], full ? "full" : "probe",
                      v == 0 ? "R3" : v == 1 ? "wide" : "G83", s.front(), s[4], s.back());
        }
      }
    }
  }
}
