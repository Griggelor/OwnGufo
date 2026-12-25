"""python -B checks/native69_test.py <clean upstream checkout>, C++20, no GPU."""
from pathlib import Path
import importlib.util
import shutil
import sys

import native68_test as baseline

spec = importlib.util.spec_from_file_location(
    "port69", Path(__file__).resolve().parents[1] / "native69/apply.py")
port = importlib.util.module_from_spec(spec)
spec.loader.exec_module(port)

CASES = r"""
using namespace gufo::hip::strict69;
void check_need(bool strict) {
  gufo::ext::MemoryNeed plan{.weight_bytes=G, .managed_bytes=G,
    .buffer_bytes=G, .state_bytes=G, .host_bytes=G, .growth_bytes=G};
  ram->available_bytes=9*G;
  auto denied = [](auto fn, std::string_view reason) {
    try { fn(); } catch (const Denied& e) { assert(e.reason==reason); return; }
    assert(false);
  };
  if (!strict) {
    plan.weight_bytes=UINT64_MAX;
    Require(plan);
    assert(Add(UINT64_MAX,1)==0 && Multiply(1ULL<<63,2)==0 && queries==0);
    ram->available_bytes=8*G;
    return;
  }
  Require(plan); // exactly 4 GiB device + 4 GiB reserve and 1 + 8 GiB host
  plan.error_bytes=UINT64_MAX; // observational only
  Require(plan);
  for (auto field : {&plan.weight_bytes,&plan.buffer_bytes,&plan.state_bytes,&plan.growth_bytes}) {
    ++*field;
    denied([&]{Require(plan);},"device");
    --*field;
  }
  ++plan.host_bytes;
  denied([&]{Require(plan);},"host");
  plan.host_bytes=UINT64_MAX;
  denied([&]{Require(plan);},"host");
  plan.host_bytes=0;
  plan.managed_bytes=G+1;
  denied([&]{Require(plan);},"invalid_plan");
  plan.managed_bytes=0;
  plan.growth_bytes=UINT64_MAX;
  denied([&]{Require(plan);},"overflow");
  denied([]{(void)Multiply(1ULL<<63,2);},"overflow");
  assert(Multiply(UINT64_MAX,1)==UINT64_MAX && Multiply(0,UINT64_MAX)==0);
  assert(!device && !managed && !pages);
  ram->available_bytes=8*G;
}
"""


def run(root):
    original = port.apply
    assert len(baseline.apply.FILES) == 14 and len(port.FILES) == 17
    assert sum(port.FILES[k] != v for k, v in baseline.apply.FILES.items()) == 6

    def apply_and_verify(dest):
        original(dest)
        nano = (dest / port.NANO).read_text()
        assert (nano.index("Strict VRAM requires resident Nano experts") <
                nano.index("WeightLoader L(*e->reader_") < nano.index("L.Finish();") <
                nano.index("M.Finish();") < nano.index("event=nano_upload"))
        engine = (dest / port.ENGINE).read_text()
        assert "catch (const hip::strict69::Denied& denied)" in engine
        assert "m->Announce(planned, vocab);" in engine
        assert engine.index("strict69::Require(announced)") < engine.index("ext::AnnounceNeed(announced)")
        assert "Multiply(sessions, Add(need.session_growth_bytes," in engine
        assert "Multiply(sessions, need.session_host_bytes)" in engine
        model = (dest / "src/families/qwen/qwen4exp_engine/rocm/device_model.cpp").read_text()
        assert model.index("on_measured(planned)") < model.index("Uploaded uploaded = up.Model")
        sink = (dest / "src/families/qwen/qwen4exp_engine/rocm/buffer_sink.hpp").read_text()
        assert "heap ? ::gufo::hip::strict68::Device(pointer, bytes)" in sink
        assert "hip::AllocateDevice(pointer, bytes)" in sink
        (dest / "gufo/ext").mkdir(parents=True)
        shutil.copyfile(root / "src/ext/memory_need.hpp", dest / "gufo/ext/memory_need.hpp")
        shutil.copyfile(port.HERE / "need.hpp", dest / "need.hpp")

    port.apply = apply_and_verify
    baseline.apply = port
    baseline.TEST = baseline.TEST.replace(
        "int main(int argc, char**) {",
        '#include "need.hpp"\n' + CASES + "\nint main(int argc, char**) {\n  check_need(argc==1);")
    baseline.run(root)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
