#include <span>
struct PrefillCancelled {};
struct PrefillYield { std::function<bool()> cancelled; };
struct Session { float* logits_{}; };
int marks;
int hipEventRecord(int*, int) { ++marks; return 0; }
struct Monitor {
  int submitted{}, waits{}, settles{}, releases{}, finishes{};
  int* cancel_ev_[2]{};
  int stream_{};
  bool expert_store_{};
  void SleepUntil(int*, const char*) { ++waits; }
  std::size_t PassLimit() const { return 32768; }
  int PromptPassRows(std::size_t) const { std::abort(); }
  int PrefillPassRows(std::size_t n) const { return std::min<std::size_t>(n,32768); }
  int PrefillScratch(int) const { return 0; }
  void FinishPrefill(const char*) { ++finishes; }
  void Settle() { ++settles; }
  void ReleasePrefillScratch() { ++releases; }
  void Pass(Session&, int, const std::int32_t*, int, int, float*, const PrefillYield* yield, bool) {
    const bool cancellable = yield && yield->cancelled;
    for (int il=0;il<40;++il) {
      ++submitted;
      // CANCEL
    }
  }
  void Prefill(Session&, std::span<const std::int32_t>, bool, const PrefillYield*);
};
// PREFILL
void cancellation() {
  const std::vector<std::int32_t> input(32769);
  for(int target:{1,2,40,41,80}) for(bool throws:{false,true}) {
    int polled=0;
    marks=0;
    Monitor m;
    Session s;
    PrefillYield y{[&] {
      if (++polled!=target) return false;
      if (throws) throw std::runtime_error("test callback");
      return true;
    }};
    try { m.Prefill(s,input,true,&y); std::abort(); }
    catch (const PrefillCancelled&) {}
    assert(marks==target && polled==target && m.submitted==target);
    assert(m.waits==target-(target>40?2:1));
    assert(!m.finishes && m.settles==1 && m.releases==1);
    // New session after cancellation. No callback or stale finish.
    Session next;
    m.Prefill(next,input,true,nullptr);
    assert(m.finishes==1 && m.submitted==target+80 && marks==target);
  }
  std::puts("R01 ten cancel/throw controls with restart");
}
