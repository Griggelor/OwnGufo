#include <array>
#include <chrono>
#include <thread>
#include <bit>
#include <cstdio>
#include <stdexcept>
#include <string_view>
#include <vector>

namespace {
constexpr int V96 = 262144, K96 = 3072, LD96 = Q8RowStride(K96);
constexpr int Rounds96 = 5, Rows96 = 3, Span96 = 4 * V96;
static_assert(kGemvWaves * kWave == 256 && LD96 == 3328);
static_assert(sizeof(float) == 4 && sizeof(__half) == 2);

void need96(bool ok, const char* message) {
  if (!ok) throw std::runtime_error(message);
}
void hip96(hipError_t code) {
  if (code != hipSuccess) {
    std::fprintf(stderr, "HEAD96 HIP %d\n", static_cast<int>(code));
    throw std::runtime_error("HIP call failed");
  }
}
template<class T> struct Buffer96 {
  T* ptr{};
  explicit Buffer96(std::size_t count) {
    hip96(hipMalloc(reinterpret_cast<void**>(&ptr), sizeof(T) * count));
  }
  Buffer96(const Buffer96&) = delete;
  ~Buffer96() { (void)hipFree(ptr); }
};
struct Event96 {
  hipEvent_t ev{};
  Event96() { hip96(hipEventCreate(&ev)); }
  Event96(const Event96&) = delete;
  ~Event96() { (void)hipEventDestroy(ev); }
};

__global__ void fill96(std::int8_t* qs, __half* d) {
  const int row = blockIdx.x;
  for (int c = threadIdx.x; c < LD96; c += 256) {
    unsigned v = unsigned(row) * 0x9e3779b9u + unsigned(c) * 0x85ebca6bu;
    v = (v ^ (v >> 16)) * 0x7feb352du;
    int q = int((v ^ (v >> 15)) & 255u) - 128;
    // The first and last vocabulary items have independently known answers.
    if (row == 0) q = int(c == 0);
    if (row == V96 - 1) q = -int(c == K96 - 1);
    qs[row * LD96 + c] = static_cast<std::int8_t>(c < K96 ? q : 99);
  }
  if (threadIdx.x < K96 / 32) {
    const unsigned f = (unsigned(row) * 17u + threadIdx.x * 31u) % 1009u;
    d[row * (K96 / 32) + threadIdx.x] = __float2half(
        row == 0 || row == V96 - 1 ? 1.f : float(1u + f) / 65536.f);
  }
}

using Bits96 = std::vector<std::uint32_t>;
int differences96(const Bits96& ref, const Bits96& got) {
  int count = 0;
  for (int i = 0; i < Rows96 * V96; ++i) count += ref[i] != got[i];
  return count;
}
void validate96(const Bits96& got) {
  for (int r = 0; r < Rows96; ++r) {
    const auto* row = got.data() + r * V96;
    need96(std::bit_cast<float>(row[0]) == float(r + 1) &&
           std::bit_cast<float>(row[V96 - 1]) == float(r + 4), "anchor mismatch");
    for (int i = 0; i < V96; ++i)
      need96(std::isfinite(std::bit_cast<float>(row[i])), "missing or nonfinite logit");
  }
  for (int i = Rows96 * V96; i < Span96; ++i)
    need96(got[i] == 0xffffffffu, "fourth row modified");
}

struct Times96 {
  std::array<float, 2 * Rounds96> a{}, b{};
};

Times96 run96() {
  int devices = 0, selected = -1;
  hip96(hipGetDeviceCount(&devices));
  for (int i = 0; i < devices; ++i) {
    hipDeviceProp_t prop{};
    hip96(hipGetDeviceProperties(&prop, i));
    const std::string_view arch(prop.gcnArchName);
    if (arch.substr(0, arch.find(':')) == "gfx1151" && prop.warpSize == kWave) {
      selected = i;
      break;
    }
  }
  need96(selected >= 0, "gfx1151 Wave32 required");
  hip96(hipSetDevice(selected));

  Buffer96<std::int8_t> qs(V96 * LD96);
  Buffer96<__half> d(V96 * (K96 / 32));
  Buffer96<float> x(Rows96 * K96), y(4 * Span96);
  std::array<Event96, 4> start, end;
  std::vector<float> input(Rows96 * K96);
  for (int r = 0; r < Rows96; ++r) {
    for (int c = 0; c < K96; ++c)
      input[r * K96 + c] = float(((c * 337 + r * 283) % 997) - 498) / 357.f;
    input[r * K96] = float(r + 1);
    input[(r + 1) * K96 - 1] = -float(r + 4);
  }
  hip96(hipMemcpy(x.ptr, input.data(), input.size() * sizeof(float), hipMemcpyHostToDevice));
  fill96<<<V96, 256>>>(qs.ptr, d.ptr);
  hip96(hipGetLastError());
  hip96(hipDeviceSynchronize());

  const dim3 grid(1, V96 / (kGemvWaves * 2));
  Times96 times;
  Bits96 ref(Span96), got(Span96);
  for (int round = -1; round < Rounds96; ++round) {
    // Separate poisoned destinations. No host reads or uploads inside ABBA.
    hip96(hipMemsetAsync(y.ptr, 0xff, 4 * Span96 * sizeof(float), nullptr));
    for (int j = 0; j < 4; ++j) {
      float* out = y.ptr + j * Span96;
      hip96(hipEventRecord(start[j].ev, nullptr));
      if (j == 0 || j == 3)
        GemvQ8Kernel<4, 2, kGemvWaves, false><<<grid, 256>>>(
            qs.ptr, d.ptr, V96, K96, LD96, x.ptr, K96, out, V96, Rows96,
            static_cast<int>(Epilogue::kStore));
      else
        GemvQ8Kernel<3, 2, kGemvWaves, true><<<grid, 256>>>(
            qs.ptr, d.ptr, V96, K96, LD96, x.ptr, K96, out, V96, Rows96,
            static_cast<int>(Epilogue::kStore));
      hip96(hipEventRecord(end[j].ev, nullptr));
      hip96(hipGetLastError());
    }
    hip96(hipEventSynchronize(end[3].ev));
    for (int j = 0; j < 4; ++j) {
      if (round >= 0) {
        float ms = 0;
        hip96(hipEventElapsedTime(&ms, start[j].ev, end[j].ev));
        need96(ms > 0 && std::isfinite(ms), "invalid GPU timing");
        if (j == 0 || j == 3) times.a[2 * round + int(j == 3)] = ms;
        else times.b[2 * round + int(j == 2)] = ms;
      }
      hip96(hipMemcpy(got.data(), y.ptr + j * Span96, Span96 * sizeof(float),
                      hipMemcpyDeviceToHost));
      validate96(got);
      if (round < 0 && j == 0) ref = got;
      need96(differences96(ref, got) == 0, "bit mismatch");
      if (round < 0 && j == 1) {
        got[Rows96 * V96 - 1] ^= 1u;
        need96(differences96(ref, got) == 1, "undetected mutation");
      }
    }
  }
  // Keep the buffers observable by Windows performance counters even on
  // fast machines. All HIP event pairs and result checks are finished.
  std::this_thread::sleep_for(std::chrono::milliseconds(2000));
  return times;
}
}  // namespace

int main(int argc, char** argv) try {
  if (argc != 2) return 2;
  const std::string_view arg(argv[1]);
  if (arg == "--check-install") {
    std::puts("HEAD96 READY");
    return 0;
  }
  if (arg != "--run") return 2;
  const auto times = run96();
  std::printf("{\"marker\":\"OWNGUFO_HEAD96_GFX1151_ABBA_V1\",\"arch\":\"gfx1151\","
              "\"vocab\":%d,\"k\":%d,\"rows\":%d,\"block\":256,\"rounds\":%d,\"warmup\":4,"
              "\"checked\":%d,\"mismatches\":0,\"mutation\":true,\"a_ms\":[",
              V96, K96, Rows96, Rounds96, Rows96 * V96);
  for (int j = 0; j < 2 * Rounds96; ++j) std::printf("%s%.9g", j ? "," : "", times.a[j]);
  std::printf("],\"b_ms\":[");
  for (int j = 0; j < 2 * Rounds96; ++j) std::printf("%s%.9g", j ? "," : "", times.b[j]);
  std::puts("]}");
  return 0;
} catch (const std::exception& e) {
  std::fprintf(stderr, "HEAD96 failed: %s\n", e.what());
  return 1;
}
