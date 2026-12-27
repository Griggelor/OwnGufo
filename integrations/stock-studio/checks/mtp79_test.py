"""Run on the unmodified upstream pin. Usage: python checks/mtp79_test.py /path/to/gufo

Execute the actual transformed CPU fragments and both embedding bodies.
A serial C++ thread-index fixture replaces HIP and uses FP32 scale inputs.
Checks data movement, bounds, branch selection and accounting. Does not
qualify device compilation, HIP execution, speed or generated model tokens.
"""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from native79 import apply as overlay


def between(src, start, end):
    a = src.index(start)
    return src[a:src.index(end, a)]


def harness(clean):
    def load(leaf):
        name = overlay.mtp.BASE + leaf
        raw = (clean / name).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == overlay.FILES[name][0], name
        return overlay.transform(name, raw.decode())

    hdr = load("nemochonk_engine.hpp")
    cpp = load("nemochonk_engine.cpp")
    launch = load("hip/nemochonk_mega_misc.hip")
    hip = load("hip/nemochonk_kernels.hpp")
    draft = load("nemochonk_speculative.hpp")
    runner = load("nemochonk_runner.cpp")
    assert runner.index("Engine::Solo79 scope79") < runner.index("tree = st.executor->TryVerifyGreedyTree")
    assert runner.index("cost79.Settled();") < runner.index("feedback73.Finish(")
    assert cpp.count("if (cost79) cost79->BeginDraft();") == 2
    assert cpp.count("if (cost79) cost79->EndDraft();") == 2
    assert "direct79 ? hin.src[0] : lane_h_" in cpp
    for anchor in ("  verify_session_ = &s;", "  hipk::CopyRegions(st, hin);"):
        name = overlay.mtp.BASE + "nemochonk_engine.cpp"
        raw = (clean / name).read_text()
        try:
            overlay.transform(name, raw.replace(anchor, "  /* mutation */"))
        except (ValueError, RuntimeError):
            pass
        else:
            raise AssertionError("missing anchor allowed")
    cost = between(hdr, "  struct Cost79 {", "  /// Most MTP drafts")
    feedback = between(draft, "struct NanoFeedback73 {", "class NemoChonkSlot;")
    validate = between(cpp, "  static void Validate79(", "  void CopyTokens(")
    stage = between(cpp, "  static_assert(kMaxVerifyRows == hipk::kVerifyIds79);",
                    "  // The session's kept rows")
    embed = between(cpp, "  if (inline79) {", "  ApplyInputRows(s,")
    direct = between(cpp, "  const bool direct79 =", "  if (inputs) {")
    kernels = between(launch, "__global__ __launch_bounds__(256) void EmbedRowKernel(",
                      "// ---- MTP layer")
    ids = between(launch, "void EmbedVerify79(", "bool EmbedRows(")
    ids = ids.replace("EmbedVerifyKernel79<<<rows, 256, 0, s>>>", """(void)s;
  for (blockIdx.x = 0; blockIdx.x < rows; ++blockIdx.x)
    for (threadIdx.x = 255; threadIdx.x >= 0; --threadIdx.x)
      EmbedVerifyKernel79""")
    return r"""
#include <cassert>
#include <chrono>
#include <cstdio>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <stdexcept>
#include <string_view>
#include <vector>
#include <array>
#define __global__
#define __launch_bounds__(n)
using __half = float;
float __half2float(float x) {return x;}
using hipStream_t = int;
struct { int x; } blockIdx, threadIdx;
struct Config { static constexpr unsigned kVocab = 262144; };
namespace hipk {
struct MtpIds { static constexpr int kMax = 16; std::int32_t id[kMax]{}; };
struct Q8Matrix {const std::int8_t* qs; const float* d; int k, ldq;};
constexpr int kRowDim = 3072;
constexpr int kRowPer = 12;
""" + between(hip, "inline constexpr int kVerifyIds79", "/// out[t][0..k)") + kernels + ids + r"""
int old_calls = 0, copies = 0;
void EmbedQ8(int, const Q8Matrix& w, const int* ids, int rows, float* streams) {
  ++old_calls;
  for (blockIdx.x = 0; blockIdx.x < rows; ++blockIdx.x)
    for (threadIdx.x = 0; threadIdx.x < 256; ++threadIdx.x)
      EmbedRowKernel(w.qs, w.d, w.ldq, ids, streams, 3);
}
void CopyRegions(int, int) {++copies;}
}
int hipPeekAtLastError() {return 0;}
void Check(int, const char*) {}
struct Scratch {
""" + validate + r"""
  bool prefill = false;
  int* tokens;
  float* streams;
  int copies = 0;
  void CopyTokens(int, const int* src, int n) {
    ++copies;
    Validate79(src,n);
    std::memcpy(tokens, src, sizeof(int)*n);
  }
};
struct Engine {
  static constexpr int kMaxVerifyRows = 8;
""" + cost + r"""
  int stream_ = 0;
  int s = 0;
  int* verify_session_ = &s;
  void pass(Scratch& sc, const int* tokens_host, int rows, hipk::Q8Matrix token_embd_, bool follow) {
""" + stage + embed + r"""
  }
  bool direct(int n, bool inputs) {
    int st = 0, hin = 0;
""" + direct + r"""
    return direct79;
  }
};
""" + feedback + r"""
int main() {
  using namespace hipk;
  Engine e;
  Engine::Cost79 cost;
  cost.trace = NanoFeedback73::Measure();
  assert(e.solo79_ == nullptr);
  try {
    Engine::Solo79 guard(e, &cost);
    assert(e.solo79_ == &cost);
    { Engine::Solo79 nested(e, nullptr); assert(!e.solo79_); }
    assert(e.solo79_ == &cost);
    throw 7;
  } catch (int) {}
  assert(e.solo79_ == nullptr);
  constexpr int k = 3072, ld = 3136, vocab = 19;
  std::vector<std::int8_t> qs(ld*vocab);
  std::vector<float> d(vocab*k/32);
  for (int i=0;i<ld*vocab;++i) qs[i] = static_cast<std::int8_t>((i*71)%251 - 125);
  for (int i=0;i<vocab*k/32;++i) d[i] = static_cast<float>((i*31)%257 - 128)/512;
  Q8Matrix w{qs.data(),d.data(),k,ld};
  int src[8] = {18,0,17,13,0,8,2,18};
  for (int n=1;n<=8;++n) {
    std::vector<float> expected(n*3*k+2, -99), actual(expected);
    int old[10]{}, out[10]{};
    out[0] = out[n+1] = -1;
    Scratch a{false, old+1, expected.data()+1};
    Scratch b{false, out+1, actual.data()+1};
    e.pass(a, src, n, w, false);
    assert(a.copies == 1);
    {
      Engine::Solo79 active(e, &cost);
      e.pass(b, src, n, w, false);
      assert(cost.inline_ids && b.copies == 0);
    }
    assert(out[0] == -1 && out[n+1] == -1);
    assert(!std::memcmp(src, out+1, n*sizeof(int)));
    assert(actual.front() == -99 && actual.back() == -99);
    assert(!std::memcmp(expected.data(),actual.data(),actual.size()*sizeof(float)));
    for (int t=0;t<n;++t)
      for (int c=0;c<3;++c)
        for (int i=0;i<k;++i)
          assert(actual[1+(t*3+c)*k+i] == d[src[t]*(k/32)+i/32]*qs[src[t]*ld+i]);
    Engine::Solo79 active(e, &cost);
    b.prefill = true;
    e.pass(b,src,n,w,false);
    b.prefill = false;
    e.pass(b,src,n,w,true);
    e.verify_session_ = nullptr;
    e.pass(b,src,n,w,false);
    e.verify_session_ = &e.s;
    assert(b.copies==3);
    for (int invalid : {-1,262144}) {
      int bad[1] = {invalid};
      try {e.pass(b,bad,1,w,false); assert(false);} catch (const std::invalid_argument&) {}
    }
  }
  for (int width : {0,9}) {
    try {EmbedVerify79(0,w,nullptr,width,nullptr,nullptr);assert(false);} catch(const std::logic_error&) {}
  }
  int top[] = {0,262143};
  Scratch::Validate79(top,2);
  assert(!e.direct(1,false));
  {
    Engine::Solo79 active(e,&cost);
    assert(e.direct(1,false));
    assert(!e.direct(2,false));
    assert(!e.direct(1,true));
  }
  assert(copies == 3);
  NanoFeedback73 f;
  f.Start(true);
  for(int i=0;i<3;++i) {
    cost.BeginDraft();
    cost.BeginWait();
    cost.EndDraft();
  }
  assert(cost.depth == 3 && cost.draft >= cost.wait);
  cost.BeginVerify(4,2);
  cost.Settled();
  f.Finish(2,1,cost);
  cost.BeginVerify(4,2);
  cost.Report("unknown",2,1,1);
  Engine::Cost79 stop;
  stop.trace = cost.trace;
  f.Start(true);
  stop.BeginVerify(1,0);
  stop.Settled();
  f.Finish(0,0,stop);
}
"""


