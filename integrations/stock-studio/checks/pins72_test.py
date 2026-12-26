"""Run the real G71 and G72 HostAllocations owner with counted platform and HIP stubs."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import native72_test as gate

hip = gate.prior.baseline.HIP + r"""
inline int pins=0, frees=0, registrations=0, unregistrations=0;
inline bool fail_host=false;
constexpr int hipHostMallocDefault=0, hipHostRegisterMapped=1;
constexpr auto hipErrorInvalidValue=hipErrorOutOfMemory;
inline int mapped=1;
inline hipError_t hipHostMalloc(void** p, std::size_t n, unsigned flags) {
  ++pins;
  if(fail_host) return hipErrorOutOfMemory;
  *p=&mapped;
  if(n!=4096 || flags!=17) std::abort();
  return hipSuccess;
}
inline hipError_t hipHostRegister(void*,std::size_t,unsigned){++registrations;return hipSuccess;}
inline hipError_t hipHostFree(void* p){if(p!=&mapped) std::abort(); ++frees;return hipSuccess;}
inline hipError_t hipHostUnregister(void*){++unregistrations;return hipSuccess;}
"""
platform = r"""
#pragma once
#include <cassert>
namespace gufo::platform {
inline int anonymous=0, released=0, tried=0, unpinned=0;
inline bool windows=true, can_pin=false, no_commit=false;
inline std::uint64_t available=10*G;
inline bool DirectHostPin() noexcept { return windows; }
inline std::uint64_t StrictAvailableBytes() { return available; }
inline void* CommitZeroedPages(std::size_t n) {
  assert(n==4096);
  ++anonymous;
  return no_commit?nullptr:&anonymous;
}
inline int PinHostPages(void* p,std::size_t n) {
  assert(p==&anonymous && n==4096);
  ++tried;
  return !windows && can_pin ? 3 : -1;
}
inline void ReleaseCommittedPages(void* p,std::size_t n) {
  assert(p==&anonymous && n==4096); ++released;
}
inline void UnpinHostPages(int pin) { assert(pin==3); ++unpinned; }
}
"""
cases = r"""
#include <cstdlib>
#include "src/runtime/hip/host_allocations.cpp"
using namespace gufo::platform;
using namespace gufo::hip;
int main() {
  void* p=&anonymous;
  HostAllocations buffers;
  assert(buffers.Allocate(&p,0)==hipSuccess && !p && !pins);
  if (strict68::Enabled()) {
    available=8*G+4095;
    assert(buffers.Allocate(&p,4096,17)==hipErrorOutOfMemory);
    assert(!p && !anonymous && !pins);
    available=8*G+4096;
  }
  for(int i=0;i<64;i++){
    assert(buffers.Allocate(&p,4096,17)==hipSuccess && p==&mapped);
    assert(buffers.PinnedBytes()==0);
  }
  buffers.Reset();
  buffers.Reset();
  assert(anonymous==EXPECTED && released==EXPECTED && tried==EXPECTED);
  assert(frees==64 && pins==64 && registrations==0);
  std::printf("G%d windows %s anonymous=%d release=%d hip=%d frees=%d\n",
              VERSION,strict68::Enabled()?"strict":"stock",anonymous,released,pins,frees);
  fail_host=true;
  assert(buffers.Allocate(&p,4096,17)==hipErrorOutOfMemory && !p);
  buffers.Reset();
  assert(frees==64 && pins==65);
  fail_host=false;
  windows=false;
  assert(buffers.Allocate(&p,4096,17)==hipSuccess && p==&mapped);
  buffers.Reset();
  assert(frees==65 && pins==66 && registrations==0);
  can_pin=true;
  assert(buffers.Allocate(&p,4096,17)==hipSuccess && p==&anonymous);
  assert(buffers.PinnedBytes()==4096 && registrations==1);
  buffers.Reset();
  assert(unregistrations==1 && unpinned==1 && released==anonymous);
  no_commit=true;
  assert(buffers.Allocate(&p,4096,17)==hipErrorOutOfMemory && !p && pins==66);
}
"""


def test(clean, version):
    wave = gate.wave
    with tempfile.TemporaryDirectory() as work:
        dest = Path(work)
        def write(path, data):
            file = dest / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(data)
        source = (clean / wave.PINS).read_text()
        # The owner is byte-identical across the two upstream revisions.
        import hashlib
        assert hashlib.sha256(source.encode()).hexdigest() == wave.FILES[wave.PINS][0]
        transform = wave.transform if version == 72 else wave.prev.transform
        write(wave.PINS, transform(wave.PINS, source))
        write(wave.HEADER, (wave.HERE.parent / "native68/strict_vram.hpp").read_text())
        for name in ("host_allocations.hpp", "heap_placement.hpp"):
            name = "src/runtime/hip/" + name
            write(name, (clean / name).read_text())
        write("hip/hip_runtime.h", hip)
        write("src/platform/os/page_pin.hpp", platform)
        write("src/platform/os/pages.hpp", "")
        write("test.cpp", cases)
        exe = dest / "owner"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++20", "-Wall", "-Wextra", "-Werror",
                        "-I.", f"-DVERSION={version}", f"-DEXPECTED={0 if version==72 else 64}",
                        "test.cpp", "-o", str(exe)], cwd=dest, check=True, timeout=60)
        for flag in ("0", "1"):
            subprocess.run([exe], env={**os.environ, "OWNGUFO_STRICT_VRAM": flag},
                           cwd=dest, check=True, timeout=10)


if __name__ == "__main__":
    for rev in (71,72):
        test(Path(sys.argv[1]), rev)
