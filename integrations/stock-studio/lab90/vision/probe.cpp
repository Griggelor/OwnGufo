// Host shim for the extracted Encode / EncodeBatch and PinnedUpload methods.
// Delay each HIP copy to the next sync. Compare every copied byte, including
// the repeated final patch of each image, against an independent reference.
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <functional>
#include <memory>
#include <span>
#include <stdexcept>
#include <utility>
#include <vector>

using namespace std;
namespace core {
struct Image { uint32_t width, height; vector<uint8_t> pixels; };
}
namespace ops {
constexpr uint32_t kHidden=1152, kMergeHidden=4608, kFfn=4304, kHeads=16, kPatchPixels=768;
struct Rows { uint32_t first, count, total; };
struct PatchPosition { uint16_t y,x; };
constexpr uint32_t PaddedRows(uint32_t n) { return (n+63)/64*64; }
constexpr auto PaddedChannels = PaddedRows;
constexpr size_t RotaryFloats(uint32_t n) { return size_t(n)*72; }
constexpr size_t HeadBytes(uint32_t n) { return size_t(n)*160; }
}
using namespace ops;
using hipStream_t = int;
constexpr int hipMemcpyHostToDevice = 0;
size_t allocated, transfers, uploads;
function<void()> pending;
int hipMemcpyAsync(void* out, const void* src, size_t n, int, int) {
  assert(!pending && n <= allocated);
  pending = [=]{memcpy(out, src, n);};
  ++transfers;
  return 0;
}
int hipStreamSynchronize(int) {
  assert(pending);
  pending();
  pending = nullptr;
  return 0;
}
void Check(int code) { assert(code == 0); }
namespace gufo::hip {
struct HostAllocations {
  vector<byte> data;
  int Allocate(void** p, size_t n) {
    assert(n > 0);
    data.resize(allocated = n);
    *p = data.data();
    return 0;
  }
  ~HostAllocations() { assert(!pending); }
};
}
struct Allocation {
  unique_ptr<byte[]> p;
  explicit Allocation(size_t n) : p(new byte[n]) {}
  template<typename T> T* As() const { return reinterpret_cast<T*>(p.get()); }
};
struct Encoder {
  struct Impl { int stream = 0; void Upload() { ++uploads; transfers = 0; } } instance, *impl_=&instance;
  struct Embedding {};
  using Observer = int;
  using CancellationCheck = function<bool()>;
  using Output = shared_ptr<const Embedding>;
  static constexpr size_t kBatchPatches = 8192;
  Output Encode(const core::Image&,const Observer&,const CancellationCheck&);
  vector<Output> Encode(span<const core::Image* const>,const CancellationCheck&);
  vector<Output> EncodeBatch(span<const core::Image* const>,const Observer&,const CancellationCheck&);
};
#include "methods.inc"
  size_t pixel = 0, index = 0;
  for (const auto* img : images) {
    assert(!memcmp(memory + pixels_at + pixel,img->pixels.data(),img->pixels.size()));
    pixel += img->pixels.size();
    size_t cells = img->width / 32;
    size_t n = cells * (img->height / 32) * 4;
    for (size_t j=0; j<((n+63)/64)*64; ++j) {
      auto k = min(j,n-1);
      auto pos = patches[index++];
      assert(pos.y == (k/4/cells)*2 + k%4/2 && pos.x == (k/4%cells)*2 + k%2);
    }
  }
  assert(index == positions.size());
  printf("%zu %zu %zu %zu %zu\n",images.size(),index,scratch_bytes,allocated,transfers);
  vector<Output> embeddings(images.size());
#include "event.inc"

int main() {
  Encoder enc;
  core::Image big{2048,1024,vector<uint8_t>(6<<20)};
  core::Image bad{0xffffffe0U,0xffffffe0U,{}};
  const core::Image* pair[]{&big,&bad};
  try { (void)enc.Encode(pair,{}); assert(false); }
  catch (const invalid_argument&) { printf("before_error %zu\n",uploads); }
#ifdef CANDIDATE
  assert(uploads==0);
  pair[1]=nullptr;
  try { (void)enc.Encode(pair,{}); assert(false); } catch (const invalid_argument&) {}
#endif
  for (auto img : vector<core::Image>{{0,32,{}},{16,64,{}},{32,32,{}},{32,32,vector<uint8_t>(3073)},{4096,4128,{}},bad}) {
    try { (void)enc.Encode(img,0,{}); assert(false); } catch (const invalid_argument&) {}
  }
  try { (void)enc.Encode(big,0,[]{return true;}); assert(false); } catch (const runtime_error&) {}
#ifdef CANDIDATE
  assert(uploads==0);
#endif
  (void)enc.Encode(big,0,{});
  unsigned n;
  while (scanf("%u",&n)==1) {
    vector<core::Image> imgs(n);
    vector<const core::Image*> refs;
    for (auto& img : imgs) {
      assert(scanf("%u%u",&img.width,&img.height)==2);
      img.pixels.resize(size_t(img.width)*img.height*3);
      for (size_t i=0;i<img.pixels.size();++i) img.pixels[i]=uint8_t(i*7+refs.size()+i/997);
      refs.push_back(&img);
    }
    assert(enc.Encode(refs,{}).size()==n);
  }
}
