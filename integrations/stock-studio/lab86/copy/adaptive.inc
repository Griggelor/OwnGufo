// Standalone CPU experiment. Only complete direct-copy rounds, one route per
// request. The token after a full short prefix is already a target prediction.
struct Guard86 {
  int streak = 0;
  bool use_wide() const { return streak == 2; }
  void observe(const ContextCopy& proposal, const NemoChonkTreeStep& result,
               bool direct, bool stopped, bool compare_bonus) {
    const std::size_t n = use_wide() ? 15 : 7;
    // Never train from forced output, truncated passes, non-chain verification,
    // a partial history, or a terminal prediction.
    if (!direct || stopped || proposal.match < 16 || proposal.tokens.size() < 15 ||
        result.mode || result.draft_count != n || result.emitted.size() != n + 1 ||
        result.rows.size() != n + 1 ||
        !std::equal(result.rows.begin()+1, result.rows.end(), proposal.tokens.begin()) ||
        (compare_bonus && n == 7 && result.emitted.back() != proposal.tokens[7])) {
      streak = 0;
      return;
    }
    streak = std::min(streak+1, 2);
  }
};

ContextCopy Short86(History h, int current, std::size_t least, std::size_t depth) {
  auto copy = Fast(h, current, least, depth);
  if (copy.match >= 16 && copy.tokens.size() > 7)
    copy.tokens.resize(7);
  return copy;
}

struct Totals86 {
  int rows = 0, outputs = 0, wide = 0;
};

Totals86 Replay86(int policy, const Tokens& lengths, bool check = false) {
  // 0 fixed short, 1 fixed wide, 2 acceptance alone, 3 with eighth-token test.
  Guard86 guard;
  Totals86 totals;
  int consecutive = 0;
  const auto h = Context(16);
  const auto proposal = Fast(h, 16, 8, 15);
  for (auto good : lengths) {
    const bool wide = policy == 1 || (policy >= 2 && guard.use_wide());
    if (policy >= 2) Expect(wide == (consecutive >= 2), "promotion");
    // Decisions are final before materializing any target predictions.
    const int depth = wide ? 15 : 7;
    auto target = Target();
    target.at(good) = 800;
    Session s{h,h.size()-1};
    Engine e;
    const auto tree = Step(s, e, 16, 16, nullptr, wide ? Fast : Short86, target);
    const int expected = std::min(depth,good)+1;
    Expect(tree && e.heads == 0 && e.kept == expected && int(e.begun) == depth+1 &&
           tree->emitted == Tokens(target.begin(),target.begin()+expected), "adaptive verify");
    Expect(s.log.size() == h.size()+expected && s.log[h.size()] == 16 &&
           std::equal(s.log.begin()+h.size()+1,s.log.end(),target.begin()) &&
           s.mtp+1 == s.position() && e.pending.empty(), "adaptive rollback");
    totals.rows += int(e.begun);
    totals.outputs += expected;
    totals.wide += int(wide);
    if (policy < 2) continue;
    if (check) {
      for (int fault=0;fault<6;++fault) {
        auto temp = guard;
        auto bad = *tree;
        if (fault == 0) bad.mode = 1;
        if (fault == 1) --bad.draft_count;
        if (fault == 2) ++bad.rows[1];
        if (fault == 3) bad.emitted.clear();
        temp.observe(proposal,bad,fault!=4,fault==5,policy==3);
        Expect(!temp.streak,"unsafe promotion");
      }
    }
    guard.observe(proposal,*tree,true,false,policy==3);
    const int threshold = wide ? 15 : (policy == 3 ? 8 : 7);
    consecutive = good >= threshold ? consecutive+1 : 0;
    Expect(guard.streak == std::min(consecutive,2),"streak");
  }
  return totals;
}

void Adaptive86() {
  for (int code=0;code<4096;++code) {
    const Tokens lengths{code%16, (code/16)%16, code/256};
    for (int policy : {2,3}) Replay86(policy,lengths,true);
  }
  for (int k=0;k<5;++k) {
    Tokens lengths(12,15);
    for (int i=0;i<12;++i) {
      if (k==1) lengths[i]=7;
      if (k==2) lengths[i]=8;
      if (k==3) lengths[i]=(i%3==2 ? 0 : 15);
      if (k==4) lengths[i]=(i%6<3 ? 15 : 0);
    }
    for (int policy=0;policy<4;++policy) {
      const auto t=Replay86(policy,lengths);
      std::printf("trace=%d policy=%d wide=%d rows=%d emitted=%d discarded=%d\n",
                  k,policy,t.wide,t.rows,t.outputs,t.rows-t.outputs);
    }
  }
}
