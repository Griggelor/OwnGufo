"""Compile the production host wait and fallback paths with deterministic HIP events."""
from pathlib import Path
import importlib.util
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('new73', root / 'native73/apply.py')
wave = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wave)


def test(clean):
    name = wave.prev.prev.NANO
    src = wave.transform(name, (clean / name).read_text())
    assert 'xh = counted ? nullptr : xh_all + C::kEmbd;' in src

    def fragment(start):
        i = src.index(start)
        return src[i:src.index('\n}', i)+2]

    wait = fragment("void SleepUntil(").replace("std::this_thread::", "clock_stub::")
    wide = fragment("bool Engine::WideFits() const")
    finish = fragment("void Engine::FinishPrefill(")
    assert 'Clock73::now() - started73' in finish
    head = fragment("void Engine::Head(")
    assert 'event=nano_head mode=screen' in head and 'event=nano_head mode=q8' in head
    code = r"""
#include <cassert>
#include <chrono>
#include <cstdio>
#include <mutex>
#include <string_view>
#include <cstdint>
#include "src/runtime/hip/heap_placement.hpp"
using hipEvent_t=int;
using hipError_t=int;
constexpr int hipSuccess=0,hipErrorNotReady=1;
static int ready{}, outcome{}, queries{}, yields{}, sleeps{}, syncs{};
namespace clock_stub {
void yield(){ ++yields; }
void sleep_for(std::chrono::microseconds t){ assert(t.count()==100); ++sleeps; }
}
int hipEventQuery(int){return ++queries<=ready ? hipErrorNotReady:outcome;}
int hipEventRecord(int,int){return 0;}
int hipGetLastError(){return 0;}
void Check(int rc, const char*){if(rc) throw rc;}
namespace gufo::hip::strict68 {
bool strict = true;
bool Enabled(){return strict;}
struct Gate {
 std::mutex lock;
 bool ok=false;
 int n=0;
 bool Check(std::string_view tag,std::size_t cost,bool page,bool plan) {
   assert(tag=="nano_wide_probe" && cost==(4ull<<20) && !page && plan);
   ++n;return ok;
 }
};
Gate& Policy(){static Gate g; return g;}
}
namespace mem {
int MemGetInfo(std::size_t* f,std::size_t* t){ *f=*t=1ull<<30; return 0; }
std::size_t HostAvailableBytes(){return 4ull<<30;}
std::size_t HostFreeFloorBytes(){return 2ull<<30;}
}
struct Arena {
 bool transient_mapped() const{return false;}
 std::size_t transient_bytes(int) const{return 0;}
};
struct Engine {
 Arena *prefill_arena_=nullptr;
 int *wide_scratch_=nullptr;
 std::size_t wide_bytes_=3ull<<20,kWideSpare=512ull<<20;
 int wide_set_=0,pass_ev_=0,stream_=0;
 bool WideFits() const;
 void FinishPrefill(const char*);
 void Synchronize(const char*){++syncs;}
};
""" + wait + "\n" + wide + "\n" + finish + r"""
int main() {
 using namespace gufo::hip::strict68;
 Engine e;
 assert(!e.WideFits() && Policy().n==1);
 Policy().ok=true;
 assert(e.WideFits() && Policy().n==2);
 int p=0; e.wide_scratch_=&p;
 assert(e.WideFits() && Policy().n==2);
 for(bool enabled:{false,true}) for(int length:{0,1,2,3,200}) for(int err:{0,7}) {
  strict=enabled;
  ready=length; outcome=err; queries=yields=sleeps=syncs=0;
  try {e.FinishPrefill("pass");assert(!err);}
  catch(int rc){assert(err==rc);}
  assert(queries==length+1 && syncs==int(!err));
  int quick=0;
#ifdef _WIN32
  if(enabled) quick=length<2?length:2;
#endif
  assert(yields==quick && sleeps==length-quick);
 }
}
"""
    with tempfile.TemporaryDirectory() as tmp:
        cpp, exe = Path(tmp)/"test.cpp", Path(tmp)/"test"
        cpp.write_text(code)
        for option in ([], ["-D_WIN32"]):
            subprocess.run(["g++", "-std=c++20", "-fsanitize=undefined", "-Wall", "-Wextra", "-Werror",
                            "-I", str(clean), *option, str(cpp), "-o", str(exe)], check=True)
            out = subprocess.run([exe], capture_output=True, timeout=15)
            assert not out.returncode, out.stderr
            assert out.stderr.count(b"event=nano_wait final_us=") == 5
    print("G73 strict optional pass and bounded HIP host waits PASS")


if __name__ == "__main__":
    test(Path(sys.argv[1]))
