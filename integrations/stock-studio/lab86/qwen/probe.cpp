// CPU test double for the boundaries around the original Gufo projection upload.
#include <algorithm>
#include <atomic>
#include <bit>
#include <cmath>
#include <cstring>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

#include "src/families/qwen/qwen4exp_engine/rocm/c11_weights.hpp"
using namespace gufo::models::qwen4exp::rocm;

void check(bool value, const char* message) {
  if (!value)
    throw std::runtime_error(message);
}

namespace core {
enum class GgmlType { kBF16, kF16 };
}
struct TensorRef {
  const void* data;
  std::size_t rows, cols;
  unsigned experts = 1;
  core::GgmlType type = core::GgmlType::kBF16;
  const char* name = "synthetic";
  bool empty() const { return !data || !rows || !cols; }
};
struct DeviceTensor {
  void* data = nullptr;
  void* c12 = nullptr;
  void* c12_side = nullptr;
  C11Weights c11{};
  std::size_t c11_bytes = 0;
  bool f16_projection = false;
  core::GgmlType type{};
  std::uint32_t rows{}, cols{};
};

constexpr int hipSuccess = 0, hipMemcpyHostToDevice = 1;
int hipMemcpy(void* dst, const void* src, std::size_t n, int) {
  std::memcpy(dst, src, n);
  return hipSuccess;
}
int hipMemset(void* dst, int c, std::size_t n) {
  std::memset(dst, c, n);
  return hipSuccess;
}

struct Storage {
  bool ok = true, planning = false, drop_half_rows = true;
  std::size_t measured = 0, requested = 0, bytes = 0, max_half_cols = 0;
  std::vector<std::unique_ptr<std::uint8_t[]>> store;
  std::vector<void*> allocations;
  std::vector<_Float16> half_host;
  std::vector<std::uint8_t> c12_host;
  C11Host c11_host;

  bool Measuring() const { return planning; }
  bool RejectFormat(const TensorRef&) const { return false; }
  void ReleaseTensorPages(const TensorRef&) {}
  void Fail(const std::string& msg) { throw std::runtime_error(msg); }
  void FailAllocation(const char*, std::size_t) { Fail("allocation failed"); }
  int Allocate(void** ptr, std::size_t n) {
    requested += n;
    if (!planning) {
      store.push_back(std::make_unique<std::uint8_t[]>(n));
      *ptr = store.back().get();
    }
    return hipSuccess;
  }
};

namespace base {
#include <base.inc>
}
namespace pr {
#include <pr.inc>
}

template <class Upload>
std::size_t plan(const TensorRef& t, bool drop) {
  Upload measure;
  measure.planning = true;
  measure.drop_half_rows = drop;
  measure.HalfProjection({&t});
  check(measure.store.empty(), "planning allocated weights");
  return measure.requested;
}

template <class Upload>
void run(const TensorRef& t, bool candidate, bool fits, bool coded, bool drop) {
  const auto announced = plan<Upload>(t, drop);
  Upload up;
  up.measured = announced;
  up.drop_half_rows = drop;
  const auto d = up.HalfProjection({&t});
  const auto half = 2 * t.rows * t.cols + 4096;
  const bool late = candidate && drop && !fits;
  check((d.c12 != nullptr) == fits, "unexpected C12 route");
  check((d.data != nullptr) == (!candidate || !drop || !fits), "unexpected F16 route");
  check((d.c11.data != nullptr) == (candidate && coded), "unexpected C11 route");
  check(up.requested == up.bytes && up.requested == up.measured, "final accounting");
  check(up.requested == announced + (late ? half : 0), "initial plan delta");
  const auto bound = plan<Upload>(t, false);
  check(bound >= up.requested && bound - up.requested == (d.data ? 0 : half),
        "conservative projection bound");
  if (late)
    std::cout << t.rows << "x" << t.cols << " C11=" << coded << " planned=" << announced
              << " requested=" << up.requested << " extra=" << half << '\n';
}

int main() {
  int cases = 0;
  for (std::size_t cols : {512, 2048, 4096}) {
    constexpr std::size_t rows = 2048;
    const auto limit = rows * cols / 3200 + 16;
    for (auto escapes : {limit - 1, limit, limit + 1}) {
      // The exponent span crosses 15 in precisely the selected blocks.
      std::vector<std::uint16_t> bf(rows * cols, 0x3f80);
      for (std::size_t i = 0; i < escapes; ++i)
        bf[i * 32] = 0x3780;
      const TensorRef t{bf.data(), rows, cols};
      run<base::Upload>(t, false, escapes <= limit, false, true);
      run<pr::Upload>(t, true, escapes <= limit, cols != 512, true);
      run<pr::Upload>(t, true, escapes <= limit, cols != 512, false);
      cases += 3;
    }
  }
  // 64 cannot be represented by C11. C12 fits with uniform magnitudes.
  std::vector<std::uint16_t> high(2048 * 2048, 0x4280);
  run<pr::Upload>({high.data(), 2048, 2048}, true, true, false, true);
  std::cout << cases + 1 << " CPU projection cases passed\n";
}
