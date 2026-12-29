"""Compile the applied G82 policy and inject a slot allocation failure before/after."""
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from native82 import apply as app


def take(src, start, end):
    i = src.index(start)
    return src[i:src.index(end, i)]


def claim(src):
    region = take(src, "      awaited = true;\n      if (!impl_->AwaitWrites(lock, *entry, *wait, cancelled, run_copies))",
                  "    if (entry->live) {")
    i = min(region.index("    if (pin && pin->active)"), region.index("    if (!live) {"))
    src = region[i:]
    assert src.count("std::make_shared<const std::uint8_t>(0)") == 1
    return src.replace("std::make_shared<const std::uint8_t>(0)", "create_branch()")


def check_code(path, orig, after):
    backing = after[app.BACKING]
    header = take(backing, "namespace gufo::hip::strict82 {", "}  // namespace gufo::hip::strict82") + "}"
    assert backing.count("strict71::CacheLimit(strict82::Current().WithMargin(bytes))") == 2
    gate = take(backing, "    const auto& policy82 =", "    const auto plan = adapter->BackingPlan(budget);")
    cache = take(backing, "namespace gufo::hip::strict71 {", "}  // namespace gufo::hip::strict71") + "}"
    declarations = set()
    for name in app.CAPACITY:
        assert header in after[name]
        declarations.add(take(after[name], "  const Bytes allowance82 =", "  auto& gate = strict68::Policy();"))
    admission, = declarations
    cxx = r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <stdexcept>
#include <string_view>
#include <vector>
namespace gufo::hip::strict68 {
using Bytes = std::uint64_t;
constexpr Bytes kHostFloor = 8192ull << 20;
inline bool Enabled() { return std::getenv("STRICT") != nullptr; }
}
HEADER
namespace gufo::platform {
std::uint64_t ram, commit;
std::uint64_t StrictAvailableBytes() { return ram; }
std::uint64_t LiveCommitBytes() { return commit; }
}
#define _WIN32
CACHE_CHECK
#undef _WIN32
namespace gufo::hip::strict71 {
using strict68::Bytes;
void commit(Bytes budget) {
GATE
}
Bytes admission(bool nano) {
  struct { Bytes host_bytes; } need{2391500};
  auto Add = [](Bytes a, Bytes b) { return a+b; };
ADMISSION
  return host;
}
}
struct Entry {
  bool reserved{true}, busy{}, adapted{};
  int used{};
  std::shared_ptr<const std::uint8_t> branch, durable{std::make_shared<const std::uint8_t>(1)};
};
struct Pin { bool active{true}; unsigned slot{}; void Disarm(){active=false;} };
struct Owner { int clock{}; std::vector<Entry*> entries; };
void exercise(bool fixed, bool live) {
  Entry item;
  auto* entry=&item;
  Pin reservation;
  Pin* pin=&reservation;
  auto held=std::make_shared<int>(0);
  auto* pinned_slot=&held;
  Owner owner{0,{entry}};
  Owner* impl_=&owner;
  bool adapted=true, fault=true;
  auto create_branch=[&](){
    if(fault) throw std::bad_alloc();
    return std::make_shared<const std::uint8_t>(0);
  };
  auto acquire=[&](){
    if(fixed){
NEW
    } else {
OLD
    }
  };
  try { acquire(); assert(live); }
  catch(const std::bad_alloc&) {
    assert(!live && item.durable && !item.branch);
    if(!fixed) {
      assert(!held && item.busy && !item.reserved && !pin->active && owner.clock==1);
      return;
    }
    assert(held && !item.busy && item.reserved && pin->active && !owner.clock && !item.adapted);
    fault=false;
    acquire();
  }
  assert(!held && item.busy && !item.reserved && !pin->active && owner.clock==1);
  assert(bool(item.durable)==live && bool(item.branch)!=live);
}
int main() {
  using namespace gufo::hip;
  const auto mib=1ull<<20;
  for(const char* bad : {"","-1","+1"," 1","1 ","2049","90000","1.5","2x","0x20"}) {
    const auto p=strict82::Parse(bad);
    assert(!p.active && p.Admission()==2048*mib);
  }
  assert(!strict82::Parse(nullptr).active);
  for(unsigned n=0;n<=2048;n++) {
    auto p=strict82::Parse(std::to_string(n).c_str());
    assert(p.active && p.cap==n*mib && p.Admission()==(n<1024?1024:n)*mib);
    assert(p.WithMargin(p.cap)==p.cap+512*mib && p.WithMargin(UINT64_MAX-1)==UINT64_MAX);
  }
  unsetenv("OWNGUFO_NANO_CACHE82");
  setenv("OWNGUFO_NANO_CACHE82","512",1);
  auto active=strict68::Enabled();
  assert(strict71::admission(true)==2391500+(active?1024:2048)*mib);
  assert(strict71::admission(false)==2391500+2048*mib);
  if(active) {
    auto grow=[&](){return strict71::CacheLimit(strict82::Current().WithMargin(128*mib));};
    using namespace gufo::platform;
    ram=commit=(8192+512+128)*mib;
    assert(!grow());
    --ram;
    assert(!strict71::CacheLimit(128*mib));
    assert(std::string_view(grow())=="host_reserve");
    ++ram;
    --commit;
    assert(std::string_view(grow())=="commit_reserve");
    ram=commit=0;
    assert(grow()!=nullptr);
  }
  setenv("OWNGUFO_NANO_CACHE82","2048",1);
  strict71::commit(512*mib);
  try { strict71::commit(512*mib+1); assert(!active); }
  catch(const std::invalid_argument&) { assert(active); }
  for(bool live : {false,true}) for(bool fixed : {false,true}) exercise(fixed,live);
}
'''
    for key, contents in (("CACHE_CHECK",cache), ("HEADER",header), ("GATE",gate), ("ADMISSION",admission),
                          ("NEW",claim(after[app.CACHE])), ("OLD",claim(orig[app.CACHE]))):
        assert cxx.count(key) == 1
        cxx = cxx.replace(key, contents)
    test = path/"host.cpp"
    test.write_text(cxx)
    subprocess.run(["g++", "-std=c++20", "-Wall", "-Wextra", "-Werror", "-O1", "-g",
                    "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie",
                    str(test), "-o", str(path/"host")], check=True)
    for strict in ([], ["STRICT=1"]):
        subprocess.run(["env", "-u", "STRICT", *strict, str(path/"host")], check=True)


def main(root):
    with tempfile.TemporaryDirectory() as temp:
        dest = Path(temp)
        orig = {}
        for name in app.FILES:
            value = (root/name).read_text()
            orig[name] = value
            (dest/name).parent.mkdir(parents=True, exist_ok=True)
            (dest/name).write_bytes(value.replace("\n", "\r\n").encode())
        file = dest/app.CACHE
        good = file.read_bytes()
        file.write_bytes(good + b"// incompatible source")
        try:
            app.apply(dest)
        except ValueError as ex:
            assert "Upstream mismatch" in str(ex)
        else:
            raise AssertionError("late drift accepted")
        assert not (dest/app.HEADER).exists() and (dest/app.BACKING).read_text() == orig[app.BACKING]
        file.write_bytes(good)
        app.apply(dest)
        after = {name:(dest/name).read_text() for name in app.FILES}
        delta = {name for name in app.previous.FILES if after[name] != app.previous.transform(name, orig[name])}
        assert delta == app.CAPACITY | {app.BACKING}, delta
        assert b"\n" not in file.read_bytes().replace(b"\r\n",b"")
        check_code(dest, orig, after)
        print("G82 host policy, capacity parity, slot retry and pre-write drift checks PASS")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
