// hipcc -std=c++20 -O3 -ffp-contract=off --offload-arch=gfx1151 mtp83.hip -o mtp83.exe
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <hip/hip_runtime.h>
#include "suite83.hpp"

namespace mtp83 {
// Exactly one Wave32. The winner and the decision to continue stay on the
// device. No CPU read, device child launch or queue polling between heads.
extern "C" __global__ void MtpChain83(Job job, Packet *output) {
  __shared__ Entry candidates[32];
  __shared__ Row row;
  __shared__ Cursor cursor;
  __shared__ int active;
  const int lane = threadIdx.x;
  if (lane == 0) {
    cursor = Cursor{job.token, 1, 0, 0};
    active = cursor.begin(job);
    *output = Packet{};
  }
  __syncthreads();
  while (active) {
    candidates[lane] = entry(job, cursor.token, job.step + cursor.count, lane);
    if (lane == 0)
      row.input = cursor.token;
    __syncthreads();
    const int rank = rank_of(candidates, lane);
    if (rank < 8) {
      row.ids[rank] = candidates[lane].id;
      row.scores[rank] = candidates[lane].score;
    }
    __syncthreads();
    if (lane == 0) {
      output->rows[cursor.count] = row;
      active = cursor.advance(job, row) && cursor.begin(job);
    }
    __syncthreads();
  }
  if (lane == 0) {
    output->epoch = job.epoch;
    output->step = job.step;
    output->count = cursor.count;
    output->error = cursor.error;
  }
}

void checked(hipError_t code, const char *phase) {
  if (code != hipSuccess) {
    std::fprintf(stderr, "mtp83 %s HIP=%d\n", phase, static_cast<int>(code));
    throw std::runtime_error("HIP");
  }
}

struct Workspace {
  Packet *device = nullptr;
  Workspace() {
    checked(hipMalloc(reinterpret_cast<void **>(&device), sizeof(Packet)), "allocate");
  }
  Workspace(const Workspace &) = delete;
  Workspace &operator=(const Workspace &) = delete;
  ~Workspace() {
    if (device)
      (void)hipFree(device);
  }
  void close() {
    Packet *p = device;
    device = nullptr;
    checked(hipFree(p), "free");
  }
  Packet operator()(const Job &job) {
    hipLaunchKernelGGL(MtpChain83, dim3(1), dim3(32), 0, 0, job, device);
    checked(hipGetLastError(), "launch");
    Packet host{};
    // Synchronous D2H on the same default stream. One blocking handoff.
    checked(hipMemcpy(&host, device, bytes(job.width), hipMemcpyDeviceToHost), "read");
    return host;
  }
};

struct Run {
  bool chain;
  Counts counts;
  long long us;
};

int run_device() {
  const char *phase = "host";
  try {
    auto host = qualify_host();
    phase = "device";
    int ordinal = -1;
    checked(hipGetDevice(&ordinal), "device");
    hipDeviceProp_t prop{};
    checked(hipGetDeviceProperties(&prop, ordinal), "properties");
    std::string_view target(prop.gcnArchName);
    if (target.substr(0, target.find(':')) != "gfx1151" || prop.warpSize != 32)
      return fail("target");
    phase = "allocate";
    Workspace workspace;
    unsigned epoch = 0;
    phase = "edges";
    Report gpu;
    edge_cases(workspace, epoch, gpu);
    phase = "qualification";
    gpu.single = matrix(workspace, epoch, false, 8, 5);
    gpu.chained = matrix(workspace, epoch, true, 8, 5);
    require(gpu.single.cases == 2560 && gpu.single.heads == 4150 &&
            gpu.single.transferred == 348600 && gpu.chained.transferred == 444320 &&
            gpu.chained.handoffs == 2440 &&
            gpu.single.heads == gpu.single.handoffs &&
            gpu.single.cases == gpu.chained.cases &&
            gpu.single.heads == gpu.chained.heads &&
            gpu.single.handoffs > gpu.chained.handoffs);
    // Qualification warms both variants. Compare identical cases in ABBA
    // order. Timed sections include scalar oracle and integrity checks.
    phase = "comparison";
    Run samples[4]{};
    for (int i = 0; i < 4; ++i) {
      const bool chain = i == 1 || i == 2;
      const auto begin = std::chrono::steady_clock::now();
      Counts counts = matrix(workspace, epoch, chain, 8, 5);
      const auto end = std::chrono::steady_clock::now();
      const auto us = std::chrono::duration_cast<std::chrono::microseconds>(end - begin).count();
      const Counts &ref = chain ? gpu.chained : gpu.single;
      require(counts.cases == ref.cases && counts.heads == ref.heads &&
              counts.handoffs == ref.handoffs && counts.transferred == ref.transferred && us > 0);
      samples[i] = {chain, counts, us};
    }
    phase = "cleanup";
    workspace.close();
    start_json(host, "gfx1151");
    std::printf("\"wave\":32,\"gpu_cases\":%d,\"gpu_heads\":%d,\"gpu_single\":%d,"
                "\"gpu_chained\":%d,\"gpu_errors_checked\":%d,\"gpu_fallbacks\":%d,\"runs\":[",
                gpu.single.cases, gpu.single.heads, gpu.single.handoffs,
                gpu.chained.handoffs, gpu.errors, gpu.fallbacks);
    for (int i = 0; i < 4; ++i) {
      const Run &s = samples[i];
      std::printf("%s{\"policy\":\"%s\",\"heads\":%d,\"handoffs\":%d,"
                  "\"us\":%lld,\"bytes\":%d}",
                  i ? "," : "", s.chain ? "chained" : "single",
                  s.counts.heads, s.counts.handoffs, s.us, s.counts.transferred);
    }
    std::puts("]}");
    return 0;
  } catch (...) {
    return fail(phase);
  }
}
} // namespace mtp83

int main(int argc, char **argv) {
  if (argc == 2 && std::string_view(argv[1]) == "--host")
    return mtp83::host_test();
  if (argc == 2 && std::string_view(argv[1]) == "--run-gfx1151")
    return mtp83::run_device();
  return mtp83::fail("arguments");
}
