// Keep the narrow operator's cost separate from GPU/model time. Timings
// include the real SamplerState::AllowsToken and an artificial vocabulary.
void bench() {
  using Clock = std::chrono::steady_clock;
  std::mt19937 rng(115184);
  constexpr int sets = 32;
  std::vector<Row> rows(sets);
  for (int n : {1, 4, 8, 32, 128, 1024}) {
    for (auto& r : rows) {
      r.max = 1;
      r.count = n;
      for (int i=0; i<n; ++i) {
        r.ids[i] = i+1;
        r.values[i] = 1.0F-static_cast<float>(i)/n;
      }
      for (int i=1; i<n; ++i) {
        int j = static_cast<int>(rng()%(i+1));
        std::swap(r.ids[i],r.ids[j]);
        std::swap(r.values[i],r.values[j]);
      }
    }
    for (int mode : {0, 1, 2, 3}) {
      auto s = state(mode ? 5 : 0, mode==2 ? 2 : mode==3 ? 65000 : 0);
      s.Accept(42);
      const Guided rule = *NemoChonkGuided(s, Config::kVocab);
      const int reps = std::max(2, 1024/n);
      const auto run = [&](Picker fn) {
        Stats stats{};
        unsigned long long sum=0;
        const auto start = Clock::now();
        for (int j=0; j<reps; ++j)
          for (const auto& r : rows)
            sum += fn(rule, r, -2.F, 130000+j, s, stats).value_or(0);
        const auto ns = std::chrono::duration<double, std::nano>(Clock::now()-start).count();
        const int expected = mode == 3 || (mode == 2 && n == 1) ? 0 : mode==2 ? 2 : 1;
        assert(sum == static_cast<unsigned long long>(expected*sets*reps));
        assert(stats.queries == static_cast<size_t>(sets*reps*(expected ? expected : n)));
        return ns / (sets*reps);
      };
      run(PickNear); run(PickNear84);
      std::vector<double> times[2];
      for (int round=0; round<4; ++round)
        for (int b : {0,1,1,0})
          times[b].push_back(run(b ? PickNear84 : PickNear));
      std::printf("bench n=%d mode=%d calls=%d",n,mode,reps*sets);
      for (auto& values : times) {
        std::sort(values.begin(),values.end());
        std::printf(" %.2f/%.2f/%.2f",values[0],(values[3]+values[4])/2,values[7]);
      }
      std::puts("");
    }
  }
}
