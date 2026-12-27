// Keep the narrow operator's cost separate from GPU/model time. Timings
// include the real SamplerState::AllowsToken and an artificial vocabulary.
void bench() {
  using Clock = std::chrono::steady_clock;
  std::mt19937 rng(115184);
  constexpr int sets = 32;
  std::vector<Row> rows(sets);
  for (int shape : {0, 1, 2, 3})
  for (int n : {8, 32, 128, 192, 256, 512, 1024}) {
    if (shape && n != 1024) continue;
    for (auto& r : rows) {
      r.max = 1;
      r.count = n;
      for (int i=0; i<n; ++i) {
        r.ids[i] = i+1;
        r.values[i] = 1.0F-static_cast<float>(i)/n;
      }
      if (shape == 1) continue; // already ordered
      if (shape == 2) std::fill_n(r.values, n, 1.F);
      if (shape == 3)
        for (int i=0; i<n; ++i) r.values[i] = 1.F - 2.F*static_cast<float>(i)/n;
      for (int i=1; i<n; ++i) {
        int j = static_cast<int>(rng()%(i+1));
        std::swap(r.ids[i],r.ids[j]);
        std::swap(r.values[i],r.values[j]);
      }
    }
    for (int mode : {1, 2, 4, 3}) {
      if (shape && mode != 3) continue;
      const int middle = n/2 + int((n/2)%7 == 3);
      auto s = state(5, mode==2 ? 2 : mode==3 ? 65000 : mode==4 ? middle : 0);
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
        const int expected = mode==3 ? 0 : mode==2 ? 2 : mode==4 ? middle : 1;
        assert(sum == static_cast<unsigned long long>(expected*sets*reps));
        assert(stats.queries == static_cast<size_t>(sets*reps*(expected ? expected : n)));
        return ns / (sets*reps);
      };
      const Picker pickers[] = {PickNear, PickNear84, PickNear85};
      for (auto fn : pickers) run(fn);
      std::vector<double> times[3];
      for (int round=0; round<6; ++round)
        for (int slot : {0,1,2,2,1,0}) {
          const int b = (slot+round)%3;
          times[b].push_back(run(pickers[b]));
        }
      std::printf("bench shape=%d n=%d mode=%d calls=%d",shape,n,mode,reps*sets);
      for (auto& values : times) {
        std::sort(values.begin(),values.end());
        std::printf(" %.2f/%.2f/%.2f",values[0],(values[5]+values[6])/2,values[11]);
      }
      std::puts("");
    }
  }
}
