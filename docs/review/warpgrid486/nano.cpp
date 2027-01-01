// Device output is injected. The planner, row math and proposal loop are G89.
int main() {
  sampling::SamplerState sampler;
  for (float t : {0.5F, 1.F, 2.F}) {
    std::array<float, 32> logits;
    logits.fill(-50);
    logits[0] = 1;
    logits[1] = 0;
    SampledDraftRow row(logits.data(), t, &sampler.config());
    assert(std::abs(row.p[0] - 1 / (1 + std::exp(-1. / t))) < 1e-10);
    assert(row.p[2] == 0);
    std::printf("Nano temperature=%g p=%.6f\n", t, row.p[0]);
  }
  for (int id : {65535, 65536, 65537, 98304, 202047, 262143, 262144}) {
    for (unsigned limit = 0; limit <= 7; ++limit) {
      injected = id;
      Engine engine;
      engine.cost.trace = false;
      NemoChonkMtpDraftBackend backend(&engine);
      std::uint64_t rng = 0;
      speculative::DraftProposalRequest req{&backend,{5},2,limit,1,&rng,&sampler};
      const auto p = backend.ProposeBatch({&req,1}).at(0);
      assert(p.tokens.size() == (id == 262144 ? 0u : limit));
      assert(p.tokens.size() == rng);
      for (std::size_t j = 0; j < p.tokens.size(); ++j) {
        assert(static_cast<int>(p.tokens[j]) == id);
        assert(static_cast<int>(p.candidate_ids.at(j*32)) == id);
        assert(p.candidate_probabilities.at(j*32) > .999);
      }
    }
  }
  std::puts("Nano 7 IDs x 8 budgets OK");
}
