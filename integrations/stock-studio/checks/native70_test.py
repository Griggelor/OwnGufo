"""Run G68/69 host tests with the G70 transformation plus combined arena tests."""
from pathlib import Path
import importlib.util
import sys
import native69_test as previous

here = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('new70', here / 'native70/apply.py')
new = importlib.util.module_from_spec(spec)
spec.loader.exec_module(new)
old_apply = new.apply


def verify(dest):
    old_apply(dest)
    src = (dest / new.NANO).read_text()
    assert src.count("M.PlanBytes(Bytes(mtp->enorm))") == 1
    assert (src.index("plan_mtp(measure, draft)") < src.index("::strict70::Admit(")
            < src.index("alloc.Allocate(&e->arena_") < src.index("L.Begin(e->arena_)")
            < src.index("plan_mtp(M, mtp)") < src.index("M.total() != planned_mtp")
            < src.index("mtp_alloc.Allocate(") < src.index("event=nano_upload"))
    assert "if (!strict)\n        e->mtp_reader_ =" in src
    assert "return kStaging + sizeof(int);" in src
    assert "static constexpr std::size_t kStaging = std::size_t{1} << 30;" in src


extra = r"""
void check_joint(bool strict) {
  using gufo::hip::strict70::Admit;
  if (!strict) {
    Admit(UINT64_MAX, 3, 0, 0);
    assert(!queries);
    return;
  }
  Admit(2*G, G, G/2, G/2);
  assert(!managed && !device && !pages);
  auto denied = [](auto... args) {
    try { Admit(args...); }
    catch (const std::runtime_error&) { return; }
    assert(false);
  };
  denied(2*G, G+1, G/2, G/2);
  denied(2*G, G, G/2+1, G/2);
  denied(2*G, G, G/2, G/2+1);
  denied(2*G, 0, 0, G);
  denied(0, G, 0, G);
  denied(G, G, 0, 0);
  denied(UINT64_MAX, 1, 0, G);
  denied(G, G, UINT64_MAX, 1);
  denied(G, G, UINT64_MAX-2*G, G);
  outstanding=1;
  denied(2*G, G, 0, G);
  outstanding=0;
  assert(!managed && !device && !pages);
}
"""


if __name__ == "__main__":
    new.apply = verify
    # Native69's test harness locates its own Qwen policy via port.HERE.
    previous.port = new
    previous.port.HERE = new.port.HERE
    previous.CASES = (here / "native70/plan.hpp").read_text().replace("#pragma once", "") + extra + previous.CASES
    previous.CASES = previous.CASES.replace("void check_need(bool strict) {",
                                           "void check_need(bool strict) {\n  check_joint(strict);")
    previous.run(Path(sys.argv[1]))
