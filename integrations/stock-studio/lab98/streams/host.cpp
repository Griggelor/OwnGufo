#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <optional>
#include <span>
#include <stdexcept>
#include <utility>
#include <vector>
#include "src/models/nemochonk_nano/nemochonk_config.hpp"

using hipStream_t = const int*;
using hipError_t = int;
constexpr int hipSuccess=0, hipMemcpyDeviceToHost=2;
int main_queue, side_queue, attempts, fail, buffers, queries, signature;
int status() { return ++attempts == fail; }
namespace gufo::hip::strict68 {
int Device(unsigned** p, std::size_t n) {
  assert(n==3*sizeof(unsigned));
  if (status()) return 1;
  *p=new unsigned[3]; ++buffers; return 0;
}
}
int hipFree(unsigned* p) { assert(buffers==1); delete[] p; --buffers; return 0; }
int hipStreamSynchronize(hipStream_t) { return status(); }
int hipStreamQuery(hipStream_t s) {
  assert(s==(queries ? &main_queue : &side_queue)); ++queries;
  return 1; // not-ready is intentionally ignored by StreamsConcurrent
}
int hipMemsetAsync(unsigned* p, int v, std::size_t n, hipStream_t s) {
  assert(s==&main_queue); std::memset(p,v,n); return status();
}
int hipMemcpyAsync(unsigned* dst, unsigned* p, std::size_t n, int kind, hipStream_t s) {
  assert(s==&main_queue && kind==2 && queries==2); std::memcpy(dst,p,n); return status();
}
void ProbeWaitKernel(hipStream_t s, unsigned* p, int spins) {
  assert(s==&side_queue && spins==(p ? 32768 : 0));
}
void ProbeSignalKernel(hipStream_t s, unsigned* p, int spins) {
  assert(s==&main_queue && spins==(p ? 32768 : 0));
  if (p) for (int i=0;i<3;++i) p[i]=(signature>>i)&1;
}
// PROBE
struct Verify {
  struct Cost { int carry87{}, saved87{}; bool skip81{}; };
  struct Engine { Cost* solo79_; };
  struct Shared {
    Engine e;
    std::vector<int> pending_;
    int calls{};
    void SettleAll() { ++calls; }
    Engine& engine() { return e; }
  };
  bool pending_{};
  void handoff(Shared* shared_, bool top_ready81, Cost* cost87) {
    // CARRY
  }
};
void probe() {
  assert(!StreamsConcurrent(nullptr,&side_queue));
  assert(!StreamsConcurrent(&main_queue,nullptr));
  assert(!StreamsConcurrent(&main_queue,&main_queue));
  assert(!attempts);
  for(signature=0;signature<8;++signature) {
    attempts=queries=0;
    assert(StreamsConcurrent(&main_queue,&side_queue)==(signature==3));
    assert(!buffers && queries==2 && attempts==8);
  }
  signature=3;
  for(fail=1;fail<=8;++fail) {
    attempts=queries=0;
    assert(!StreamsConcurrent(&main_queue,&side_queue));
    assert(!buffers && attempts>=fail);
  }
  for(int mode=0;mode<16;mode++) {
    const bool carry=mode&1, top=mode&2, local=mode&4, remote=mode&8;
    Verify::Cost cost{int(carry)};
    Verify::Shared shared{{&cost},{},0};
    if(remote) shared.pending_.push_back(1);
    Verify runner{local};
    runner.handoff(&shared,top,&cost);
    const bool skip=(top || carry) && !local && !remote;
    assert(shared.calls==!skip && !cost.carry87);
    assert(cost.saved87==(skip && carry) && cost.skip81==(skip && !carry));
    runner.handoff(&shared,false,&cost);
    assert(shared.calls==int(!skip)+1);
  }
  std::puts("K07: 3 stream guards, 8 handshake signatures, 8 injected failures, 16 carry controls");
}

