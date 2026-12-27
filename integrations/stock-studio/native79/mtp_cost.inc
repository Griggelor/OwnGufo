  // Scoped to one serialized DecodeStep. All intervals are host wall time.
  // Never poll, add device events or retain pointers to a finished request.
  struct Cost79 {
    using Clock = std::chrono::steady_clock;
    bool trace = false;
    int passes = 0, rows = 0, mode = 0, depth = 0, direct = 0, inline_ids = 0;
    Clock::time_point draft_start{}, wait_start{}, verify_start{};
    Clock::duration draft{}, wait{}, verify{};

    void BeginDraft() { draft_start = Clock::now(); }
    void BeginWait() { wait_start = Clock::now(); }
    void EndDraft() {
      const auto now = Clock::now();
      ++depth;
      draft += now - draft_start;
      wait += now - wait_start;
    }
    void BeginVerify(int n, int branch) {
      ++passes;
      rows = n;
      mode = branch;
      verify_start = Clock::now();
    }
    void Settled() {
      if (trace && passes == 1) verify = Clock::now() - verify_start;
    }
    static long long Us(Clock::duration d) {
      return std::chrono::duration_cast<std::chrono::microseconds>(d).count();
    }
    void Report(const char* label, std::size_t proposed, std::size_t accepted,
                long long round_us) const {
      if (!trace || passes != 1) return;
      std::fprintf(stderr,
                   "event=nano_cost79 source=%s proposed=%zu accepted=%zu rows=%d depth=%d "
                   "draft_us=%lld wait_us=%lld verify_us=%lld round_us=%lld "
                   "mode=%d direct=%d inline_ids=%d\n",
                   label, proposed, accepted, rows, depth, Us(draft), Us(wait),
                   Us(verify), round_us, mode, direct, inline_ids);
    }
  };
  Cost79* solo79_ = nullptr;
  struct Solo79 {
    Cost79*& slot;
    Cost79* saved;
    Solo79(Engine& engine, Cost79* cost) : slot(engine.solo79_), saved(slot) {
      slot = cost;
    }
    Solo79(const Solo79&) = delete;
    Solo79& operator=(const Solo79&) = delete;
    ~Solo79() { slot = saved; }
  };
