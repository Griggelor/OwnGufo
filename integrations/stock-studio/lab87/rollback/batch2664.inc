// Pin the public signature separately from the behavioral tests.
using VerifySignature = void (Engine::*)(std::span<Session* const>,
    std::span<const std::span<const std::int32_t>>, float*, std::optional<float>,
    std::span<bool>);
static_assert(std::is_same_v<decltype(&Engine::VerifyBatch), VerifySignature>);
void failed_lanes(Engine& e) {
  Tokens aa=sequence(21,8), bb=sequence(41,8);
  std::span<const std::int32_t> parts[] = {aa,bb};
  // Every row in turn, then a late prediction failure on each side.
  for (int fault=0; fault<18; ++fault) {
    Session a,b;
    Session* sessions[] = {&a,&b};
    bool flags[] = {true,true};
    if (fault<16) {
      a.lora_ = std::make_unique<hip::DeviceLoraPlan>();
      b.lora_ = std::make_unique<hip::DeviceLoraPlan>();
      e.injected.assign(16,0);
      e.injected[fault] = 1;
    }
    const int failed = fault<16 ? fault/8 : fault-16;
    Session& bad = *sessions[failed];
    Session& good = *sessions[1-failed];
    e.VerifyBatch(sessions,parts,nullptr,{},flags);
    e.injected.clear();
    require(flags[failed]==(fault<16) && !flags[1-failed], "lane failure flags");
    seed(e,0,aa);
    seed(e,8,bb);
    if (fault>=16) e.RejectVerification(bad);
    reject([&]{e.RejectVerification(bad);},"nemochonk: rejected lane was not pending");
    reject([&]{e.Accept(bad,1);},"nemochonk: Accept without its Verify");
    require(!bad.pending_.replay.n && bad.pos_==0, "failed lane committed");
    e.Accept(good,8);
    require(good.history_==(failed ? aa : bb), "surviving history");
    e.Verify(good,Tokens{99},nullptr);
    State state[2];
    compare(good.seen,failed ? aa : bb,1,state);
    e.Accept(good,1);
    require(good.pos_==9 && good.history_.back()==99, "surviving next step");
    // Discard the failed session even though its speculative history remains.
  }
  Session a,b;
  Session* sessions[] = {&a,&b};
  bool short_buffer[] = {false};
  reject([&]{e.VerifyBatch(sessions,parts,nullptr,{},short_buffer);},
         "nemochonk: LoRA failure lane count");
  a.lora_ = std::make_unique<hip::DeviceLoraPlan>();
  b.lora_ = std::make_unique<hip::DeviceLoraPlan>();
  e.injected.assign(16,1);
  reject([&]{e.VerifyBatch(sessions,parts,nullptr);},"unreported nonfinite");
  e.injected.clear();
  require(e.verify_lanes_.empty() && !e.scratch.log, "unreported failure pending");
}
