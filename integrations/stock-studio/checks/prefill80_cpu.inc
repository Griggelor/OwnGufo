// CPU simulation: run production submission and fallback loops, substitute
// the HIP launches and queue a real host copy only when the stream drains.
#include <algorithm>
#include <cassert>
#include <cstdlib>
#include <cstring>
#include <cstdio>
#include <stdexcept>
#include <cstdint>
#include <memory>
#include <vector>
using hipStream_t = int;
using hipError_t = int;
using __half = short;
struct uint2 { unsigned x, y; };
constexpr int hipSuccess = 0, hipMemcpyDeviceToHost = 2;
bool strict = true;
namespace gufo::hip::strict68 { bool Enabled() { return strict; } }
int fault, copies, syncs, launches, pstart, mode;
bool alias_slot, wrong_replay, skip_drain, stale_copy;
int fail_launch=2, fail_copy=1;
struct Transfer { void* dst; const void* src; std::size_t n; } pending;
int stage;
int hipPeekAtLastError() { return launches == fail_launch && fault == stage; }
int hipMemcpyAsync(void* dst, const void* src, std::size_t n, int kind, int stream) {
  assert(!pending.n && kind == 2 && stream == 17 && n && n <= 512);
  pending = {dst, src, n};
  ++copies;
  return fault == 5 && copies == fail_copy;
}
int hipStreamSynchronize(int stream) {
  assert(stream == 17);
  if (!pending.n) {
    ++syncs;
    return 0;
  }
  std::memcpy(pending.dst, pending.src, pending.n);
  pending = {};
  ++syncs;
  return fault == 6 && copies == fail_copy;
}
void Check(int code, const char* msg) {
  assert(!pending.n);
  if (code) throw std::runtime_error(msg);
}
struct C { static constexpr int kIdxDim = 128, kIdxHeads = 4, kIdxTopK = 2048; };
constexpr int kFilterPromptFrom = 49152;
int cur, length;
bool overflow(int row) {
  return mode == 1 || (mode == 2 && row % 7 == 1) || (mode == 3 && row == 0);
}
// Do not touch the large backing allocations used only for pointer arithmetic.
auto q = std::make_unique_for_overwrite<float[]>(33024 * 512);
auto choices = std::make_unique_for_overwrite<int[]>(33024 * 2048);
std::vector<float> weights(33024 * 4), storage(9000000);
std::vector<int> counts(33024);
namespace hipk {
// @header
constexpr int kFilterSplits = 16, kMaxKeys = 2048;
void IndexerScoreMmaSampleKernel(const float* iq, const float* iw, float,
   const short*, int, int, int nr, float* sample, int) {
  assert(iq == q.get() + cur*512 && iw == weights.data() + cur*4);
  assert(sample == storage.data() + 16384 && nr == length);
  ++launches;
  stage = 1;
}
void TopKThresholdKernel(float*, int, int, int, unsigned* lb, unsigned* cnt, unsigned* flag) {
  assert(cnt == lb + 1024 && flag >= lb + 9216 && flag < lb + 16384);
  stage = 2;
  *flag = 0;
}
void IndexerScoreMmaFilterKernel(const float*, const float*, float,
   const short*, int kv, int pos, int nr, unsigned*, uint2*, int,
   unsigned* cnt, unsigned* flag) {
  stage = 3;
  assert(pos == pstart + cur && kv == pos + nr && nr == length);
  cnt[0] = cnt[nr * 16 - 1] = 5u;
  if (overflow(cur / (pstart >= 393216 ? 256 : 512))) *flag = 1;
}
template<int S>
void TopKCandKernel(uint2*, int, unsigned*, unsigned* flag, int, int,
                    int* sel, int* count) {
  stage = 4;
  assert(sel == choices.get() + cur*2048 && count == counts.data() + cur);
  std::fill_n(count, length, *flag ? -2 : 1);
}
// @dispatch
}  // namespace hipk
struct Scratch {
  // @stats
  bool prefill = true;
  std::size_t dense_rows{}, fallback_rows{}, filtered_rows{}, identity_rows{}, score_floats{};
  float *iq = q.get(), *iw = weights.data(), *score = storage.data();
  int *sel = choices.get(), *count = counts.data();
} sc;
struct { const short* idx = nullptr; } m;
void run(int p0, int rows) {
  int st = 17;
  float w_scale = 1;
  auto run_dense = [&](int start, int end) {
    assert(!pending.n);
    std::fill_n(storage.data() + 16256, 128, -1.0f); // dense clobbers device flags
    std::fill(counts.begin()+start, counts.begin()+end, 2);
    sc.dense_rows += end-start;
  };
  // @reset
  // @loop
  if (p0 == 49152 && rows == 4096 && mode == 2 && strict) {
    // @trace
  }
}
void test(int pos, int rows, bool enabled, bool small) {
  if (enabled && !small)
    unsetenv("OWNGUFO_PREFILL80");  // default as shipped
  else
    setenv("OWNGUFO_PREFILL80", enabled ? "1" : "0", 1);
  pstart = pos;
  copies = syncs = launches = 0;
  std::fill_n(counts.data(), rows+1, 0);
  sc.score_floats = small ? 16384 + 511*16384 : storage.size();
  run(pos, rows);
  const int width = pos >= 393216 ? 256 : 512;
  int groups = 0, sent = 0, fallback = 0, failed = 0, expected_sync = 0;
  for (int i = 0; i < rows && pos >= 49152; i += width) {
    const int nr = std::min(width, rows - i);
    const int sample = pos+i >= 655360 ? 40960 : pos+i >= 393216 ? 32768 :
                       pos+i >= 196608 ? 24576 : 16384;
    const bool accepted = sc.score_floats >= 16384u + nr * sample;
    const bool redo = !accepted || overflow(groups);
    if (accepted) {
      if (!strict || !enabled || sent == 0 || groups % 128 == 0) ++expected_sync;
      ++sent;
      if (redo) ++failed;
    }
    if (redo) fallback += nr;
    for (int j=i; j<i+nr; ++j) assert(counts[j] == (redo ? 2 : 1));
    ++groups;
  }
  assert(!pending.n && !counts[rows] && copies == syncs && launches == sent);
  assert(syncs == expected_sync);
  assert(sc.dense_rows == fallback && sc.fallback_rows == fallback);
  assert(sc.filtered_rows == (groups ? rows-fallback : 0));
  const auto& f = sc.filter80;
  if (strict) {
    assert(f.enabled == enabled && f.groups == groups && f.submitted == sent);
    assert(f.rejected == groups-sent && f.overflows == failed && f.checks == syncs);
  }
}
int main(int argc, char** argv) {
  assert(argc == 2);
  alias_slot = argv[1][0] == 'a';
  wrong_replay = argv[1][0] == 'r';
  skip_drain = argv[1][0] == 'd';
  stale_copy = argv[1][0] == 's';
  for (bool on : {false,true})
    for (mode=0; mode<4; ++mode)
      for (int pos : {49151,49152,65535,129000,196607,393216,655360})
        for (int n : {1,255,256,257,511,512,513,1535,4096,32768,33023})
          for (bool small : {false,true}) test(pos,n,on,small);
  strict = false;
  mode = 2;
  test(49152,4096,true,false);
  strict = true;
  for (fault=1; fault<=6; ++fault) {
    bool threw = false;
    try { test(49152,4096,true,false); }
    catch (const std::runtime_error&) { threw = true; }
    if (fault <= 4) assert(stage == fault && launches == 2);
    assert(threw && !pending.n && copies == (fault > 4 ? 1 : 0) && syncs == 1 && sc.dense_rows == 0);
  }
  // At >=393216 positions a window has 128 groups of 256. Succeed
  // on the first window (including a dense retry that poisons the header).
  // Fail on group 129 or its copy/wait. Never count that window as checked.
  fail_launch = 129;
  fail_copy = 2;
  for (int which = 1; which <= 6; ++which) {
    mode = 3;  // slot zero of the first window overflows
    fault = which;
    bool threw = false;
    try { test(393216,33023,true,false); }
    catch (const std::runtime_error&) { threw = true; }
    if (which <= 4) assert(stage == which);
    assert(threw && !pending.n && launches == 129 && syncs == 2);
    assert(copies == (which > 4 ? 2 : 1));
    assert(sc.filter80.checks == 1 && sc.filter80.submitted == 128);
    assert(sc.filter80.overflows == 1 && sc.dense_rows == 256);
    assert(sc.filtered_rows == 127*256 && sc.fallback_rows == 256);
    // New host invocation on the same buffers after the simulated drain.
    // No claim that a real HIP error permits continuing a GPU session.
    fault = mode = 0;
    std::fill_n(sc.overflow80,128,1u);
    test(393216,33023,true,false);
    assert(sc.filter80.submitted == 129 && sc.filter80.checks == 2);
    assert(!sc.filter80.overflows && sc.filtered_rows == 33023);
  }
}
