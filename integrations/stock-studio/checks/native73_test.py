"""Replay the G68–72 admission checks against the actual G73 overlay."""
from pathlib import Path
from types import SimpleNamespace
import importlib.util
import subprocess
import sys

import native72_test as old

spec = importlib.util.spec_from_file_location('new73', old.prior.root / 'native73/apply.py')
wave = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wave)

CASES = r"""
  // #2619 is an upper bound for managed caches, never extra dedicated VRAM.
  const auto shared = [](U budget, U usage, U cap, U held, U available, U floor) {
    return SharedFreeBytes(GpuLocalBudget{budget,usage,96*G,cap},held,available,floor);
  };
  assert(shared(90*G,60*G,16*G,10*G,25*G,8*G)==6*G);
  assert(shared(90*G,87*G,16*G,10*G,25*G,8*G)==3*G);
  assert(shared(90*G,60*G,16*G,10*G,9*G,8*G)==G);
  assert(shared(90*G,60*G,16*G,16*G,25*G,8*G)==0);
  assert(shared(90*G,60*G,16*G,UINT64_MAX,25*G,8*G)==0);
  assert(shared(90*G,UINT64_MAX,16*G,0,25*G,8*G)==0);
  assert(shared(90*G,60*G,16*G,0,0,8*G)==0);
  assert(shared(90*G,60*G,0,0,25*G,8*G)==17*G); // unknown, upstream fallback
  assert(DedicatedFreeBytes(16*G,112*G,96*G)==0);
  assert(DedicatedFreeBytes(20*G,112*G,96*G)==4*G);
  const U M=1ull<<20;
  const auto test_limit=[&](U request,U headroom,bool expected) {
    free_bytes=8*G+headroom;
    gpu->budget_bytes=9*G+headroom;
    auto& gate = strict68::Policy();
    gate.credit=0;
    void* out=nullptr;
    assert((AllocateDevice(&out, request)==hipSuccess)==expected);
  };
  test_limit(3*M,3*M-1,false);
  test_limit(3*M,3*M,false);
  test_limit(3*M,4*M-1,false);
  test_limit(3*M,4*M,true);
  test_limit(2*M,2*M,true);
  test_limit(2*M+1,2*M+1,false);
  test_limit(65*M,65*M,false);
"""


def checked(dest):
    old.checked(dest)
    store = (dest / wave.prev.prev.EXPERT_STORE).read_text()
    assert "gufo::hip::SharedFreeBytes(" in store
    runner = (dest / wave.prev.prev.RUNNER).read_text()
    assert runner.count("SetPromptHistory(") == 2
    engine = (dest / wave.prev.prev.NANO).read_text()
    assert "event=nano_prefill" in engine and "event=nano_wide" in engine
    assert "if (sc.saved_bytes && (!kv_only || rows > sc.rows))" in engine
    assert "event=nano_drafts" in (dest / wave.DRAFT).read_text()


if __name__ == "__main__":
    clean = Path(sys.argv[1])
    prior = old.prior
    prior.port = wave.prev.prev
    old.wave = SimpleNamespace(apply=wave.apply, SPEC=wave.SPEC, prev=prior.port)
    prior.original = checked
    prior.baseline.apply = SimpleNamespace(FILES=wave.FILES, MANAGED=wave.MANAGED, HEADER=wave.HEADER,
                                            apply=lambda dest: old.verify(dest, clean))
    cases = wave.once(prior.CASES, "  // The actual heap", old.extra + "\n  // The actual heap")
    prior.baseline.TEST = wave.once(
        prior.baseline.TEST, "int main(int argc, char**) {",
        cases + "\nint main(int argc, char**) {\n  test_capacity(argc==1);\n"
        "  if (argc==1) {\n" + CASES + "\n  return 0;\n  }")
    try:
        prior.baseline.run(clean)
    except subprocess.CalledProcessError as exc:
        if exc.stderr:
            sys.stderr.buffer.write(exc.stderr)
        raise
