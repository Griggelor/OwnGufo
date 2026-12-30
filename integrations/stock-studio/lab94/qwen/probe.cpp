// Host substitutes for HIP memory, model metadata and DFlash2::Open.
// run.py inserts the production upload, planner, conversion and attachment.
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <thread>
#include <vector>

namespace core {
enum class GgmlType { kBF16, kF32, kQ8_0, kQ6_K, kIQ4_NL, kQ5_K };
}
using T = core::GgmlType;
namespace rocm {
// @tensor
DeviceTensor ToTensor(DeviceTensor t) { return t; }
DeviceTensor FromTensor(DeviceTensor t) { return t; }
}
using rocm::DeviceTensor;
namespace ext::qwen::qwen4exp { using Tensor = DeviceTensor; }
namespace quant {
constexpr int kValuesIq4Nl[16]{};
void DequantizeQ5_K(const void*, float*, int) { std::abort(); }
void DequantizeQ6_K(const void*, float*, int) { std::abort(); }
}
struct TensorRef : DeviceTensor {
  std::string name;
  size_t RowBytes() const { return type == T::kBF16 ? cols*2 : cols/32*34; }
};
struct Config { unsigned hidden_size = 2048, num_layers = 40, vocab_size = 2; };
struct ModelWeights { Config config; TensorRef output, token_embd; };
std::byte planned_storage;
struct DeviceModel {
  bool planned_tied_head_{};
  DeviceTensor output_, token_embd_, draft_source_, output_q6k_;
  size_t output_bytes_{}, draft_source_bytes_{};
  void PlanHead(const ModelWeights&, bool);
  bool UseDraftSource(const DeviceTensor&, std::string*);
  const auto& output() const { return output_; }
  const auto& target_head() const { return output_; }
  const auto& output_q6k() const { return output_q6k_; }
  const auto& token_embd() const { return token_embd_; }
  // @draft
};
// @bind
// @widen
// @plan
struct Uploaded {
// @fields
};
constexpr int hipSuccess=0, hipMemcpyHostToDevice=0, kTailMargin=4096;
int hipMemcpy(void* dst, void* src, size_t n, int) { std::memcpy(dst,src,n); return 0; }
int hipMemset(void* dst, int c, size_t n) { std::memset(dst,c,n); return 0; }
struct Uploader {
  bool ok = true, measure = false;
  size_t max_q8_cols = 0, bytes = 0, total = 0;
  std::vector<void*> allocations;
  std::vector<unsigned char> data;
  bool Measuring() { return measure; }
  int Allocate(void** p, size_t n) {
    total += n;
    if (!measure) { data.resize(n); *p = data.data(); }
    return 0;
  }
  bool RejectFormat(const TensorRef&) { return false; }
  void FailAllocation(const std::string&,size_t) { std::abort(); }
  void Fail(const std::string&) { std::abort(); }
  void ReleaseTensorPages(const TensorRef&) {}
  DeviceTensor Copy(const TensorRef& t) { return t; }
  DeviceTensor Projection(const TensorRef&) { std::abort(); }
  // @encode
  // @convert
  Uploaded Model(const ModelWeights& w, const void* mtp) {
    // @upload
    return u;
  }
};
DeviceModel* install(DeviceModel* m, Uploaded uploaded, [[maybe_unused]] std::string* error_msg) {
// @install
  return m;
}
struct Dflash2 {
  struct Target {
    void *token_embd, *output;
    bool embd_bf16, head_q6k;
    int width, layers, vocab, prefix;
    bool output_planar;
  };
  static Target* Open(const std::string&, Target t, std::string*) {
    static Target copy;
    copy=t;
    return &copy;
  }
};
struct Source {
  bool DraftHead(DeviceTensor, DeviceTensor*, std::string*) { std::abort(); }
};
struct Model {
  ModelWeights* weights_;
  DeviceModel* device_;
  Source* source_ = nullptr;
  Dflash2::Target* dflash_ = nullptr;
  bool d2_subset_ = false;
  unsigned draft_prefix_ = 0;
  bool OpenDflash2(const std::string&,bool,std::string*);
};
// @open
int main() {
  std::vector<uint16_t> bf16(4096,0x3f80), embedding(4096);
  bf16[2048]=0xbf80;
  for (auto type : {T::kBF16, T::kQ8_0, T::kQ6_K}) {
    ModelWeights w;
    w.output.type=type;
    w.output.data=bf16.data();
    w.output.rows=2;
    w.output.cols=2048;
    w.token_embd=w.output;
    w.token_embd.type=T::kBF16;
    w.token_embd.data=embedding.data();
    DeviceModel plan, device;
    plan.PlanHead(w,false);
    Uploader count, upload;
    count.measure=true;
    count.Model(w,nullptr);
    std::string error;
    assert(install(&device,upload.Model(w,nullptr),&error));
    assert(upload.total==count.total);
    assert(device.output().type==type && device.output().data==bf16.data());
    assert(bf16.front()==0x3f80 && bf16[2048]==0xbf80);
    Model m{&w,&device};
    bool opened=m.OpenDflash2("fixture",false,&error);
    if (type==T::kBF16 && OLD) {
      assert(!opened && error.find("output head")!=std::string::npos);
      continue;
    }
    assert(plan.output().type==type);
    assert(opened && m.dflash_ && !m.dflash_->output_planar);
    assert(m.dflash_->head_q6k==(type==T::kQ6_K));
    if (type!=T::kBF16) {
      assert(!upload.total && m.dflash_->output==device.output().data);
      continue;
    }
    assert(plan.output_bytes_==8192 && count.total==4352+4096);
    assert(device.draft_source_bytes_==4352 && device.draft_source().type==T::kQ8_0);
    assert(m.dflash_->output==upload.data.data() && m.dflash_->output!=device.output().data);
    assert(upload.data[2]==127 && upload.data[2178]==129);
    device.draft_source_={};
    assert(!m.OpenDflash2("invalid",false,&error));
    auto bad=device.output();
    bad.cols=2047;
    assert(!device.UseDraftSource(bad,&error));
  }
}