if __name__ == "__main__":
    clean = Path(sys.argv[1])
    import re
    import metrics79
    costs = (clean / overlay.mtp.BASE / "nemochonk_coupled.cpp").read_text()
    table = re.search(r"kPassCost\[\] = \{([^}]+)\}", costs)[1]
    assert tuple(map(float, re.findall(r"([0-9.]+)F", table))) == metrics79.PASS_COST
    assert float(re.search(r"kTreeCost = ([0-9.]+)F", costs)[1]) == metrics79.TREE_COST
    source = harness(clean)
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "mtp79"
        for mutation in (True, False):
            case = source.replace("dst[t] = args.id[t];", "dst[t] = args.id[0];") if mutation else source
            subprocess.run([os.environ.get("CXX", "g++"), "-std=c++20", "-O2", "-Wall", "-Wextra",
                            "-Wno-unknown-pragmas", "-Werror", "-x", "c++", "-", "-o", str(exe)],
                           input=case, text=True, check=True, timeout=60)
            for trace in ("0", "1"):
                run = subprocess.run([exe], cwd=tmp, capture_output=True, timeout=10, text=True,
                                     env={**os.environ, "OWNGUFO_TRACE73": trace})
                if mutation:
                    assert run.returncode and "memcmp(src, out+1" in run.stderr, run
                    break
                assert run.returncode == 0, run
                if trace == "0":
                    assert not run.stderr, run
                else:
                    lines = run.stderr.splitlines()
                    assert len(lines) == 3, run
                    assert lines[0].startswith("event=nano_cost79 source=tree proposed=2 accepted=1 rows=4 depth=3 ")
                    assert lines[0].endswith("mode=2 direct=0 inline_ids=1")
                    assert lines[1].startswith("event=nano_drafts source=tree proposed=2 accepted=1 ")
                    assert "proposed=0 accepted=0 rows=1 depth=0 " in lines[2]
    print("G79 MTP CPU fixture passed: widths 1..8, canaries, alternate, fallback, trace, mutation")
