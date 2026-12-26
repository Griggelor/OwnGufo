"""C++17/20 strict policy and production ordering without physical GPU."""
from pathlib import Path
import importlib.util
import shutil
import sys
import native68_test as baseline

root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('new71', root / 'native71/apply.py')
port = importlib.util.module_from_spec(spec)
spec.loader.exec_module(port)
original = port.apply


def verify(dest, clean):
    original(dest)
    src = (dest / port.NANO).read_text()
    order = ("Strict VRAM requires resident Nano experts", "plan(L, stream)",
             "mtp_loader.emplace(", "M.PlanBytes(Bytes(mtp->shared_head_norm))",
             "strict70::Admit(", "const hip::WeightAllocator alloc(",
             "announce(e->Count(", "alloc.Allocate(&e->arena_", "L.Finish();",
             "M.total() != planned_mtp", "mtp_alloc.Allocate(", "M.Finish();", "event=nano_upload")
    assert [src.index(i) for i in order] == sorted(src.index(i) for i in order)
    assert src.count("MtpWeights::Bind(") == 1
    assert "return kStaging + sizeof(int)" in src
    assert "!::gufo::hip::strict68::Enabled() && mtp_weights" in src
    runner = (dest / port.RUNNER).read_text()
    assert runner.index("strict71::Require(need, true)") < runner.index("ext::AnnounceNeed(need)")
    assert "Multiply(sessions, engine.session_growth_bytes)" in runner
    engine = (dest / port.ENGINE).read_text()
    assert engine.index("strict71::Require(announced, false)") < engine.index("ext::AnnounceNeed(announced)")
    assert "Add(need.session_bytes, drafter_state.bytes())" in engine
    assert "Add(need.host_bytes, drafter.host_bytes())" in engine
    assert "Multiply(Dflash2::kTableRows, sizeof(std::int32_t))" in engine
    assert "Multiply(sessions, Add(need.session_host_bytes, table))" in engine
    for path, number in ((port.DFLASH, 3), (port.EXPERT_STORE, 5)):
        src = (dest / path).read_text()
        assert src.count("::gufo::hip::strict71::Pin(") == number
        assert "hipHostMalloc(" not in src.split("// namespace gufo::hip::strict71")[-1]
    assert "Multiply(sessions, Add(need.session_growth_bytes," in engine
    assert 'throw hip::strict71::Refusal("drafter_size")' in engine
    model = (dest / "src/families/qwen/qwen4exp_engine/rocm/device_model.cpp").read_text()
    assert model.index("on_measured(planned)") < model.index("Uploaded uploaded = up.Model")
    sink = (dest / "src/runtime/hip/buffer_sink.cpp").read_text()
    assert 'heap ? ::gufo::hip::strict68::Device(pointer, bytes)' in sink
    pins = (dest / "src/runtime/hip/host_allocations.cpp").read_text()
    assert pins.index("strict71::HostFits(bytes") < pins.index("platform::CommitZeroedPages")
    assert pins.count('strict71::HostFits(bytes, "pin_host")') == 2
    leaf = (dest / "src/platform/os/os_info.cpp").read_text()
    assert "status.ullAvailPhys < status.ullAvailPageFile" in leaf
    assert "GlobalMemoryStatusEx(&status) ? status.ullAvailPageFile : 0" in leaf
    cache = (dest / port.CACHE).read_text()
    assert cache.count("strict71::CacheLimit(bytes)") == 2
    assert cache.index("strict71::CacheLimit(bytes)") < cache.index("if (!limited->charged)")
    backing = (dest / port.BACKING).read_text()
    assert backing.index("strict71::CacheLimit(bytes)") < backing.index("platform::CommitZeroedPages")
    rs = (dest / "src/serving/text/launch/src/launch.rs").read_text()
    assert "OpenFailure::Refused(reason) | OpenFailure::Threw(reason)" in rs
    assert "Err(OpenFailure::Threw(_)) => return Err(Exit::RETHROW)" not in rs
    (dest / "gufo/ext").mkdir(parents=True)
    shutil.copyfile(clean / "src/ext/memory_need.hpp", dest / "gufo/ext/memory_need.hpp")
    for p in ("host.hpp", "cache.hpp", "capacity.hpp", "../native70/plan.hpp"):
        shutil.copyfile(port.HERE / p, dest / Path(p).name)


