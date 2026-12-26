"""Run the previous strict invariants against G72, plus headroom and queue paths."""
from pathlib import Path
import importlib.util
import sys
import subprocess
import native71_test as prior

spec = importlib.util.spec_from_file_location('new72', prior.root / 'native72/apply.py')
wave = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wave)


def checked(dest):
    wave.apply(dest)
    src = (dest / wave.SPEC).read_text()
    assert "ctx(hist.begin(), hist.end())" not in src
    assert src.count("LookupDrafts(hist,") == 2
    assert "event=nano_lookup hit=1" in src
    engine = (dest / wave.prev.NANO).read_text()
    for where, method, sync in (("top", "MtpDraftTop", "draft top"), ("lanes", "MtpDraftLanes", "draft pick")):
        body = engine.split("void Engine::" + method + "(", 1)[1].split("\n}", 1)[0]
        assert body.index('Synchronize("' + sync + '")') < body.index("event=nano_mtp source=" + where)
    src = (dest / wave.prev.RUNNER).read_text()
    assert "Add(gufo::hip::PlanComponentTransfers(sessions).native_streams," in src
    assert "::gufo::hip::strict68::Enabled() ? 3 : 0)" in src
    resources = (dest / wave.prev.CACHE).read_text()
    assert "TransferPool restore{16, 2," in resources and "TransferPool background{8, 1}" in resources
    assert src.index("vision_->Encode(") < src.index("event=nano_vision encoded=")
    src = (dest / "src/runtime/hip/transfer_pool.cpp").read_text()
    assert "const auto idle = hipStreamQuery(Stream());" in src
    cap = (dest / wave.prev.ENGINE).read_text()
    marker = "namespace gufo::hip::strict71 {"
    assert cap.count(marker) == 2


extra = r"""
  plan.state_bytes=saved_state;
  plan.later_bytes=1;
  denied([&]{Require(plan,true);},"device");
  plan.later_bytes=UINT64_MAX;
  denied([&]{Require(plan,false);},"overflow");
  plan.later_bytes=0;
  plan.npu_bytes=1;
  denied([&]{Require(plan,true);},"invalid_plan");
  plan.npu_bytes=0;
  strict68::Policy().expiry=strict68::Gate::Clock::now()+std::chrono::hours(1);
  strict68::Policy().device=0;
  strict68::Policy().credit=4096;
  room=8*G-1;
  assert(AllocateDevice(&p,4096)==hipErrorOutOfMemory && device==0);
  assert(strict68::Policy().credit==0);
  room=11*G;
"""


def verify(dest, clean):
    prior.verify(dest, clean)
    # Test the actual inlined G72 capacity function, not the G71 include.
    cap = (dest / wave.prev.RUNNER).read_text()
    first = cap.index('namespace gufo::hip::strict71 {\nstruct Refusal')
    last = cap.index('}  // namespace gufo::hip::strict71', first)
    (dest / "capacity.hpp").write_text('#include <gufo/ext/memory_need.hpp>\n' + cap[first:last] + "}\n")


if __name__ == "__main__":
    clean = Path(sys.argv[1])
    prior.port = wave.prev
    prior.original = checked
    from types import SimpleNamespace
    prior.baseline.apply = SimpleNamespace(
        FILES=wave.FILES, MANAGED=wave.MANAGED, HEADER=wave.HEADER,
        apply=lambda dest: verify(dest, clean))
    cases = wave.once(prior.CASES, "  // The actual heap", extra + "\n  // The actual heap")
    prior.baseline.TEST = wave.once(
        prior.baseline.TEST, "int main(int argc, char**) {",
        cases + "\nint main(int argc, char**) {\n  test_capacity(argc==1);")
    try:
        prior.baseline.run(clean)
    except subprocess.CalledProcessError as exc:
        # The inherited harness captures the subprocess diagnostics. Keep
        # assertion failures visible to CI and to the mutation controls.
        if exc.stderr:
            sys.stderr.buffer.write(exc.stderr)
        raise
