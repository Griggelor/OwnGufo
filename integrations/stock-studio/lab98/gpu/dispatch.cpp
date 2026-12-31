// Dispatch-only K04/K08 probes. The launches below collect signatures.
using __half = unsigned short;
constexpr int kGemvWaves = 8, kQ8TailCols = 3072;
int Blocks(int n, int size) { return (n + size - 1) / size; }
struct dim3 {
  int x, y;
  dim3(int a, int b) : x(a), y(b) {}
};
int lanes, blockRows, cells;
bool exact;
template<int Tokens, int Rows, int Waves, bool Exact, int K, bool Tail=false, int Ahead=0>
void GemvQ8Kernel(const std::int8_t*, const __half*, int, int, int, const float*, int,
                  float*, int, int, int) {
  lanes = Tokens;
  blockRows = Rows*Waves;
  exact = Exact;
}

struct WaitBound { int* gave_up; };
int launches, syncs, overflow, trace, split;
constexpr int hipSuccess = 0, hipMemcpyDeviceToHost = 1;
int hipMemcpyAsync(std::uint32_t* p, void*, int, int, int) { *p = overflow; return 0; }
int hipStreamSynchronize(int) { ++syncs; return 0; }
template<bool F, int Size> void TraceIndex79(int) { trace = Size; }
void IndexerScoreDecodeSampleKernel(auto...) { ++launches; }
void TopKThresholdKernel(auto...) { ++launches; }
template<int N> void IndexerScoreDecodeMmaFilterKernel(auto...) { ++launches; }
template<int N> void TopKCandKernel(auto...) { ++launches; }
void AttentionSplitCombineKernel(auto...) { ++split; }
void AttentionKernel(auto...) { --split; }
