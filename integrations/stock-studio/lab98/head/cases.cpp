// The injected G94 host double needs a compact Distribution for the G88 observer.
namespace gufo::sampling {
SamplingDistribution SamplerState::Distribution(std::span<const float> logits,
                                                 std::span<const TokenId> ids) const {
  SamplerState local(config_);
  for (TokenId i=0; i<ids.size(); ++i)
    for (auto entry : penalties())
      if (entry.token == ids[i] && entry.generated_count) local.Accept(i);
  return local.Distribution(logits);
}
TokenId SamplingDistribution::best_token() const {
  return std::max_element(entries().begin(),entries().end(),
      [](auto a,auto b){return a.value<b.value;})->token;
}
}
static void observe(NemoChonkTargetExecutor& x) {
  auto& m=x.shared.cost.mtp88;
  m=std::make_unique<Mtp88>(Mtp88::Observe,true,1,"budget");
  m->calls=1;
  auto& row=m->rows[0];
  row.valid=true;
  row.q[0]=1;
  row.logits.fill(-20);
  row.logits[0]=0;
  for (std::size_t j=0; j<32; ++j) row.ids[j]=static_cast<TokenId>(31-j);
}
static void verify() {
  using namespace sampling;
  SamplingConfig cfg;
  cfg.temperature=1;
  cfg.min_p=.01F;
  cfg.presence_penalty=1;
  const auto rule=ListRule83(cfg).value();
  unsigned decisions=0, corrections=0, bonus=0;
  for (int i=0; i<128; ++i) {
    NemoChonkTargetExecutor compact;
    ISpeculativeTargetExecutor full;
    compact.filtered_=rule;
    std::vector<float> logits(1030,-100);
    // Token 1 can only enter after the raw winner incurs the presence penalty.
    logits[1]=-5.55F;
    logits[17]=0;
    logits[31]=-1.5F;
    if (i%4==1) std::fill_n(logits.begin(),1025,0.F);
    if (i%4==2) logits[1]=std::nextafter(float(std::log(.01)-1),0.F);
    compact.logits=full.logits=logits;
    if (i%4!=3) compact.listed_.push_back(collect(logits,rule));
    observe(compact);
    SamplerState a(cfg), b(cfg);
    a.RestoreDrawState({std::uint64_t(888+i),{}});
    b.RestoreDrawState(a.SaveDrawState());
    a.Accept(17); b.Accept(17);
    auto t=compact.ListedDistribution(0,b);
    bool listed=i%4==0 || i%4==2;
    assert(bool(t)==listed);
    if (t) {
      auto dense = a.Distribution(logits);
      for (TokenId id=0; id<logits.size(); ++id)
        assert(dense.probability(id)==t->probability(id));
      assert(t->probability(1)>0);
    }
    const TokenId ids[]{17, 100, 31};
    const float q[]{.5F, .25F, .25F};
    const auto j=i%3;
    auto u=full.VerifySampledToken(0,ids[j],ids,q,q[j],a);
    auto v=compact.VerifySampledToken(0,ids[j],ids,q,q[j],b);
    ++decisions;
    corrections+=!v.accepted;
    assert(u.accepted==v.accepted && u.token==v.token && a.SaveDrawState().rng==b.SaveDrawState().rng);
    const auto& row=compact.shared.cost.mtp88->rows[0];
    assert((std::string_view(row.target)=="paired")==listed);
    assert((std::string_view(row.target)=="full")==!listed);
    assert(compact.reads==unsigned(!listed));
    assert(full.SampleVerificationLogits(0,a)==compact.SampleVerificationLogits(0,b));
    ++bonus;
    assert(compact.reads==2*unsigned(!listed) && a.SaveDrawState().rng==b.SaveDrawState().rng);
    b.RestoreDrawState({0, 3});
    assert(!compact.ListedDistribution(0,b));
  }
  assert(corrections>0 && corrections<decisions);
  for (int i=0; i<4; ++i) {
    auto c=cfg;
    if (!i) c.logprobs=1;
    if (i==1) c.constraint=std::make_shared<TokenConstraint>();
    if (i==2) c.reasoning_budget=std::make_shared<ReasoningBudget>();
    if (i==3) c.min_p=0;
    assert(!ListRule83(c));
  }
  hipk::NearRow raw{};
  raw.count=2;
  raw.ids[0]=8; raw.ids[1]=7;
  assert(MakeListedRow(raw,true).winner86==7);
  for (int i=0;i<5;++i) {
    auto bad=raw;
    if (i==0) bad.ids[0]=7;
    if (i==1) bad.values[1]=NAN;
    if (i==2) bad.max=1;
    if (i==3) bad.count=hipk::kNearCap+1;
    if (i==4) bad.ids[1]=-1;
    assert(!MakeListedRow(bad,true).whole);
  }
  std::printf("G88 verification: %u decisions, %u residuals, %u bonus checks\n",
              decisions,corrections,bonus);
}
