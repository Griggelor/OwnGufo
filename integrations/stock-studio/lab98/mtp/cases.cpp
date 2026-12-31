void run(Engine::Pattern pattern, unsigned limit, unsigned accept, bool profile,
         bool eos=false, bool full=false, bool context=false) {
  Engine engine;
  engine.pattern = pattern;
  engine.cost.trace = profile;
  if (context) engine.cost.boundary88 = "context";
  NemoChonkMtpDraftBackend draft(&engine);
  sampling::SamplerState sampler;
  std::uint64_t rng = 0;
  speculative::DraftProposalRequest req{&draft,{5},2,limit,1,&rng,&sampler};
  const auto p = draft.ProposeBatch({&req,1}).at(0);
  assert(p.tokens.size()==rng && p.single_pass && p.tokens.size()<=limit);
  assert(p.candidate_ids.size()==32*rng && p.candidate_probabilities.size()==32*rng);
  auto& cost = engine.cost;
  std::printf("%d %zu %llu", cost.calls87, p.tokens.size(), static_cast<unsigned long long>(rng));
  for (std::size_t i=0; i<p.tokens.size(); ++i) {
    const auto id = p.tokens[i];
    assert(id>=10 && id<=41 && p.candidate_ids[32*i+41-id]==id);
    assert(p.candidate_probabilities[32*i+41-id]>0);
    std::printf(" %u",id);
  }
  std::printf("\n");
  if (!cost.mtp88) return;
  auto& probe = *cost.mtp88;
  const auto n = p.tokens.size();
  const auto a = std::min<std::size_t>(n,accept);
  assert(cost.calls87==probe.calls && int(n)==probe.draws);
  const Target target{{{{41,.25},{40,.5},{42,.25}}}};
  for (std::size_t d=0; d<=a; ++d) {
    probe.TargetRow(d,full ? nullptr : &target,sampler);
    if (d<a) sampler.history.push_back({p.tokens[d],1});
  }
  assert(rng==n);
  probe.Report(n,a,a+1,eos);
}
void boundaries() {
  sampling::SamplerState s;
  std::array<std::int32_t,32> ids;
  std::iota(ids.begin(),ids.end(),5);
  std::array<float,32> vals{};
  vals.fill(-20);
  vals[0] = 0;
  vals[1] = -.5;
  SampledDraftRow q(vals.data(),1,&s.config());
  for (float x : {0.19999F,0.2F,0.20001F}) {
    Mtp88 m(Mtp88::Worth,true,2,"budget");
    assert(m.Next(true));
    assert(!m.Offer(&q,ids.data(),vals.data(),1,true,false,s,{},false));
    m.Draw(5,1);
    assert(m.Next(true));
    assert(m.Offer(&q,ids.data(),vals.data(),x,false,false,s,{},false)==(x>0.2F));
  }
  for (int fault=0; fault<6; ++fault) {
    Mtp88 m(Mtp88::Observe,true,1,"budget");
    s.c.presence_penalty = fault==4 ? 0 : 1;
    s.history = {{5,1}};
    auto t = q;
    auto keys = ids;
    if (fault==1) keys[2]=keys[0];
    if (fault==2) t.p[0]+=0.01;
    Target p{{{{5,.1},{6,.8},{60,.1}}}};
    if (fault==3) p.distribution.probabilities[0].value=0;
    assert(m.Next(true));
    assert(!m.Offer(&t,keys.data(),vals.data(),.25F,false,false,s,{},false));
    m.TargetRow(0,&p,s);
    const auto& row=m.rows[0];
    if (fault>=1 && fault<=3) assert(row.overlap==-1 && row.adjusted==-1);
    if (fault==4) assert(row.overlap==row.adjusted && row.changed==0);
    if (fault==0) assert(row.overlap==477541 && row.adjusted==722459 &&
                         row.changed==1 && row.mass==900000);
    m.Report(0,0,fault==5?0:1,false,fault==5);
  }
}
int main(int argc, char**) {
  if (argc>2) { boundaries(); return 0; }
  const bool profile=argc==1;
  run(Engine::Low,7,7,profile);
  run(Engine::Extra,7,7,profile);
  run(Engine::Extra,7,0,profile);
  run(Engine::High,7,2,profile);
  run(Engine::Invalid,7,0,profile);
  run(Engine::High,1,1,profile,false,false,true);
  run(Engine::Low,7,7,profile,true);
  run(Engine::Low,7,7,profile,false,true);
  run(Engine::High,0,0,profile);
  run(Engine::Medium,7,7,profile);
  run(Engine::High,2,2,profile);
}
