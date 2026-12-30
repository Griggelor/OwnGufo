// One host thread interleaves suspended lanes. It cannot prove GPU memory ordering.
#include "lanes.inc"
#include <numeric>
#define __device__
#define __global__
#define __shared__ static
#define __launch_bounds__(...)
#define __HIP_MEMORY_SCOPE_AGENT 0
#define __hip_atomic_fetch_add(x,v,a,b) __atomic_fetch_add(x,v,a)
template<class T> T __hip_atomic_load(T* x, int, int) { return *x; }
struct float4 { float x,y,z,w; };
static float __shfl_xor(float a, int d, int width) {
  return std::bit_cast<float>(__shfl_xor(std::bit_cast<unsigned>(a),d,width));
}
#include "kernel.inc"
static NearRules rules;
static CoupledScratch sc;
static NearRow out[kCoupledMaxRows];
static std::vector<float> logits(2*kN);
static bool old;
static int vocab, expected_sync;
static void kernel() {
  if (old) Original(logits.data(),kN,vocab,rules,&sc,out);
  else CollectNearKernel(logits.data(),kN,vocab,rules,&sc,out);
  stop[threadIdx.x] = Done;
}
#include "schedule.inc"

int main() {
  static_assert(threads == kThreads && kBlocks == 128);
  std::mt19937 rng(86);
  int cases=0;
  std::vector<int> order(kBlocks);
  std::iota(order.begin(), order.end(), 0);
  for (const int count: {1,2,47,1023,1024,1025,7000,0}) {
    vocab = count == 47 ? 130001 : kN;
    const int row = cases % 4;
    blockIdx.y = row;
    const int from = row % 2;
    const float inv = (count == 47 || count == 1025) ? 0.75f : 0.f;
    rules.r[row] = {.row=static_cast<unsigned>(from), .window=-5.0f, .inv_t=inv};
    std::fill(logits.begin(),logits.end(),1000.f);
    auto* x = logits.data()+kN*from;
    std::fill(x,x+vocab,-INFINITY);
    std::vector<int> ids(vocab);
    std::iota(ids.begin(),ids.end(),0);
    std::shuffle(ids.begin(),ids.end(),rng);
    for (int i=0; i<count; ++i) x[ids[i]] = i<2 ? 10.f : 5.f;
    x[ids[count]] = NAN;
    if (count) x[ids[count+1]] = std::nextafter(5.f,0.f);
    const float peak = count ? 10.f : -INFINITY;
    const int sentinel = -101;
    std::shuffle(order.begin(),order.end(),rng);
    NearRow reference;
    for (int arm=0; arm<2; ++arm) {
      old = arm==0;
      sc.row_max[row]=peak;
      out[row].count=sentinel;
      out[row].mass=-111;
      for(int part=0;part<kBlocks;++part) {
        expected_sync = (old || inv>0) ? (part==kBlocks-1 ? 5 : 3) : 1;
        block(order[part]);
        if (part != kBlocks-1) {
          assert(out[row].count == sentinel);
          assert(sc.done_pick[row] == static_cast<unsigned>(part+1));
        }
      }
      assert(sc.near_n[row]==0 && sc.done_pick[row]==0);
      assert(out[row].count==count && out[row].max==peak);
      if (!inv) assert(out[row].mass==0);
      if (old) reference=out[row];
      else {
        const auto& got=out[row];
        assert(got.mass==reference.mass && got.max==reference.max);
        std::vector<bool> seen(vocab);
        for(int i=0;i<std::min(count,kNearCap);++i) {
          const int id=got.ids[i];
          assert(id>=0 && id<vocab && !seen[id] && x[id]>=5.f);
          seen[id]=true;
          assert(id==reference.ids[i] && got.values[i]==x[id] &&
                 got.values[i]==reference.values[i]);
        }
      }
    }
    ++cases;
  }
  std::cout << cases << " paired rows, " << 2*kBlocks*cases
            << " blocks; counters, barriers, mass, overflow and ids PASS\n";
}
