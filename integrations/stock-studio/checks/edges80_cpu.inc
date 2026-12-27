// Host-only probe. The filter API returns a controlled result. The ordinary
// TopK path ends at TopKSmall, whose internal selection is outside this test.
#include <algorithm>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <string>

int fault;
std::string trace;
bool rejected;
namespace gufo::hip::strict68 { bool Enabled() { return true; } }
namespace C { constexpr unsigned kIdxTopK=2048, kIdxHeads=4, kIdxDim=128; }
// @limits
namespace hipk {
using hipStream_t = int;
struct TopKSplitScratch {};
template<class... A> bool TopKSmall(A...) { trace += "ordinary "; return true; }
template<class... A> void IndexerScoresMma(A...) { trace += "mma "; }
template<class... A> void IndexerScores(A...) { trace += "decode "; }
template<class... A> bool IndexerTopKFiltered(A...) { trace += "P "; return !rejected; }
template<class... A> bool IndexerTopKDecodeFiltered(A...) { trace += "D "; return !rejected; }
// Synthetic scratch requirement used only to force both sides of admission.
int TopKScratchBytes(int, int) { return 64; }
// @top
}

bool check(int p0, int rows, bool prompt, bool spare) {
  static float q[9*512], w[9*4], score[9*65548+16];
  static int sel[9*2048], count[9];
  const int n_kv = p0 + rows;
  struct {
    bool prefill;
    std::size_t score_floats, dense_rows{}, filtered_rows{}, fallback_rows{}, identity_rows{};
    float *iq=q, *iw=w, *score;
    int *sel, *count, tree_mode=0;
  } sc{prompt, std::size_t((n_kv+3)/4*4*rows + (spare ? 16 : 15))};
  sc.score=score; sc.sel=sel; sc.count=count;
  int st=0, w_scale=1;
  struct { int idx; } m{};
  trace.clear();
  // @route

  // Oracle uses the last position BEFORE each switch. Crossing a threshold
  // inside the group does not change the decision at its starting position.
  const bool attempt = prompt ? p0 > 49151 : p0 > 65535 && rows >= 3 && rows < 9;
  const bool dense = !attempt || rejected;
  std::string want = attempt ? (prompt ? "P " : "D ") : "";
  if (dense) {
    want += prompt ? "mma " : "decode ";
    want += spare && p0 > 16383 && rows < 9
        ? "TopKSplitHistKernel TopKSplitPickKernel TopKSplitCollectKernel TopKSplitFinishKernel "
        : "ordinary ";
  }
  const auto b = std::size_t(rows);
  if (trace == want && sc.filtered_rows == (prompt && !dense ? b : 0)
      && sc.dense_rows == (prompt && dense ? b : 0)
      && sc.fallback_rows == (prompt && attempt && rejected ? b : 0))
    return true;
  std::cerr << "route mismatch p=" << p0 << " B=" << rows << " prompt=" << prompt
            << " spare=" << spare << " rejected=" << rejected
            << " expected=" << want << " actual=" << trace << '\n';
  return false;
}

int main(int, char** argv) {
  fault = std::atoi(argv[1]);
  for (int edge : {16384, 49152, 65536})
    for (int p : {edge-1, edge, edge+1})
      for (int rows : {1,2,3,4,8,9})
        for (bool prompt : {false,true})
          for (bool spare : {false,true})
            for (bool fail : {false,true}) {
              rejected = fail;
              if (!check(p,rows,prompt,spare)) return 1;
            }
}
