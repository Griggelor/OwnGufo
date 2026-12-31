struct Session {
  std::array<std::int32_t,2> hist{41, 5};
  std::span<const std::int32_t> history() const { return hist; }
  Session& session() { return *this; }
};
struct Engine {
  static constexpr int kMaxVerifyRows=8, kLookupDepth=7, kMaxVerifyBatch=16;
  static constexpr int kMaxBatchRows=16, kMaxDraftTop=64;
  struct DraftPick {};
  struct Cost79 {
    bool trace = true;
    std::unique_ptr<Mtp88> mtp88;
    const char* cause87 = "planner";
    const char* boundary88 = "budget";
    int calls87 = 0, p87 = 0, offered87 = 0, chosen87 = 0;
    static bool Retain87(float) { return false; }
  } cost;
  Cost79* solo79_ = &cost;
  enum Pattern { High, Low, Extra, Invalid, Medium } pattern = High;
  void MtpDraftLanes(auto&, auto&, int d, auto&, DraftPick*, std::int32_t* ids, float* vals) {
    assert(d >= 0 && d < 7 && d == cost.calls87);
    for (int i=0; i<32; ++i) {
      ids[i] = 41-i;  // global IDs opposite to ranks
      vals[i] = i == 0 ? 0 : -20;
    }
    if (pattern == Invalid) ids[1] = -1;
    if (pattern == Low || (pattern == Extra && d)) {
      // Three candidates in ratio 2:2:1: below Worth, later R*p in the trial band.
      vals[2] = -0.693147F; vals[1] = 0;
    }
    if (pattern == Medium && !d) vals[1] = -0.5F;
  }
  auto VocabSize() const { return std::size_t{64}; }
  std::size_t batch_sessions() const { return 1; }
  bool IsStop(sampling::TokenId) const { return false; }
  Engine& engine() { return *this; }
  Engine& tokenizer() { return *this; }
};
struct NemoChonkMtpDraftBackend : speculative::IDraftBackend {
  static constexpr std::size_t kSampledCandidates = 32;
  Engine* shared_;
  Session slot;
  Session* slot_ = &slot;
  struct Guide {
    int rule;
    struct State { void Accept(sampling::TokenId) {} } state;
  };
  Guide* guide_ = nullptr;
  int* coupled_ = nullptr;
  struct Feedback { struct Lookup { struct Step { bool ran_mtp; } step; } lookup87; } feedback73{};
  explicit NemoChonkMtpDraftBackend(Engine* e) : shared_(e) {}
  int Begin(auto&, auto, std::uint32_t limit, int, bool, auto&) { return int(limit); }
  std::vector<speculative::DraftProposal> ProposeBatch(
      std::span<const speculative::DraftProposalRequest>) override;
};
CoupledDraft GuidedDraftPick(auto...) { throw std::logic_error("unused"); }
CoupledDraft CoupledDraftPick(auto...) { throw std::logic_error("unused"); }
