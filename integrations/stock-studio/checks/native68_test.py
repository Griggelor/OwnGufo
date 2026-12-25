"""python test_native68.py <clean-upstream>  (C++20 host compiler; no device)."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "native68"))
import apply

HIP = r"""
#pragma once
#include <cstdint>
#include <cstddef>
using U = std::uint64_t;
constexpr U G = 1ull << 30;
inline U free_bytes=12*G, total=20*G, outstanding=0;
inline int managed=0, device=0, pages=0, queries=0;
inline bool fail=false, hip_ok=true;
enum hipError_t { hipSuccess, hipErrorOutOfMemory };
enum {hipMemAttachGlobal,hipMemAdviseSetCoarseGrain,hipDeviceAttributeIntegrated};
struct hipDeviceProp_t {
  char gcnArchName[32]="gfx1151";
  unsigned luidDeviceNodeMask=0;
  char luid[8]{};
};
inline hipError_t hipGetDevice(int* d){ *d=0; return hipSuccess; }
inline hipError_t hipGetDeviceProperties(hipDeviceProp_t*, int){ return hipSuccess; }
inline hipError_t hipDeviceGetAttribute(int* i,int,int){ *i=1; return hipSuccess; }
inline hipError_t hipMemGetInfo(std::size_t* f,std::size_t* t){
  ++queries; *f=free_bytes; *t=total; return hip_ok ? hipSuccess : hipErrorOutOfMemory;
}
inline hipError_t hipGetLastError(){return hipSuccess;}
inline hipError_t hipMemAdvise(void*,std::size_t,int,int){return hipSuccess;}
inline hipError_t hipMallocManaged(void**,std::size_t,int){ ++managed; return hipSuccess;}
inline hipError_t hipMalloc(void**,std::size_t){ ++device; return fail?hipErrorOutOfMemory:hipSuccess;}
inline hipError_t hipMemCreate(int*,std::size_t,int*,unsigned){ ++pages; return hipSuccess;}
"""

TEST = r"""
#include "src/runtime/hip/managed_alloc.hpp"
#include <cassert>
#include "gate.inc"
namespace gufo::platform {
std::optional<GpuLocalBudget> gpu = GpuLocalBudget{13*G,5*G,16*G};
std::optional<HostMemory> ram = HostMemory{32*G,8*G};
std::optional<GpuLocalBudget> QueryGpuLocalBudget(std::span<const std::uint8_t,8>, unsigned node) noexcept {
  assert(node==0); return gpu;
}
std::optional<HostMemory> QueryHostMemory(){return ram;}
}
using namespace gufo::hip;
using namespace gufo::platform;
int main(int argc, char**) {
  void* p=nullptr;
  if (argc>1) {
    fail=true;
    assert(AllocateDevice(&p,G)==hipSuccess && managed==1 && device==1);
    return 0;
  }
  assert(WeightAllocator(4*G).Allocate(&p,G)==hipSuccess);
  assert(device==1 && managed==0);
  assert(WeightAllocator(4*G+1).Allocate(&p,1)==hipErrorOutOfMemory);
  assert(device==1);
  gpu->budget_bytes--;
  assert(AllocateManaged(&p,4*G)==hipErrorOutOfMemory);
  gpu->budget_bytes+=2;
  assert(AllocateDevice(&p,4*G)==hipSuccess);
  --free_bytes;
  assert(AllocateDevice(&p,4*G)==hipErrorOutOfMemory);
  ++free_bytes;
  --ram->available_bytes;
  assert(AllocateDeviceOrManaged(&p,G)==hipErrorOutOfMemory);
  ++ram->available_bytes;
  hip_ok=false;
  assert(AllocateDevice(&p,G)==hipErrorOutOfMemory);
  hip_ok=true;
  const auto saved=gpu;
  gpu.reset();
  assert(AllocateDevice(&p,G)==hipErrorOutOfMemory);
  gpu=saved;
  gpu->usage_bytes=UINT64_MAX;
  assert(AllocateDevice(&p,G)==hipErrorOutOfMemory);
  gpu=saved;
  gpu->dedicated_bytes=0;
  assert(AllocateDevice(&p,G)==hipErrorOutOfMemory);
  gpu=saved;
  assert(AllocateDevice(&p,UINT64_MAX)==hipErrorOutOfMemory);
  assert(device==2);
  fail=true;
  assert(AllocateDevice(&p,G)==hipErrorOutOfMemory);
  assert(AllocateManaged(&p,G)==hipErrorOutOfMemory);
  assert(AllocateDeviceOrManaged(&p,G)==hipErrorOutOfMemory);
  assert(WeightAllocator(G).Allocate(&p,G)==hipErrorOutOfMemory);
  assert(device==6 && managed==0);
  fail=false;
  outstanding=4*G;
  int h=0;
  assert(strict68::Pages<false>(&h,G,&h,0)==hipErrorOutOfMemory);
  assert(strict68::Pages<true>(&h,G,&h,0)==hipSuccess && pages==1);
  outstanding=0;
  auto before=queries;
  for (int i=0;i<64;i++) assert(AllocateDevice(&p,1<<20)==hipSuccess);
  assert(queries==before+1);
  ram.reset();
  assert(AllocateDevice(&p,1)==hipErrorOutOfMemory);
  assert(device==70 && managed==0);
}
"""


def run(root):
    with tempfile.TemporaryDirectory() as work:
        dest = Path(work)
        for name in [*apply.FILES, "src/platform/os/gpu_budget.hpp", "src/platform/os/os_info.hpp",
                     *("src/runtime/hip/" + f + ".hpp" for f in
                       ("admission_memory", "heap_placement", "state_memory", "arch", "admission_query"))]:
            (dest / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / name, dest / name)
        last = dest / list(apply.FILES)[-1]
        clean = last.read_bytes()
        last.write_bytes(clean + b"// changed")
        try:
            apply.apply(dest)
            raise AssertionError("upstream mutation accepted")
        except ValueError as exc:
            assert "Upstream mismatch" in str(exc)
        assert not (dest / apply.HEADER).exists()
        last.write_bytes(clean.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        apply.apply(dest)
        for name, (_, calls, pages) in apply.FILES.items():
            src = (dest / name).read_text()
            if name != apply.MANAGED:
                assert src.count("::strict68::Device(") == calls
                assert src.count("::strict68::Pages<") == pages
                assert "hipMalloc(" not in src and "hipMemCreate(" not in src
        for name, data in {
            "hip/hip_runtime.h": HIP,
            "src/runtime/mem/ledger.hpp":
                "namespace gufo::mem { inline U LessOutstanding(U n) {return n>outstanding?n-outstanding:0;} }",
            "src/runtime/logging/logging.hpp":
                "namespace gufo::server { struct Logger {static void Info(const char*,std::string){} }; }",
            "test.cpp": TEST,
            "gate.inc": (dest / "src/runtime/hip/scratch_arena.cpp").read_text().split(
                "// Compiled once as C++20", 1)[1].split("\n", 1)[1],
            "hip17.cpp": '#include "src/runtime/hip/managed_alloc.hpp"\n'
                         'hipError_t use(void** p) {return gufo::hip::AllocateDevice(p,1);}', 
        }.items():
            (dest / name).parent.mkdir(parents=True, exist_ok=True)
            (dest / name).write_text(data)
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++17", "-Wall", "-Wextra", "-Werror",
                        "-DENGINE_ENABLE_HIP", "-I.", "-c", "hip17.cpp"], cwd=dest,
                       check=True, timeout=60)
        exe = dest / "strict.exe"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++20", "-Wall", "-Wextra", "-Werror",
                        "-DENGINE_ENABLE_HIP", "-I.", "test.cpp", "hip17.o", "-o", str(exe)], cwd=dest,
                       check=True, timeout=60)
        for switch in ("0", "1"):
            result = subprocess.run([str(exe)] + (["control"] if switch=="0" else []),
                                    env={**os.environ, "OWNGUFO_STRICT_VRAM": switch},
                                    check=True, capture_output=True, timeout=10)
            assert (b"event=strict_vram" in result.stderr) == (switch=="1")
        print("PASS strict and upstream control, mock HIP / DXGI / RAM")


if __name__ == "__main__":
    run(Path(sys.argv[1]))