using hipGraph_t = int*;
using hipGraphExec_t = int*;
constexpr int hipStreamCaptureModeThreadLocal=1;
int capture_fail, graphs, instances, capturing;
int *operation, *destination;
void EmitGraphDispatch(auto...) {}
int hipStreamBeginCapture(hipStream_t, int mode) {
  assert(!capturing && mode==1);
  if (capture_fail==1) return 1;
  capturing=1; return 0;
}
int hipStreamEndCapture(hipStream_t, hipGraph_t* graph) {
  assert(capturing); capturing=0;
  *graph=operation; ++graphs; return capture_fail==2;
}
int hipGraphInstantiate(hipGraphExec_t* inst, hipGraph_t graph, auto, auto, int) {
  *inst=graph; ++instances; return capture_fail==3;
}
int hipGraphLaunch(hipGraphExec_t inst, hipStream_t) {
  if (capture_fail==4) return 1;
  destination=inst; return 0;
}
int hipGraphDestroy(hipGraph_t) { assert(graphs==1); --graphs; return 0; }
int hipGraphExecDestroy(hipGraphExec_t) { assert(instances==1); --instances; return 0; }
// GRAPH
void graph() {
  using namespace gufo::hip::detail;
  int row_a{}, row_b{};
  const HipGraphCaptureKey first{1,4}, changed_owner{2,4}, changed_path{1,5};
  HipGraphDecodeExecutor g;
  assert(!g.Launch(&main_queue,first));
  operation=&row_a;
  assert(g.TryCapture(&main_queue,first,[]{}));
  // A stale alias is observable without dereferencing any invalid address.
  operation=&row_b;
  assert(g.Launch(&main_queue,first) && destination==&row_a && destination!=operation);
  for(auto next:{changed_owner,changed_path}) {
    assert(!g.IsCapturedFor(next) && !g.Launch(&main_queue,next));
    assert(!g.TryCapture(&main_queue,next,[]{std::abort();}));
  }
  g.Reset();
  assert(g.TryCapture(&main_queue,changed_owner,[]{}));
  assert(g.Launch(&main_queue,changed_owner) && destination==&row_b);
  capture_fail=4;
  assert(!g.Launch(&main_queue,changed_owner));
  assert(g.IsCaptured()); // caller must handle the error
  g.Reset();
  for (capture_fail=1; capture_fail<=3; ++capture_fail) {
    HipGraphDecodeExecutor broken;
    assert(!broken.TryCapture(&main_queue,first,[]{}));
    broken.Reset();
    assert(!broken.IsEnabled() && !capturing && !graphs && !instances);
  }
  capture_fail=0;
  try { g.TryCapture(&main_queue,first,[]{throw std::runtime_error("cancel");}); std::abort(); }
  catch(const std::runtime_error&) {}
  assert(g.IsEnabled() && !capturing && !graphs && !instances);
  assert(g.TryCapture(&main_queue,first,[]{}));
  std::puts("K10: stale address reproduced, 2 identity guards, reset, 4 HIP failures, capture exception");
}

namespace staging {
using Error=std::runtime_error;
// STRIDE
// RECORDS
struct Memory {
  std::vector<std::uint32_t> words;
  explicit Memory(std::size_t bytes):words(bytes/4) {}
  std::size_t size() const { return 4*words.size(); }
  void* data() { return words.data(); }
  void ToDevice(std::size_t offset,std::size_t n) { assert(offset+n<=size()); }
};
struct PlanTest {
  // CALL
  Memory a{kABytes}, c{kCBytes}, arena{24u<<20};
  std::size_t arena_used{};
  std::vector<Matrix> matrices;
  std::vector<std::int16_t> q;
  // UPLOAD
  // PACK
};
void test() {
  constexpr int n=gufo::models::nemochonk::Config::kEmbd, k=2*n;
  static_assert(n==3072);
  static_assert(ActStride(n)==3136 && ActStride(gufo::models::nemochonk::Config::kDenseFf)==12352);
  PlanTest engine;
  std::vector<std::int8_t> codes(n*k);
  std::vector<float> scales(n*k/32,1.0f);
  codes[1]=1; // first projection output is x[1] for the FP32-input reference
  const auto id=engine.Upload(n,k,codes,scales);
  assert(engine.arena_used==20054016);
  try { engine.Upload(n,k,codes,scales); std::abort(); }
  catch(const Error&) {}
  std::array<float,k> x{};
  x[0]=1;
  PlanTest::Call call{id,x.data(),1,nullptr};
  auto groups=engine.Plan(std::span(&call,1));
  assert(groups.size()==1 && groups[0].size()==1);
  Job& j=groups[0][0];
  assert(j.p->kp==4 && j.p->kc==3 && j.parts==3);
  assert(j.AWords()*4==417792 && j.CWords()*4==98304);
  engine.Pack(j,x.data());
  const auto original=engine.a.words;
  const auto factors=j.scales;
  for(float sign : {-1.0f,1.0f}) {
    x[1]=sign*0x1p-17f;
    float dot=0;
    for(int t=0;t<k;++t) dot+=x[t]*codes[t]*scales[t/32];
    assert(dot==x[1] && dot!=0);
    engine.Pack(j,x.data());
    assert(engine.a.words==original && factors==j.scales);
    x[1]=sign*0x1p-14f;
    engine.Pack(j,x.data());
    assert(engine.a.words!=original);
  }
  std::printf("R05: eh_proj arena=%zu A=%zu C=%zu, 2 FP32 changes lost, 2 detected\n",
              engine.arena_used,j.AWords()*4,j.CWords()*4);
}
}
int main() {
  probe(); graph();
  assert(!capturing && !graphs && !instances);
  staging::test();
}
