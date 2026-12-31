// Slot-local offsets only. A reset of NanoFeedback73 discards every window.
struct Lookup88 {
  using Clock = std::chrono::steady_clock;
  static bool Flag(const char* key) {
    const auto* v = std::getenv(key);
    return v && std::string_view(v) == "1";
  }
  static long long Ns(Clock::time_point from) {
    return static_cast<long long>(
        std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now() - from).count());
  }
  struct Probe {
    bool searched = false, trial = false, via_mtp = false;
    std::size_t match = 0, end = 0, available = 0, gap = 0, region = 0;
    std::size_t sites = 0, groups = 0, lead = 0, recent = 0, branch = 0, winner = 0;
    bool capped = false;
    long long search_ns = 0, survey_ns = 0;
  } p;
  bool trace = false, active = false;
  Lookup87::Band band;
  std::size_t next = 0, remaining = 0, expected = 0;
  void Start(bool allowed, bool measure, bool old_policy) {
    static const bool profile = Flag("OWNGUFO_PROFILE87");
    static const bool enabled = Flag("OWNGUFO_LOOKUP88");
    trace = allowed && measure && profile;
    active = allowed && enabled && !old_policy;
    if (trace || active) p = {};
    if (!trace) remaining = 0;
  }

  // Group up to 32 newest equal-length matches by their entire available
  // proposal (at most seven). Missing rows are never token disagreements.
  void Survey(std::span<const std::int32_t> h, std::int32_t current,
              std::size_t depth) {
    const auto start = Clock::now();
    const auto n = h.size() + 1;
    const auto lo = n > 262144 ? n - 262144 : 0;
    const auto at = [&](std::size_t i) { return i == h.size() ? current : h[i]; };
    const auto width = [&](std::size_t i) { return std::min<std::size_t>(7, n - i); };
    std::size_t ends[32]{}, counts[32]{};
    for (auto i = p.end; i >= lo + p.match; --i) {
      if (n - i < depth || h[i - 1] != current ||
          !std::equal(h.data() + i - p.match, h.data() + i - 1,
                      h.data() + n - p.match))
        continue;
      if (p.sites == 32) { p.capped = true; break; }
      ++p.sites;
      std::size_t g = 0;
      for (; g < p.groups; ++g) {
        const auto limit = std::min(width(i), width(ends[g]));
        std::size_t j = 0;
        while (j < limit && at(i + j) == at(ends[g] + j)) ++j;
        if (j < limit && (!p.branch || j + 1 < p.branch)) p.branch = j + 1;
        if (j == limit && width(i) == width(ends[g])) break;
      }
      if (g == p.groups) ends[p.groups++] = i;
      ++counts[g];
    }
    p.recent = counts[0];
    for (std::size_t g = 0; g < p.groups; ++g)
      if (counts[g] > p.lead) {
        p.lead = counts[g];
        p.winner = ends[g];
      }
    p.survey_ns = Ns(start);
  }

  bool Choose(std::span<const std::int32_t> h, std::int32_t current,
              std::size_t depth, std::size_t match, std::size_t end, bool sampled) {
    p.searched = true;
    active = active && sampled;
    if (!match) return false;
    p.match = match;
    p.end = end;
    const auto distance = h.size() + 1 - end;
    p.available = std::min<std::size_t>(15, distance);
    p.gap = distance <= 32 ? 1 : distance <= 1024 ? 2 : distance <= 16384 ? 3 : 4;
    p.region = 1 + (end - match) * 4 / (h.size() + 1);
    if (trace) Survey(h, current, depth);
    // Compare the unchanged short copy with MTP before any proposal draw.
    p.trial = active && depth == 3 && match >= 12 && match < 16;
    p.via_mtp = p.trial && band.UseMtp();
    return p.via_mtp;
  }

  template <class Step, class Pending>
  void Report(std::span<const std::int32_t> h, const Step& step, const Pending& pending,
              bool copied, bool ran_mtp, Clock::time_point start) {
    const auto proposed = static_cast<std::size_t>(step.draft_tokens);
    const auto accepted = static_cast<std::size_t>(step.draft_accepted_tokens);
    const auto emitted = step.selections.size();
    const auto us = Ns(start) / 1000;
    const bool trained = p.trial && us > 0 && !step.stop && emitted == accepted + 1 &&
        (p.via_mtp ? ran_mtp && !copied : copied && !ran_mtp && proposed == 3);
    if (trained) band.Update(p.via_mtp, us, emitted, proposed, accepted);
    if (!trace) return;
    // The correction is pending, not published. Test it separately, and
    // score positions 8..15 only when published by later runner steps.
    std::size_t tested = 0, difference = 0, bonus = 0, opened = 0;
    const bool overlap = remaining != 0;
    if (remaining && (h.size() != expected + emitted || next + remaining > expected))
      remaining = 0;
    for (std::size_t i = 0; i < emitted && remaining; ++i) {
      ++tested;
      --remaining;
      if (h[next++] != static_cast<std::int32_t>(step.selections[i].token)) {
        difference = tested;
        remaining = 0;
      }
    }
    if (step.stop) remaining = 0;
    if (!overlap && copied && accepted == 7 && p.available > 7 &&
        p.end + p.available <= h.size() && !step.stop && pending) {
      next = p.end + 7;
      remaining = opened = p.available - 7;
      bonus = h[next] == static_cast<std::int32_t>(pending->token) ? 1 : 2;
    }
    expected = h.size();
    if (!p.searched && !overlap) return;
    const auto rejection = copied && accepted < proposed && !step.stop ? accepted + 1 : 0;
    std::size_t leader_tested = 0, leader_ok = 0;
    if (p.lead && h.size() >= emitted && p.winner < h.size() - emitted + 1) {
      const auto length = std::min<std::size_t>(7, h.size() - emitted + 1 - p.winner);
      for (std::size_t i = 1; i < emitted && i <= length; ++i) {
        ++leader_tested;
        if (h[p.winner + i - 1] != static_cast<std::int32_t>(step.selections[i].token))
          break;
        ++leader_ok;
      }
      if (pending && leader_ok == leader_tested && leader_tested < length) {
        if (h[p.winner + leader_tested] == static_cast<std::int32_t>(pending->token))
          ++leader_ok;
        ++leader_tested;
      }
    }
    std::fprintf(stderr,
        "event=nano_lookup88 active=%d searched=%d match=%zu available=%zu gap=%zu region=%zu "
        "sites=%zu groups=%zu lead=%zu recent=%zu branch=%zu capped=%d "
        "leader_tested=%zu leader_ok=%zu trial=%d via_mtp=%d ran_mtp=%d copied=%d "
        "proposed=%zu accepted=%zu emitted=%zu stop=%d first_reject=%zu "
        "opened=%zu bonus=%zu overlap=%d tested=%zu difference=%zu remaining=%zu "
        "search_ns=%lld survey_ns=%lld us=%lld trained=%d\n",
        int(active), int(p.searched), p.match, p.available, p.gap, p.region,
        p.sites, p.groups, p.lead, p.recent, p.branch, int(p.capped),
        leader_tested, leader_ok, int(p.trial), int(p.via_mtp), int(ran_mtp), int(copied),
        proposed, accepted, emitted, int(step.stop), rejection,
        opened, bonus, int(overlap), tested, difference, remaining,
        p.search_ns, p.survey_ns, us, int(trained));
  }
};
