"""Measure completed single-session DFlash2 windows at the actual commit boundary."""
from pathlib import Path
import hashlib

SOURCE = "src/families/qwen/qwen4exp_engine/engine.cpp"
PIN = "da6610fc192588000a836039dadb89697ff3c14bd96c59d40752426c8edbec6f"

# Aggregate only complete calls. Shape counts never contain token IDs or scores.
# Per-thread, disjoint slices. No changes to sampler, stream or ordering.
TRACE = r'''
struct VerifySlice82 {
  using Count = unsigned long long;
  Count rounds{}, proposed{}, selected{}, neural{}, copied{}, forced{}, kept{};
  Count accepted{}, above_three{}, lost_above_three{}, host_prepare_us{};
  Count host_forward_us{}, host_finish_us{};
  void Add(bool sampled, unsigned offered, unsigned policy, unsigned chosen,
           unsigned lookup, unsigned grammar, unsigned retained,
           Count prepare, Count forward, Count finish) {
    ++rounds;
    proposed += offered;
    selected += policy;
    neural += chosen;
    copied += lookup;
    forced += grammar;
    kept += retained;
    const auto accepted_here = std::min(chosen, retained - 1);
    accepted += accepted_here;
    above_three += chosen > 3;
    lost_above_three += accepted_here > 3 ? accepted_here - 3 : 0;
    host_prepare_us += prepare;
    host_forward_us += forward;
    host_finish_us += finish;
    if (rounds == 64) {
      std::fprintf(stderr,
                   "event=qwen_verify82 sampled=%d rounds=64 proposed=%llu selected=%llu "
                   "neural=%llu copied=%llu forced=%llu kept=%llu accepted=%llu "
                   "above_three=%llu accepted_above_three=%llu "
                   "host_prepare_us=%llu host_forward_us=%llu host_finish_us=%llu\n",
                   int(sampled), proposed, selected, neural, copied, forced, kept,
                   accepted, above_three, lost_above_three, host_prepare_us,
                   host_forward_us, host_finish_us);
      *this = {};
    }
  }
};
'''


def transform(s):
    def edit(old, new):
        nonlocal s
        if s.count(old) != 1:
            raise ValueError(f"unexpected anchor {old!r}")
        s = s.replace(old, new)

    edit("struct Session::PendingDecode {", TRACE + "\nstruct Session::PendingDecode {")
    edit("  bool d2_proposed{false};","""  bool d2_proposed{false};
  unsigned offered82{}, policy82{};""")
    edit("    D2Append(*pending, rq, w, stop_at_eos);", """    pending->offered82 = static_cast<unsigned>(rq.n);
    pending->policy82 = static_cast<unsigned>(w);
    D2Append(*pending, rq, w, stop_at_eos);""")
    edit("  PendingDecode pending;\n  if (!PrepareDecode(request,", """  PendingDecode pending;
  using Clock82 = std::chrono::steady_clock;
  const auto start82 = D2Enabled() ? Clock82::now() : Clock82::time_point{};
  if (!PrepareDecode(request,""")
    edit("  if (pending.lookup != 0 || pending.grammar_draft != 0)\n    BatchPolicy().SkipCycle();", """  const auto ready82 = pending.d2_proposed ? Clock82::now() : start82;
  if (pending.lookup != 0 || pending.grammar_draft != 0)
    BatchPolicy().SkipCycle();""")
    edit("  const bool ok = FinishDecode(request, pending, error_msg);", """  const auto forward82 = pending.d2_proposed ? Clock82::now() : ready82;
  const bool ok = FinishDecode(request, pending, error_msg);
  if (ok && pending.d2_proposed && !result->tokens.empty()) {
    const auto us = [](auto duration) {
      return static_cast<VerifySlice82::Count>(
          std::chrono::duration_cast<std::chrono::microseconds>(duration).count());
    };
    thread_local VerifySlice82 windows82[2];
    windows82[pending.sampled].Add(
        pending.sampled, pending.offered82, pending.policy82, pending.d2_drafts,
        pending.lookup, pending.grammar_draft, static_cast<unsigned>(result->tokens.size()),
        us(ready82 - start82), us(forward82 - ready82), us(Clock82::now() - forward82));
  }""")
    return s


def apply(root: Path):
    root = root.resolve(strict=True)
    path = root / SOURCE
    raw = path.read_bytes()
    lf = raw.replace(b"\r\n", b"\n")
    if path.resolve() != path or hashlib.sha256(lf).hexdigest() != PIN:
        raise ValueError(f"G82R3 input mismatch {SOURCE}")
    data = transform(lf.decode()).encode()
    path.write_bytes(data if raw == lf else data.replace(b"\n", b"\r\n"))