CASES = r"""
int pin_calls=0;
hipError_t hipHostMalloc(void**, std::size_t n, unsigned flags) {
  ++pin_calls;
  assert(n==3*G && flags==23);
  return hipSuccess;
}
#include "host.hpp"
#include "capacity.hpp"
#include "plan.hpp"
#define _WIN32
#include "cache.hpp"
#undef _WIN32
namespace gufo::platform {
U room = 11 * G;
U commit = 11 * G;
std::uint64_t LiveCommitBytes() { return commit; }
std::uint64_t StrictAvailableBytes() { return room; }
}
void test_capacity(bool strict) {
  using namespace gufo::hip::strict71;
  using gufo::hip::strict70::Admit;
  const U segment=16ULL<<20;
  const U reserve=(strict ? 8 : 4)*G;
  commit=reserve+segment;
  assert(!CacheLimit(segment));
  assert(std::string_view(CacheLimit(segment+1))=="commit_reserve");
  assert(std::string_view(CacheLimit(UINT64_MAX))=="commit_reserve");
  commit=0;
  assert(std::string_view(CacheLimit(1))=="commit_reserve");
  commit=11*G;
  room=8*G;
  if (strict) assert(std::string_view(CacheLimit(segment))=="host_reserve");
  else assert(!CacheLimit(segment));
  room=11*G;
  gufo::ext::MemoryNeed plan{.weight_bytes=G, .buffer_bytes=G, .state_bytes=G/2,
                            .host_bytes=G, .growth_bytes=G/2, .error_bytes=G};
  if (!strict) {
    room=0;
    plan.weight_bytes=UINT64_MAX;
    Require(plan, false);
    Admit(0,0,0,0);
    assert(Add(UINT64_MAX,1)==0 && HostFits(UINT64_MAX,"test") && !queries);
    return;
  }
  auto denied = [](auto fn, std::string_view reason) {
    try { fn(); } catch (const Refusal& e) { assert(e.what()==reason); return; }
    assert(false);
  };
  auto joint = [](auto... args) {
    try { Admit(args...); }
    catch (const std::runtime_error&) { return; }
    assert(false);
  };
  Admit(G,G,G,G);
  joint(G,G+1,G,G);
  joint(G,G,G,G+1);
  joint(G,G,G+1,G);
  joint(G,0,G,G);
  joint(UINT64_MAX,G,G,G);
  assert(HostFits(3*G,"test") && !HostFits(3*G+1,"test"));
  Require(plan,true);
  Require(plan,false);
  for (auto field : {&plan.weight_bytes,&plan.buffer_bytes,&plan.state_bytes,&plan.growth_bytes}) {
    ++*field;
    denied([&]{Require(plan,true);},"device");
    --*field;
  }
  ++plan.host_bytes;
  denied([&]{Require(plan,true);},"host");
  --plan.host_bytes;
  room=0;
  denied([&]{Require(plan,false);},"host");
  room=11*G;
  outstanding=1;
  denied([&]{Require(plan,true);},"device");
  outstanding=0;
  plan.error_bytes.reset();
  denied([&]{Require(plan,true);},"invalid_plan");
  plan.error_bytes=G;
  plan.managed_bytes=1;
  denied([&]{Require(plan,true);},"invalid_plan");
  plan.managed_bytes=0;
  const auto saved_state=plan.state_bytes;
  plan.state_bytes=plan.growth_bytes=0;
  denied([&]{Require(plan,true);},"invalid_plan");
  plan.state_bytes=plan.growth_bytes=saved_state;
  plan.state_bytes=UINT64_MAX;
  denied([&]{Require(plan,true);},"overflow");
  denied([]{(void)Multiply(1ULL<<63,2);},"overflow");
  assert(!device && !managed && !pages);
  void* p=nullptr;
  assert(Pin(&p,3*G+1,23)==hipErrorOutOfMemory && !pin_calls);
  assert(Pin(&p,3*G,23)==hipSuccess && pin_calls==1);
  // The actual heap takes 2 MiB for a request of just above 1 MiB.
  constexpr U M=1ULL<<20;
  free_bytes=8*G+M+1;
  assert(AllocateDevice(&p,M+1)==hipErrorOutOfMemory && device==0);
  free_bytes=8*G+2*M;
  assert(AllocateDevice(&p,M+1)==hipSuccess && device==1);
  assert(strict68::Policy().credit==0);
  device=0;
  free_bytes=12*G;
}
"""

if __name__ == "__main__":
    clean = Path(sys.argv[1])
    port.apply = lambda dest: verify(dest, clean)
    baseline.apply = port
    baseline.TEST = baseline.TEST.replace(
        "int main(int argc, char**) {",
        CASES + "\nint main(int argc, char**) {\n  test_capacity(argc==1);")
    baseline.run(clean)
