// One serialized slot, reset with NanoFeedback73. Decisions use only earlier
// completed steps. Never inspect a sampled proposal to choose its source.
struct Lookup87 {
  static bool Enabled() {
    static const bool enabled = [] {
      const auto* v = std::getenv("OWNGUFO_LOOKUP87");
      return v && std::string_view(v) == "1";
    }();
    return enabled;
  }

  struct Rate {
    double us = 0, tokens = 0;
    unsigned count = 0;
    void Add(long long time, std::size_t emitted) {
      // Discount both sums equally. Measure cost per published token, not
      // average acceptance, and include rounds with zero accepted drafts.
      us = us * 0.875 + static_cast<double>(time);
      tokens = tokens * 0.875 + static_cast<double>(emitted);
      if (count < 2) ++count;
    }
  };
  struct Band {
    Rate copy, mtp;
    unsigned rounds = 0, full = 0;
    std::size_t width = 3;
    bool UseMtp() const {
      // Start copy, MTP, MTP, copy. Revisit the other arm every eighth
      // opportunity. Require 5% cost savings to switch away from copying.
      if (copy.count < 2 || mtp.count < 2)
        return copy.count > 0 && mtp.count < 2;
      const bool faster = mtp.us * copy.tokens < 0.95 * copy.us * mtp.tokens;
      return faster != (rounds % 8 == 7);
    }
    void Update(bool via_mtp, long long us, std::size_t emitted,
                std::size_t proposed, std::size_t accepted) {
      ++rounds;
      (via_mtp ? mtp : copy).Add(us, emitted);
      if (via_mtp) return;
      if (accepted < proposed) {
        full = 0;
        width = accepted >= 5 ? 5 : 3;
      } else if (proposed == width && ++full >= 2) {
        full = 0;
        if (width < 7) width += 2;
      }
    }
  };
  Band bands[2]{};  // suffix lengths 8..11 and 12..15
  struct Decision {
    bool active = false, trial = false, via_mtp = false, ran_mtp = false;
    std::size_t match = 0, available = 0, requested = 0;
  } step;

  void Start(bool allowed) {
    step = {};
    step.active = allowed && Enabled();
  }
  Band& Current() { return bands[step.match >= 12 ? 1 : 0]; }
  std::size_t Choose(std::size_t match, std::size_t available, std::size_t base) {
    step.match = match;
    step.available = available;
    step.requested = base;
    if (step.active && match >= 8 && match < 16 && available >= 3) {
      step.trial = true;
      const auto& band = Current();
      step.via_mtp = band.UseMtp();
      step.requested = step.via_mtp ? 0 : std::min(band.width, available);
    }
    return step.requested;
  }
  void Finish(bool copied, bool mtp, std::size_t proposed, std::size_t accepted,
              std::size_t emitted, long long us, bool trace) {
    if (!step.match) return;
    const bool valid = step.trial && us > 0 && emitted && accepted <= proposed &&
        (step.via_mtp ? mtp && step.ran_mtp :
         copied && !step.ran_mtp && proposed && proposed <= step.requested);
    if (valid) Current().Update(step.via_mtp, us, emitted, proposed, accepted);
    if (trace)
      std::fprintf(stderr,
          "event=nano_lookup87 active=%d action=%s match=%zu available=%zu requested=%zu "
          "ran_mtp=%d proposed=%zu accepted=%zu emitted=%zu us=%lld trained=%d\n",
          int(step.active), !step.trial ? "base" : step.via_mtp ? "mtp" : "copy",
          step.match, step.available, step.requested, int(step.ran_mtp),
          proposed, accepted, emitted, us, int(valid));
    step = {};
  }
};
