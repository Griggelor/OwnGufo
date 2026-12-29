#pragma once
#include <array>
#include <cstddef>
#include <cstdint>
#include <vector>
#ifdef GPU90
#include <hip/hip_runtime.h>
#define STAGE90_HD __host__ __device__
#else
#define STAGE90_HD
#endif

// Isolated ordering/ownership experiment. Unsigned signatures stand in for
// context and five K/V pairs. Nothing here issues or accepts a model token.
namespace stage90 {
using Word = std::uint32_t;
constexpr unsigned ring = 2112, planes = 11, rows = 8, inputs = 17;
constexpr unsigned valid_cases = 864, rejected_cases = 504;
inline void check(bool ok) {
  if (!ok) throw 90;
}

struct Work {
  unsigned base, offset, count, serial, prefix;
};

struct Binding {
  const void* owner;
  const Word* features;
  unsigned epoch, generation, position, offset, count;
  std::array<Word*, planes> targets;
  bool operator==(const Binding&) const = default;
};

// Host controls publication. Consume authorization even on stale delivery.
// Only a matching live owner may enqueue work against the original pointers.
class Permit {
  const Binding original;
  bool used = false;
public:
  explicit Permit(Binding binding) : original(binding) {}
  Permit(const Permit&) = delete;
  Permit& operator=(const Permit&) = delete;
  unsigned consume(const Binding& now, unsigned keep, bool cancelled) {
    if (used) return 0;
    used = true;
    if (cancelled || !(original == now) || !keep || keep > original.count ||
        original.count > rows || original.offset > inputs - original.count ||
        original.position > UINT32_MAX - original.count)
      return 0;
    return keep;
  }
};

inline unsigned authorize(Work w, int fault, unsigned width, const Word* source,
                          Word* live, Word* other) {
  Binding actual{live, source, 71, w.serial, w.base, w.offset, w.count, {}};
  for (unsigned p = 0; p < planes; ++p)
    actual.targets[p] = live + p * ring * width;
  Permit permit(actual);
  Binding delivered = actual;
  unsigned keep = w.prefix;
  switch (fault) {
    case -1: break;
    case 0: break;  // cancellation
    case 1: ++delivered.epoch; break;
    case 2: ++delivered.position; break;
    case 3: ++delivered.offset; break;
    case 4: --delivered.count; break;
    case 5: keep = 0; break;
    case 6: keep = w.count + 1; break;
    case 7: --delivered.generation; break;
    case 8: delivered.owner = other; break;
    case 9: delivered.features = source + width; break;
    default: {
      const auto p = static_cast<unsigned>(fault - 10);
      check(p < planes);
      delivered.targets[p] = other + p * ring * width;
    }
  }
  const auto granted = permit.consume(delivered, keep, fault == 0);
  check(granted == (fault < 0 ? w.prefix : 0u));
  check(permit.consume(actual, w.count, false) == 0);  // late or repeated
  return granted;
}

template<class Run>
inline void cases(Run run) {
  unsigned good = 0, rejected = 0, serial = 0;
  for (unsigned base : {0u,2047u,2105u,2111u,2112u,123644u,130000u,262112u})
    for (unsigned offset : {0u,3u,9u}) {
      for (unsigned n = 1; n <= rows; ++n)
        for (unsigned keep = 1; keep <= n; ++keep) {
          run(Work{base,offset,n,++serial,keep}, -1);
          ++good;
        }
      for (int fault = 0; fault < 21; ++fault) {
        run(Work{base,offset,rows,++serial,5}, fault);
        ++rejected;
      }
    }
  check(good == valid_cases && rejected == rejected_cases);
}

STAGE90_HD inline Word feature(unsigned id, unsigned i) {
  return id * 0x9e3779b9u + i * 0x85ebca6bu;
}
STAGE90_HD inline Word previous(unsigned id, unsigned i) {
  return (i * 13u) ^ (id * 97u);
}
STAGE90_HD inline Word prepared(Word x, unsigned pos, unsigned p) {
  return (x + pos * 31337u) ^ (0x1234567u * (p + 1u));
}
// Reference uses the immutable input, the verified length only and a serial
// wrap cursor. Never looks at the compact buffer or the permit's output.
STAGE90_HD inline void reference(Word* dst, const Word* src, Work w,
                                 unsigned width, unsigned lane) {
  unsigned at = w.base % ring;
  for (unsigned j = 0; j < w.prefix; ++j) {
    const Word x = src[(w.offset+j)*width + lane];
    for (unsigned p = 0; p < planes; ++p)
      dst[(p*ring+at)*width+lane] =
          ((w.base+j)*31337u + x) ^ ((p+1u)*0x1234567u);
    if (++at == ring) at = 0;
  }
}
STAGE90_HD inline void prepare(Word* dst, const Word* src, Work w,
                               unsigned width, unsigned i) {
  const unsigned p = i / (rows*width), j = (i/width)%rows;
  dst[i] = j < w.count ? prepared(src[w.offset*width+i%(rows*width)],w.base+j,p)
                       : 0xfacefeedu;
}
STAGE90_HD inline void publish(Word* dst, const Word* compact, Work w,
                               unsigned width, unsigned keep, unsigned i) {
  const unsigned p = i / (rows*width), j = (i/width)%rows;
  if (j < keep)
    dst[(p*ring+(w.base+j)%ring)*width+i%width] = compact[i];
}

inline void host() {
  try {
    std::vector<Word> live(ring*planes), ref(live.size());
    std::array<Word, inputs> src{};
    std::array<Word, rows*planes> compact{};
    cases([&](Work w, int fault) {
      for (unsigned i=0; i<inputs; ++i) src[i]=feature(w.serial,i);
      for (unsigned i=0; i<ring*planes; ++i) live[i]=previous(w.serial,i);
      ref=live;
      for (unsigned i=0; i<rows*planes; ++i) prepare(compact.data(),src.data(),w,1,i);
      if (fault<0) reference(ref.data(),src.data(),w,1,0);
      const auto keep = authorize(w,fault,1,src.data(),live.data(),ref.data());
      for (unsigned i=0; i<rows*planes; ++i) publish(live.data(),compact.data(),w,1,keep,i);
      check(live==ref);
      for (unsigned i=0; i<inputs; ++i) check(src[i]==feature(w.serial,i));
    });
    for (unsigned p=0; p<planes; ++p) {
      live[p*ring] ^= 1u;
      check(live!=ref);
      live[p*ring] ^= 1u;
    }
  } catch (...) { throw 90; }
}

#ifdef GPU90
constexpr unsigned width90 = 32, full = planes*ring*width90;
constexpr unsigned packed = planes*rows*width90, source_words = inputs*width90;
constexpr unsigned words = 2*full + packed + source_words + 2;
static_assert(sizeof(Word)*words <= (128u<<20));
static_assert(full%256==0 && packed%256==0);

__global__ void initialize90(Word* live, Word* ref, Word* src, Work w) {
  const unsigned i = blockIdx.x*blockDim.x + threadIdx.x;
  live[i] = ref[i] = previous(w.serial,i);
  if (i<source_words) src[i]=feature(w.serial,i);
}
__global__ void compact90(Word* compact, const Word* src, Work w) {
  prepare(compact,src,w,width90,blockIdx.x*blockDim.x+threadIdx.x);
}
__global__ void serial90(Word* ref, const Word* src, Work w) {
  reference(ref,src,w,width90,threadIdx.x);
}
__global__ void apply90(Word* live, const Word* compact, Work w, unsigned keep) {
  publish(live,compact,w,width90,keep,blockIdx.x*blockDim.x+threadIdx.x);
}
__global__ void compare90(const Word* live, const Word* ref, const Word* src,
                          const Word* compact, Work w, unsigned* counters) {
  const unsigned i=blockIdx.x*blockDim.x+threadIdx.x;
  bool bad = live[i]!=ref[i];
  if (i<source_words && src[i]!=feature(w.serial,i)) bad=true;
  if (i<packed) {
    unsigned p=i/(rows*width90), j=(i/width90)%rows;
    const Word x=feature(w.serial,(w.offset+j)*width90+i%width90);
    const Word expected = j<w.count ? ((w.base+j)*31337u+x)^((p+1u)*0x1234567u)
                                    : 0xfacefeedu;
    if (compact[i]!=expected) bad=true;
  }
  if (bad) atomicAdd(counters,1u);
  if (i==0) atomicAdd(counters+1,1u);
}
__global__ void corrupt90(Word* live) {
  live[threadIdx.x*ring*width90] ^= 1u;
}
inline void hipcheck(hipError_t code) { check(code==hipSuccess); }
struct Resources {
  hipStream_t main_stream{}, side{};
  hipEvent_t ready{}, done{};
  Word* arena{};
  Resources() = default;
  Resources(const Resources&) = delete;
  Resources& operator=(const Resources&) = delete;
  // If completion is uncertain, abandon the entire allocation and handles
  // to process teardown. Neither the destructor nor close() may retry.
  void detach() noexcept {
    main_stream = side = nullptr;
    done = ready = nullptr;
    arena = nullptr;
  }
  bool drain(hipStream_t stream) noexcept {
    if (!stream || hipStreamSynchronize(stream)==hipSuccess) return true;
    detach();
    return false;
  }
  bool close() noexcept {
    if (!drain(side) || !drain(main_stream)) return false;
    bool ok = true;
    if (done) ok &= hipEventDestroy(done)==hipSuccess;
    if (ready) ok &= hipEventDestroy(ready)==hipSuccess;
    if (side) ok &= hipStreamDestroy(side)==hipSuccess;
    if (main_stream) ok &= hipStreamDestroy(main_stream)==hipSuccess;
    if (arena) ok &= hipFree(arena)==hipSuccess;
    detach();
    return ok;
  }
  ~Resources() { (void)close(); }
};

inline void device() {
  static_assert(sizeof(unsigned)==sizeof(Word));
  Resources r;
  hipcheck(hipStreamCreateWithFlags(&r.main_stream,hipStreamNonBlocking));
  hipcheck(hipStreamCreateWithFlags(&r.side,hipStreamNonBlocking));
  hipcheck(hipEventCreateWithFlags(&r.ready,hipEventDisableTiming));
  hipcheck(hipEventCreateWithFlags(&r.done,hipEventDisableTiming));
  hipcheck(hipMalloc(reinterpret_cast<void**>(&r.arena),words*sizeof(Word)));
  auto* live=r.arena;
  auto* ref=live+full;
  auto* src=ref+full;
  auto* compact=src+source_words;
  auto* counters=compact+packed;
  const auto stream=r.main_stream;
  hipcheck(hipMemsetAsync(counters,0,2*sizeof(Word),stream));
  Work last{};
  cases([&](Work w,int fault) {
    initialize90<<<full/256,256,0,stream>>>(live,ref,src,w);
    hipcheck(hipGetLastError());
    hipcheck(hipEventRecord(r.ready,stream));
    hipcheck(hipStreamWaitEvent(r.side,r.ready,0));
    compact90<<<packed/256,256,0,r.side>>>(compact,src,w);
    hipcheck(hipGetLastError());
    hipcheck(hipEventRecord(r.done,r.side));
    // The target simulation reads the same immutable input as preparation.
    if (fault<0) {
      serial90<<<1,width90,0,stream>>>(ref,src,w);
      hipcheck(hipGetLastError());
    }
    const auto keep=authorize(w,fault,width90,src,live,ref);
    // Always drain discarded work too, before any input or arena reuse.
    hipcheck(hipStreamWaitEvent(stream,r.done,0));
    if (keep) {
      apply90<<<packed/256,256,0,stream>>>(live,compact,w,keep);
      hipcheck(hipGetLastError());
    }
    compare90<<<full/256,256,0,stream>>>(live,ref,src,compact,w,counters);
    hipcheck(hipGetLastError());
    // Avoid re-recording events with pending waits and bound the queue.
    check(r.drain(stream));
    last=w;
  });
  unsigned result[2]{};
  hipcheck(hipMemcpy(result,counters,sizeof(result),hipMemcpyDeviceToHost));
  check(result[0]==0 && result[1]==valid_cases+rejected_cases);
  corrupt90<<<1,planes,0,stream>>>(live);
  hipcheck(hipGetLastError());
  compare90<<<full/256,256,0,stream>>>(live,ref,src,compact,last,counters);
  hipcheck(hipGetLastError());
  check(r.drain(stream));
  hipcheck(hipMemcpy(result,counters,sizeof(result),hipMemcpyDeviceToHost));
  check(result[0]==planes && result[1]==valid_cases+rejected_cases+1);
  check(r.close());
}
#endif
}  // namespace stage90
#undef STAGE90_HD
