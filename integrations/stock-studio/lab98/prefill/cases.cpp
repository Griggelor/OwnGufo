using namespace gufo::models::nemochonk;
void candidate();
void passes();
int main() {
  using Scratch = Baseline::Scratch;
  for (int i=0; i<3; ++i) {
    void* suspect{};
    {
      Scratch sc(Engine::kMaxBatchRows, 131072, false);
      suspect = sc.lup;
      assert(sc.device_bytes > 0);
    }
    assert(events.empty() && live.size()==std::size_t(i+1));
    assert(live.at(suspect)==200704);
  }
  std::printf("R01 baseline: %zu outstanding device allocations, %zu bytes after 3 reloads\n",
              live.size(), live.size()*200704);
  while (!live.empty()) hipFree(live.begin()->first);
  attempts=0; fail=3;
  try { Scratch sc(16, 131072, false); std::abort(); }
  catch (const std::runtime_error&) {}
  std::printf("R01 fail request 3: %zu outstanding device allocations and %zu event(s)\n", live.size(), events.size());
  assert(live.size()==2 && events.size()==1 && managed==0);
  while (!live.empty()) hipFree(live.begin()->first);
  while (!events.empty()) hipEventDestroy(*events.begin());
  candidate();
  passes();
  flashOffline();
  tiles();
  cancellation();
}

void balanced() {
  assert(live.empty() && events.empty() && !pinned && !managed);
}

void candidate() {
  using Scratch = Engine::Scratch;
  int tested = 0;
  for (bool prefill : {false,true}) {
    for (bool own : {false,true}) {
      attempts=fail=0;
      {
        Scratch sc(16, 131072, prefill, {}, nullptr, own);
        assert(events.size()==1 && pinned==1);
        assert(sc.route_own == (!prefill || own));
        if (!prefill) assert(live.at(sc.lup)==200704);
        if (prefill) assert(live.at(sc.moe_scratch)==hipk::MoeGemmScratchBytes());
      }
      balanced();
      const int total = attempts;
      for (int bad=1; bad<=total; ++bad) {
        attempts=0; fail=bad;
        try { Scratch sc(16, 131072, prefill, {}, nullptr, own); std::abort(); }
        catch (const std::runtime_error&) {}
        balanced();
        ++tested;
      }
    }
  }
  fail=0;
  for (int id=0; id<3; ++id) {
    reject_event=id==0; reject_host=id==1; allow=id!=2;
    try { Scratch sc(16, 131072, true); std::abort(); }
    catch (const std::runtime_error&) {}
    balanced();
  }
  allow=true;
  // Carved row buffers belong to the arena. Score and MoE scratch belong
  // to the narrow allocation. Neither may be freed by the borrower.
  {
    Scratch owner(16,131072,true);
    const auto previous = live;
    const auto ev = events;
    std::vector<void*> external;
    int carve=0, deny=0;
    auto arena = [&](std::size_t bytes) {
      if (++carve==deny) throw std::runtime_error("test arena denial");
      auto p = std::malloc(bytes);
      assert(p);
      external.push_back(p);
      return p;
    };
    {
      Scratch borrower(17,131072,true,arena,&owner,true);
      assert(borrower.moe_scratch==owner.moe_scratch && borrower.score==owner.score);
      assert(events.size()==2 && live==previous);
    }
    const int n = carve;
    for (deny=1; deny<=n; ++deny) {
      carve=0;
      try { Scratch borrower(17,131072,true,arena,&owner,true); std::abort(); }
      catch (const std::runtime_error&) {}
      assert(pinned==1 && events==ev && live==previous);
      ++tested;
    }
    for (auto p:external) std::free(p);
  }
  balanced();
  for (int i=0; i<10; ++i) {
    { Scratch dec(16,131072,false); Scratch prompt(16,131072,true); }
    balanced();
  }
  std::printf("R01 candidate: %d device/arena failures, 3 host/event/policy failures, 10 reloads balanced\n", tested);
}
