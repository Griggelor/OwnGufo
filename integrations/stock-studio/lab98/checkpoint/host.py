"""G88 Nano checkpoint handoff. Compile pinned fragments against CPU buffers."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def source(path, expected):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"{path.name} drift")
    return raw.decode("utf-8")


def part(text, start, end):
    a = text.index(start)
    return text[a:text.index(end, a)]


def check(root):
    nano = root / "src/models/nemochonk_nano"
    hip = source(Path(__file__).resolve().parents[2] / "lab88/vram/vram88.hip",
                 "8f56785e487887bc9266002b1dcdda3613aaedf59fda68d45213c95ad37a0ac7")
    types = source(root / "src/runtime/cache/types.hpp",
                   "2fdede219b324a95b89d75c267c1e28d70eb0dbe68112f87d24673eb01f3474d")
    config = source(nano / "nemochonk_config.hpp",
                    "4a41e0065a8aec9f98868ae17f6984d83bd3099e6739e0733ed9cf159f3f663a")
    header = source(nano / "nemochonk_state_layout.hpp",
                    "964f82fab597f9cd3efee6e1f634629045d3e8888fa6dd3c00c9b30bbeb7c4ab")
    layout = source(nano / "nemochonk_state_layout.cpp",
                    "3bfa34fe7b1040f27818b2e4f642b3aa78a9585bde0d391cae09fb5e25887df2")
    adapter = source(nano / "nemochonk_cache_adapter.cpp",
                     "3f3a854046b29792efcd69cd276d8af476654bd6dc2ce8abd6e4f0e5f2b6f78f")
    signals = source(root / "src/runtime/cache/completion.hpp",
                     "a596e74dd1243834163fcf794b2c8c5a694b235b79d1f1cb698609c7a30aa1f7")
    completion = source(root / "src/runtime/cache/completion.cpp",
                        "91c9368f77aace8cfb257716bd8ff294c7af9af4ff5f5833e482c8fc8cf3701e")
    batch = source(root / "src/serving/text/component_cache_support.hpp",
                   "7be2805103ea2a0549c55bb77b15c6fed0e39a57a2c5bdae68e257fb03975fbe")
    fragments = dict(SIGNALS=part(signals,"namespace gufo::cache {","#endif"),
                     COMPLETION=completion[completion.index("namespace gufo::cache {"):],
                     CHECK=part(batch,"inline void Check(cache::Completion","// A published"),
                     BATCH=part(batch,"class TransferBatch {","// No default case"),
                     TYPES=types, ROWS=part(hip, "using Size =", "BOTH88 Word pattern88"),
                     CONFIG=part(config, "enum class Mixer", "/// Reads"),
                     HEADER=part(header, "inline constexpr std::uint32_t kStateLayoutVersion", "/// The only code"),
                     LAYOUT=part(layout, "StateLayout::StateLayout(", "// ---"),
                     COVER=part(adapter, "bool Covered(", "}  // namespace"),
                     RESTORE=part(adapter, "void NemoChonkCacheAdapter::BeginRestore(", "}  // namespace"))
    code = CPP
    for name, value in fragments.items():
        code = code.replace("@" + name + "@", value)
    with tempfile.TemporaryDirectory() as temp:
        binary = Path(temp) / "checkpoint"
        subprocess.run(["g++", "-std=c++20", "-Wall", "-Wextra", "-Werror", "-O1", "-no-pie",
                        "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                        "-x", "c++", "-", "-o", binary], input=code, text=True, timeout=90, check=True)
        # The traced build environment does not support LeakSanitizer.
        subprocess.run([binary], check=True, timeout=60,
                       env={**os.environ, "LSAN_OPTIONS":"detect_leaks=0"})


CPP = r"""
#include <algorithm>
#include <array>
#include <cassert>
#include <cstring>
#include <iostream>
#include <memory>
#include <mutex>
#include <optional>
#include <span>
#include <stdexcept>
#include <utility>
#include <vector>
// Exercise the real caller-side drain independently of the synchronous
// component copy stand-ins below, including errors raised only by Wait().
namespace production {
@SIGNALS@
@COMPLETION@
namespace gufo::cache {
struct Stream {
  std::shared_ptr<int> life=std::make_shared<int>(0);
};
}
namespace cache=gufo::cache;
@CHECK@
@BATCH@
struct Signal final:cache::CompletionSignal {
  std::weak_ptr<int> stream,owner;
  int& waited;
  bool fail;
  Signal(cache::Stream& s,const std::shared_ptr<int>& pin,int& n,bool bad)
      :stream(s.life),owner(pin),waited(n),fail(bad){}
  bool Ready() const noexcept override {return false;}
  cache::TransferResult Wait() noexcept override {
    assert(!stream.expired() && !owner.expired());
    ++waited;
    return fail ? cache::TransferResult::kFailed : cache::TransferResult::kSucceeded;
  }
};
void drain() {
  for(int failure:{0,1,2}) {
    int waited=0;
    bool validated=false;
    std::weak_ptr<int> borrowed;
    try {
      auto pin=std::make_shared<int>(42);
      borrowed=pin;
      TransferBatch batch(3);
      for(int i=0;i<3;++i)
        batch.Add([]{return std::make_unique<cache::Stream>();},[&](cache::Stream& stream){
          if(i==1 && failure==1) throw std::runtime_error("second submission");
          return cache::Completion(std::make_unique<Signal>(stream,pin,waited,i==1 && failure==2));
        });
      batch.Finish();
      validated=true;
    } catch(const std::runtime_error&) {assert(failure);}
    assert(validated==(failure==0) && waited==(failure==1?1:3) && borrowed.expired());
  }
}
}
@TYPES@
@ROWS@
namespace gufo::cache {
struct BackingClass { size_t page,blocks,overhead; };
struct Stream {};
using Completion=int;
}
namespace gufo::hip { struct TransferStream {}; }
namespace gufo::models::nemochonk {
using cache::Rows;
@CONFIG@
@HEADER@
@LAYOUT@
@COVER@
using Bytes=std::vector<std::byte>;
using Buffers=std::vector<Bytes>;
using View=std::span<const std::byte>;
using Positions=std::span<const cache::ComponentPosition>;
struct Session {
  size_t position=0;
  Buffers data;
};
struct SessionStateAccess {
  static void PrepareRestore(Session&,size_t) {}
  static void SetPosition(Session& s,size_t p) {s.position=p;}
  static void ResetRecurrent(Session& s,int) {s.position=0;}
  static void PrivateIn(Session& s,const StateComponent& c,size_t offset,size_t size,
                        const void* src,hip::TransferStream*) {
    auto& dst=s.data.at(c.descriptor.id.value-1);
    assert(offset+size<=dst.size());
    std::memcpy(dst.data()+offset,src,size);
  }
  static void RowsIn(Session& s,const StateComponent& c,Rows a,Rows b,
                     const void* src,hip::TransferStream* stream) {
    auto n=c.descriptor.row_bytes;
    PrivateIn(s,c,a*n,(b-a)*n,src,stream);
  }
};
struct Guard { int resets=0; void AfterReset(){++resets;} };
struct Engine {
  unsigned max_context(){return 131072;}
  int stream(){return 0;}
};
struct Access {std::mutex mutex; Engine value; Engine* engine=&value;};
}
namespace gufo::cache {
struct Slot {
  bool restoring=false, failed=false, has_logits=false;
  std::mutex restore_mutex;
  std::vector<ComponentPosition> expected;
  std::vector<std::vector<std::pair<size_t,size_t>>> coverage;
  models::nemochonk::StateMeta meta;
  models::nemochonk::Session target;
  auto& session(){return target;}
  models::nemochonk::Guard guard_;
  bool guarded=false;
  void GuardAll(){guarded=true;}
  void ReleaseAll(){guarded=false;}
};
}
namespace gufo::models::nemochonk {
struct NemoChonkCacheAdapter {
  Access access;
  Access* access_=&access;
  StateLayout layout_;
  std::vector<cache::ComponentDescriptor> descriptors_;
  bool fail_fence=false;
  explicit NemoChonkCacheAdapter(const Config& cfg):layout_(cfg,true) {
    for(auto& c:layout_.components()) descriptors_.push_back(c.descriptor);
  }
  cache::Slot& AsSlot(cache::Slot& s){return s;}
  void SettleEngine(){if(fail_fence) throw std::runtime_error("fence");}
  int Done(){return 0;}
  int Submit(cache::Stream&,auto copy){copy(nullptr);return Done();}
  void BeginRestore(cache::Slot&,Positions);
  int CopyRowsIn(cache::Slot&,cache::ComponentId,Rows,Rows,View,cache::Stream&);
  int LoadPrivate(cache::Slot&,cache::ComponentId,View,cache::Stream&);
  int LoadPrivatePiece(cache::Slot&,cache::ComponentId,size_t,View,cache::Stream&);
  bool Validate(cache::Slot&,Positions);
  bool Invalidate(cache::Slot&) noexcept;
};
@RESTORE@

// Proposed host transaction only. Each immutable blob represents one owned
// component. The generation, prefix and draft identities are external guards.
constexpr unsigned N=257;
struct Key {
  int load=1, prefix=2, draft=3, generation=4;
  bool operator==(const Key&) const =default;
};
struct Snapshot {
  Key key;
  RowCheckpoints rows{{Family::Nano,N},4};
  std::vector<cache::ComponentPosition> positions;
  Buffers data;
  Size charge=0;
};
using Pin=std::shared_ptr<const Snapshot>;
enum class Fault {none,segment2,cancel,fence};
Pin capture(NemoChonkCacheAdapter& a,Size available, Fault fault, const Pin& current) {
  const auto& l=a.layout_;
  const auto required=l.PrivateBytes()+Layout{Family::Nano,N}.size(N);
  if(available<required) return {};
  auto stage=std::make_shared<Snapshot>();
  stage->positions=l.Positions(N);
  stage->data.resize(stage->positions.size());
  auto fill=[&](const StateComponent& c){
    auto d=c.descriptor;
    auto i=d.id.value-1;
    auto bytes=d.row_bytes*stage->positions[i].valid_rows+d.state_bytes;
    stage->data[i].assign(bytes,std::byte(i+1));
    stage->charge+=bytes;
    if(c.part==Part::kMeta) {
      StateMeta m;
      m.position=N; m.mtp=1; m.logits_valid=1; m.gdp_blocks=32; m.mqa_blocks=8;
      std::memcpy(stage->data[i].data(),&m,sizeof m);
    }
    return bytes;
  };
  int segment=0;
  try {
    stage->rows.append(4,0,N,[&](Size offset,Size count){
      assert(!current || current->key.generation!=stage->key.generation);
      assert(stage->rows.layout.offset(segment)==offset);
      Size seen=0;
      for(auto& c:l.components())
        if(HasRows(c.descriptor.kind) && IsMtpRows(c.part)==bool(segment)) {
          seen+=fill(c);
          if(segment==1 && fault==Fault::segment2) throw 2;
        }
      assert(seen==count);
      ++segment;
    });
  } catch(int e) {
    assert(e==2 && segment==1 && !stage->rows.covers(4,N));
    return {};
  }
  for(auto& c:l.components()) if(!HasRows(c.descriptor.kind)) {
    if(fault==Fault::cancel && c.part==Part::kMtpHidden) return {};
    fill(c);
  }
  assert(stage->charge==required && stage->rows.covers(4,N));
  if(fault==Fault::fence) return {};
  return stage;
}

enum class Stop {none,second,partial,cancel,fence,meta,overrun,corrupt};
struct Restore {
  NemoChonkCacheAdapter& a;
  cache::Slot slot;
  cache::Stream stream;
  bool published=false;
  bool apply(Pin source,Key requested,Stop fault=Stop::none,int omitted=-1) {
    assert(!published);
    if(!source || source->key!=requested) return false;
    auto& s=*source;
    if(!s.rows.covers(requested.generation,N)) return false;
    if(slot.target.data.empty())
      for(const auto& b:s.data) slot.target.data.emplace_back(b.size(),std::byte{0});
    a.BeginRestore(slot,s.positions);
    assert(slot.guarded && slot.restoring && !slot.has_logits);
    int segment=0;
    try {
      s.rows.restore(requested.generation,N,[&](Size offset,Size bytes){
        assert(offset==s.rows.layout.offset(segment));
        Size n=0;
        for(auto& c:a.layout_.components()) {
          auto d=c.descriptor;
          if(!HasRows(d.kind) || IsMtpRows(c.part)!=bool(segment)) continue;
          int i=d.id.value-1;
          n+=s.data[i].size();
          if(i==omitted) continue;
          if(segment && fault==Stop::second) throw 2;
          auto end=s.positions[i].valid_rows;
          if(fault==Stop::partial && c.part==Part::kMtpValue) --end;
          a.CopyRowsIn(slot,d.id,0,end,View(s.data[i]).first(end*d.row_bytes),stream);
        }
        assert(n==bytes);
        ++segment;
      });
      for(auto& c:a.layout_.components()) {
        auto d=c.descriptor;
        int i=d.id.value-1;
        if(HasRows(d.kind) || i==omitted) continue;
        auto raw=View(s.data[i]);
        if(c.part==Part::kMtpHidden && fault==Stop::overrun)
          a.LoadPrivatePiece(slot,d.id,1,raw,stream);
        if(c.part==Part::kGdpConv) {
          size_t split=raw.size()/2;
          a.LoadPrivatePiece(slot,d.id,split,raw.subspan(split),stream);
          a.LoadPrivatePiece(slot,d.id,0,raw.first(split),stream);
        } else a.LoadPrivate(slot,d.id,raw,stream);
      }
    } catch(int e) {
      assert(e==2 && segment==1 && slot.restoring && !slot.failed);
      assert(std::ranges::any_of(slot.target.data,[](auto& v){return v.front()!=std::byte{};}));
      return false; // a callback failure outside adapter calls does not set failed
    } catch(const std::invalid_argument&) {
      assert(fault==Stop::overrun && slot.failed);
      return false;
    }
    if(fault==Stop::cancel) return false; // all pieces submitted, before commit
    if(fault==Stop::meta) ++slot.meta.position;
    if(fault==Stop::fence) a.fail_fence=true;
    if(fault==Stop::corrupt) slot.target.data.back().back()^=std::byte{1};
    if(!a.Validate(slot,s.positions)) return false;
    assert(!slot.restoring && !slot.failed && slot.has_logits && slot.target.position==N);
    assert(!std::memcmp(&slot.meta,s.data[0].data(),sizeof(StateMeta)));
    for(size_t i=1;i<s.data.size();++i) {
      if(s.data[i]!=slot.target.data[i]) {
        assert(fault==Stop::corrupt && i==s.data.size()-1);
        return false;
      }
    }
    return published=true;
  }
  explicit Restore(NemoChonkCacheAdapter& adapter):a(adapter){}
};

void check() {
  Config cfg;
  cfg.blocks.resize(40);
  for(unsigned i=4;i<40;i+=5) cfg.blocks[i].mixer=Mixer::kMqa;
  NemoChonkCacheAdapter a(cfg);
  auto bytes=Layout{Family::Nano,N}.size(N)+a.layout_.PrivateBytes();
  Pin active=capture(a,bytes,Fault::none,{});
  assert(active && active->data.size()==94 && active->charge==bytes);
  auto prior=std::make_shared<Snapshot>(*active);
  prior->key.generation=3;
  prior->rows.epoch=3;
  for(size_t i=1;i<prior->data.size();++i)
    std::ranges::fill(prior->data[i],std::byte{0xab});
  Pin previous=prior;
  prior.reset();
  for(auto f:{Fault::segment2,Fault::cancel,Fault::fence,Fault::none}) {
    auto next=capture(a,bytes-(f==Fault::none),f,previous);
    assert(!next && previous->rows.covers(3,N));
    Restore intact(a);
    assert(intact.apply(previous,previous->key));
  }
  for(auto k:{Key{0},Key{1,0},Key{1,2,0},Key{1,2,3,0}}) {
    Restore r(a);
    assert(!r.apply(active,k) && !r.slot.guarded);
  }
  for(int i=0;i<94;++i) {
    Restore r(a);
    assert(!r.apply(active,Key{},Stop::none,i) && r.slot.failed && !r.published);
    assert(a.Invalidate(r.slot) && !r.slot.restoring);
  }
  for(auto f:{Stop::second,Stop::partial,Stop::cancel,Stop::fence,Stop::meta,Stop::overrun}) {
    Restore r(a);
    assert(!r.apply(active,Key{},f) && !r.published && r.slot.restoring);
    bool refused=false;
    try {a.BeginRestore(r.slot,active->positions);} catch(const std::logic_error&) {refused=true;}
    assert(refused);
    if(f==Stop::fence) {
      assert(!a.Invalidate(r.slot) && r.slot.failed);
      a.fail_fence=false;
    }
    assert(a.Invalidate(r.slot) && !r.slot.failed && !r.slot.restoring &&
           !r.slot.has_logits && r.slot.guard_.resets==1);
    // Reuse the same buffers containing stale bytes after confirmed reset.
    assert(r.apply(previous,previous->key));
  }
  Restore corrupted(a);
  assert(!corrupted.apply(active,Key{},Stop::corrupt) && !corrupted.published);
  assert(!corrupted.slot.failed && !corrupted.slot.restoring && corrupted.slot.target.position==N);
  assert(a.Invalidate(corrupted.slot));
  auto wrong=active->positions;
  wrong.back()=wrong.front();
  Restore invalid(a);
  bool rejected=false;
  try {a.BeginRestore(invalid.slot,wrong);} catch(const std::invalid_argument&) {rejected=true;}
  assert(rejected && !invalid.slot.guarded);
  std::weak_ptr<const Snapshot> owner=active;
  Pin lease=active;
  active.reset();
  Restore target(a);
  assert(!owner.expired() && target.apply(lease,Key{}));
  lease.reset();
  assert(owner.expired() && target.published);
  std::cout<<"components=94 omissions=94 capture_rejections=4 restore_rejections=6 "
           <<"identity_rejections=4 byte_mismatch=1 position="<<N<<" bytes="<<bytes<<" device=0\n";
}
}
int main(){production::drain();gufo::models::nemochonk::check();}
"""

if __name__ == "__main__":
    check(Path(sys.argv[1]))
