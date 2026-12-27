  Plan84 plan;
  int trigger = -1;
  void MtpDraftTop(Session&, int token, int step, int k, int* ids, float* scores) {
    assert(k == 8 && step == calls && step + 1 < limit);
    if (computed == step) {
      ++handoffs;
      if (policy == 1) {
        slots[step] = head(token, step);
        ++computed;
      } else {
        plan.group(*this, token, step, limit);
      }
    }
    const auto& row = slots.at(step);
    assert(row.input == token);
    ++calls;
    std::copy_n(row.ids.begin(), k, ids);
    std::copy_n(row.logits.begin(), k, scores);
  }
