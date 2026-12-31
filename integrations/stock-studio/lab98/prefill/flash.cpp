// R03 offline arithmetic only. No device, engine, weights or model launch.
#include <array>
#include "src/families/qwen/qwen4exp_engine/dflash2_shape.hpp"
namespace flash {
struct RopeScaling {};
// GEOMETRY
// HEADS
// GDN
struct Session {
  std::uint32_t rollback_depth_{}, spec_tokens_{};
  std::size_t rollback_bytes_{};
  std::vector<float*> rollback_allocations_;
  std::vector<int> ngram_snapshots_;
  RollbackRows ple_snapshots_;
  struct Layer { RollbackRows conv_snapshots, state_snapshots; } linear_[48];
  ~Session() { for (auto p:rollback_allocations_) delete[] p; }
};
namespace hip {
std::vector<std::size_t> requests;
bool deny{};
int AllocateDevice(float** p, std::size_t bytes) {
  if (deny) return 1;
  assert(bytes % sizeof(float)==0);
  *p = new float[bytes/sizeof(float)];
  requests.push_back(bytes);
  return 0;
}
}
void AssignError(std::string*, const char*) {}
bool Check(int code, const char*, std::string*) { return code==0; }
struct Executor {
  Config c;
  const Config& config() const { return c; }
  struct Model {
    MixerHeads heads;
    const MixerHeads& trunk_heads() const { return heads; }
  } backing;
  Model* model_ = &backing;
  struct { std::uint32_t max_verify{8}; } options_;
  bool EnsureRollback(Session&, std::uint32_t, std::string*) const;
  bool UploadRollbackTable(Session&, std::string*) const { return true; }
  std::size_t RollbackBytes(std::uint32_t) const noexcept;
};
// ENSURE
// ROLLBACK
struct Dflash2 {
  // WINDOW
  // TABLE
  // WINDOWROW
  struct Impl { gufo::models::qwen4exp::d2::Shape sh; };
  Impl data{gufo::models::qwen4exp::d2::kFlashNextShape};
  Impl* impl_=&data;
  int width_=data.sh.embd;
  std::size_t StateBytes() const noexcept;
};
// DRAFT
}
void flashOffline() {
  flash::Executor e;
  auto& c=e.c;
  c.num_layers=flash::kFlashNextGeometry.layers;
  c.hidden_size=flash::kFlashNextGeometry.hidden;
  c.ple_layer=1; c.ple_conv_kernel=4; c.ple_ngram_size=3; c.hc_count=4;
  c.full_attention_interval=4; c.num_kv_heads=2; c.head_dim=256;
  c.ssm_num_k_heads=16; c.ssm_num_v_heads=flash::kFlashNextGeometry.ssm_v_heads;
  c.ssm_head_dim=128; c.ssm_conv_kernel=4;
  e.backing.heads=flash::MixerHeads::All(c);
  assert(c.num_layers==48 && c.hidden_size==2560 && c.ssm_num_v_heads==48);
  flash::Session session;
  auto reserve = [&](unsigned depth) { return e.EnsureRollback(session, depth, nullptr); };
  assert(!reserve(8));
  session.spec_tokens_=1;
  assert(!reserve(1));
  session.spec_tokens_=0;
  e.options_.max_verify=3;
  assert(!reserve(3));
  e.options_.max_verify=8;
  assert(flash::hip::requests.empty());
  std::size_t charged=0;
  for(unsigned depth=0;depth<=7;++depth) {
    std::size_t reference=0;
    for(unsigned row=0;row<depth;++row) {
      reference += 9 * 4 * 2560 * 4;
      for(unsigned layer=0;layer<48;layer++) {
        if ((layer+1)%4==0) continue;
        reference += (3*10240 + (row==0 ? 48*128*128 : 16*128 + 48*130))*4;
      }
    }
    assert(reference==e.RollbackBytes(depth));
    if (depth==2) {
      flash::hip::deny=true;
      assert(!reserve(depth) && session.rollback_depth_==1);
      flash::hip::deny=false;
    }
    assert(reserve(depth) && session.rollback_bytes_==reference);
    assert(reserve(0) && session.rollback_depth_==depth);
    assert(flash::hip::requests.size()==depth);
    if (!depth) continue;
    const auto request=flash::hip::requests.back();
    assert(request==(depth==1 ? 118038528 : 5985792));
    charged+=gufo::hip::DeviceHeapBytes(request);
    assert(charged==119537664+(depth-1)*6291456);
    for(unsigned row=0;row<depth;++row) {
      auto first=session.rollback_allocations_[row];
      assert(first==session.linear_[0].conv_snapshots.rows[row]);
      assert(session.ple_snapshots_.rows[row]+9*4*2560==
             first+flash::hip::requests[row]/sizeof(float));
    }
  }
  auto d=flash::Dflash2{}.StateBytes();
  assert(d==5*2*2112*1024*2+(2112+2048)*2560*2+4096);
  std::size_t target=0;
  for(unsigned il=0;il<c.num_layers;++il)
    if(!c.IsLinearLayer(il)) target+=2*131072*c.AttentionKvDim()*2ull;
  assert(target==3221225472ull);
  std::printf("R03 offline rollback_1=%zu rollback_7=%zu dflash_state=%zu target_kv_131072=%zu\n",
              e.RollbackBytes(1),e.RollbackBytes(7),d,target);
}
