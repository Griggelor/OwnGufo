#pragma once
// Isolated Qwen4 PLE row gather, no model loading. GGUF conventions from
// gufo-org/gufo 4da5cd87, src/runtime/quant/ggml_dequant.{hpp,cpp} (MIT).
#include <bit>
#include <cstdint>
#include <cstring>
#include <memory>
#include <initializer_list>

#ifdef GPU90
#include <hip/hip_runtime.h>
#define GATHER90_HD __host__ __device__
#else
#define GATHER90_HD
#endif

namespace gather90 {
using Byte = std::uint8_t;
using Id = std::uint32_t;
using Offset = std::uint64_t;
enum class Kind { iq4, q8, q5, bf16 };
constexpr Id width = 128, resident = 37, requests = 257;
constexpr Offset missing = ~Offset{0};

inline void require(bool ok) {
  if (!ok) throw 90;
}

GATHER90_HD inline unsigned row_bytes(Kind kind) {
  switch (kind) {
    case Kind::iq4: return 72;
    case Kind::q8: return 136;
    case Kind::q5: return 88;
    case Kind::bf16: return 256;
  }
  return 0;
}

struct Window {
  Offset start, bytes;  // absolute byte origin in table, actual resident span
  Id rows;              // logical row count, independently of window length
  Kind kind;
};

GATHER90_HD inline Offset address(Window w, Id row) {
  const unsigned step = row_bytes(w.kind);
  const Offset pos = Offset{row} * step;
  if (!step || row >= w.rows || pos < w.start || step > w.bytes ||
      pos - w.start > w.bytes - step)
    return missing;
  return pos;
}

GATHER90_HD inline unsigned load16(const Byte* src) {
  return unsigned(src[0]) | (unsigned(src[1]) << 8);
}

GATHER90_HD inline float bits(Id v) {
#ifdef __HIP_DEVICE_COMPILE__
  return __uint_as_float(v);
#else
  return std::bit_cast<float>(v);
#endif
}

GATHER90_HD inline float scale16(unsigned v) {
  const unsigned exp = (v >> 10) & 31;
  const unsigned mantissa = v & 1023;
  if (exp == 0) {
    const float sub = float(mantissa) * 0x1p-24f;
    return v & 32768 ? -sub : sub;
  }
  const unsigned exponent = exp == 31 ? 255 : exp + 112;
  return bits(((v & 32768) << 16) | (exponent << 23) | (mantissa << 13));
}

GATHER90_HD inline float decode(Kind kind, const Byte* row, unsigned i) {
  if (kind == Kind::bf16) return bits(load16(row + i * 2) << 16);
  const Byte* b = row + (i / 32) * (row_bytes(kind) / 4);
  const unsigned j = i & 31;
  const float d = scale16(load16(b));
  if (kind == Kind::q8) {
    const int value = b[2 + j];
    return d * float(value >= 128 ? value - 256 : value);
  }
  const unsigned packed = b[(kind == Kind::iq4 ? 2 : 6) + (j & 15)];
  const int code = int((packed >> ((j >> 4) * 4)) & 15);
  if (kind == Kind::iq4) {
    constexpr int book[] = {-127, -104, -83, -65, -49, -35, -22, -10,
                            1, 13, 25, 38, 53, 69, 89, 113};
    return d * float(book[code]);
  }
  const int high = (b[2 + j / 8] >> (j & 7)) & 1;
  return d * float(code + 16 * high - 16);
}

// Every request owns exactly one output row. Reject bad addresses before
// constructing a pointer. A missing offset invalidates the batch for callers.
GATHER90_HD inline void lane(Window w, const Byte* table, const Id* ids, float* out,
                             Offset* offsets, Id request, unsigned i) {
  const Offset pos = address(w, ids[request]);
  if (i == 0) offsets[request] = pos;
  if (pos == missing) return;
  out[Offset{request} * width + i] = decode(w.kind, table + (pos - w.start), i);
}

struct Buffers {
  Id leading;
  Byte table[resident * width * 2];
  Id ids[requests];
  Offset offsets[requests];
  Id guard;
  float out[requests * width];
  Id trailing;
};
static_assert(sizeof(Buffers) < 160 * 1024);

// Independent fixture: choose logical values first, then encode their bytes.
// Fill the output oracle without calling any decoder or address helper.
inline void encode(Kind kind, unsigned seed, Byte* dest, float* oracle) {
  constexpr int iq[] = {-127, -104, -83, -65, -49, -35, -22, -10,
                        1, 13, 25, 38, 53, 69, 89, 113};
  constexpr unsigned raw[] = {0, 0x8000, 1, 0x3ff, 0x400, 0x3800, 0xc000, 0x7bff};
  constexpr float scales[] = {0.f, -0.f, 0x1p-24f, 1023.f * 0x1p-24f,
                              0x1p-14f, .5f, -2.f, 65504.f};
  auto write = [](Byte* p, unsigned h) {
    p[0] = Byte(h);
    p[1] = Byte(h >> 8);
  };
  if (kind == Kind::bf16) {
    for (unsigned i = 0; i < width; ++i) {
      const unsigned h = (seed * 389 + i * 271) % 0x7f80 + ((i & 1) << 15);
      write(dest + i * 2, h);
      oracle[i] = std::bit_cast<float>(Id(h << 16));
    }
    return;
  }
  for (unsigned block = 0; block < 4; ++block) {
    const unsigned scale = (seed + block) % 8;
    write(dest, raw[scale]);
    for (unsigned j = 0; j < 32; ++j) {
      const unsigned x = seed * 101 + block * 53 + j * 13 + (j / 16) * 7;
      int value;
      if (kind == Kind::q8) {
        value = int(x % 256) - 128;
        dest[2 + j] = Byte(value);
      } else {
        const unsigned nibble = x % 16;
        const unsigned base = kind == Kind::q5 ? 6 : 2;
        if (j < 16) dest[base + j] = Byte(nibble);
        else dest[base + j - 16] |= Byte(nibble * 16);
        if (kind == Kind::q5) {
          value = int(x % 32) - 16;
          if (j % 8 == 0) dest[2 + j / 8] = 0;
          if (value >= 0) dest[2 + j / 8] |= Byte(1u << (j % 8));
        } else {
          value = iq[nibble];
        }
      }
      oracle[block * 32 + j] = scales[scale] * float(value);
    }
    dest += kind == Kind::q8 ? 34 : kind == Kind::q5 ? 22 : 18;
  }
}

template<class Run>
inline void exercise(Run run, Buffers* buf) {
  auto ref = std::make_unique<float[]>(resident * width);
  constexpr Id untouched = 0xa5a5a5a5u;
  for (Kind kind : {Kind::iq4, Kind::q8, Kind::q5, Kind::bf16}) {
    const unsigned step = row_bytes(kind);
    for (unsigned band = 0; band < 4; ++band) {
      const Id first = band == 0 ? 0 : band == 3 ? UINT32_MAX - resident
                       : Id((Offset{band} << 32) / step) - 17;
      for (unsigned pass = 0; pass < 3; ++pass) {
        std::memset(buf, 0xa5, sizeof(Buffers));
        const Id count = first + resident - (pass == 2 ? 1 : 0);
        const Offset bytes = resident * step - (pass == 1 ? 1 : 0);
        Window w{Offset{first} * step, bytes, count, kind};
        for (unsigned r = 0; r < resident; ++r)
          encode(kind, r + band * 47 + pass * 113, buf->table + r * step,
                 ref.get() + r * width);
        for (Id n = 0; n < requests; ++n)
          buf->ids[n] = first + (n * 23 + pass * 7) % resident;
        buf->ids[0] = buf->ids[requests - 1] = first;
        buf->ids[1] = first + resident - 1;
        if (pass) {
          buf->ids[2] = first - 1;
          buf->ids[3] = first + resident;
          buf->ids[4] = UINT32_MAX;
        }
        Id original[requests];
        std::memcpy(original, buf->ids, sizeof(original));
        run(w, *buf);
        require(std::memcmp(original, buf->ids, sizeof(original)) == 0);
        require(buf->leading == untouched && buf->guard == untouched && buf->trailing == untouched);
        for (Id n = 0; n < requests; ++n) {
          const Id id = buf->ids[n];
          const bool valid = id >= first && id < first + resident - (pass ? 1 : 0);
          require(buf->offsets[n] == (valid ? Offset{id} * step : missing));
          for (unsigned i = 0; i < width; ++i) {
            const Id want = valid ? std::bit_cast<Id>(ref[(id - first) * width + i]) : untouched;
            require(std::bit_cast<Id>(buf->out[n * width + i]) == want);
          }
        }
      }
    }
  }
}

inline void host() {
  try {
    require(address({0, 71, 1, Kind::iq4}, 0) == missing);
    require(address({0, 72, 0, Kind::iq4}, 0) == missing);
    require(address({1, 72, 1, Kind::iq4}, 0) == missing);
    auto cpu = std::make_unique<Buffers>();
    exercise([](Window w, Buffers& b) {
      for (Id n = 0; n < requests; ++n)
        for (unsigned i = 0; i < width; ++i)
          lane(w, b.table, b.ids, b.out, b.offsets, n, i);
    }, cpu.get());
  } catch (...) {
    throw 90;
  }
}

#ifdef GPU90
__global__ void gather(Window w, const Byte* table, const Id* ids, float* out, Offset* offsets) {
  lane(w, table, ids, out, offsets, blockIdx.x, threadIdx.x);
}

inline void device() {
  hipStream_t stream{};
  Buffers* gpu = nullptr;
  std::unique_ptr<Buffers> cpu;
  bool success = false;
  try {
    cpu = std::make_unique<Buffers>();
    require(hipStreamCreateWithFlags(&stream, hipStreamNonBlocking) == hipSuccess);
    require(hipMalloc(reinterpret_cast<void**>(&gpu), sizeof(Buffers)) == hipSuccess);
    exercise([&](Window w, Buffers& b) {
      require(hipMemcpyAsync(gpu, &b, sizeof(b), hipMemcpyHostToDevice, stream) == hipSuccess);
      hipLaunchKernelGGL(gather, dim3(requests), dim3(width), 0, stream,
                         w, gpu->table, gpu->ids, gpu->out, gpu->offsets);
      require(hipGetLastError() == hipSuccess);
      require(hipMemcpyAsync(&b, gpu, sizeof(b), hipMemcpyDeviceToHost, stream) == hipSuccess);
      require(hipStreamSynchronize(stream) == hipSuccess);
    }, cpu.get());
    success = true;
  } catch (...) {
    success = false;
  }
  // If completion is unknown, fail closed. Only the isolated process may
  // reclaim pending device memory at exit.
  if (stream && hipStreamSynchronize(stream) != hipSuccess) {
    (void)cpu.release();
    throw 90;
  }
  if (gpu && hipFree(gpu) != hipSuccess) success = false;
  if (stream && hipStreamDestroy(stream) != hipSuccess) success = false;
  require(success);
}
#endif
}  // namespace gather90

#undef GATHER90_HD
