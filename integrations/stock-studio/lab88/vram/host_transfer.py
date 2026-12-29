"""Replay the complete HIP control flow with host storage. Not a GPU test."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
SHIM = r"""
#include <cassert>
#define __host__
#define __device__
#define __global__
using hipError_t=int;
enum {hipSuccess,hipMemcpyDeviceToHost,hipMemcpyDeviceToDevice};
struct hipDeviceProp_t {const char* gcnArchName="gfx1151";int warpSize=32;};
struct Dim {unsigned x;};
constexpr Dim blockIdx{0},blockDim{1},threadIdx{0},gridDim{1};
void atomicAdd(unsigned* p,unsigned n){*p+=n;}
int hipSetDevice(int n){return n;}
int hipGetDeviceProperties(hipDeviceProp_t*,int n){return n;}
int hipGetLastError(){return 0;}
int hipDeviceSynchronize(){return 0;}
int hipMemGetInfo(size_t* available,size_t* total){*available=*total=16ull<<30;return 0;}
int hipMalloc(void** p,size_t bytes){*p=std::malloc(bytes);return !*p;}
int hipFree(void* p){std::free(p);return 0;}
int hipMemset(void* p,int x,size_t bytes){std::memset(p,x,bytes);return 0;}
int hipMemcpy(void* dst,const void* src,size_t n,int kind){
  assert(kind==hipMemcpyDeviceToDevice || (kind==hipMemcpyDeviceToHost && n==sizeof(unsigned)));
  std::memcpy(dst,src,n);
  return 0;
}
"""


def run():
    source = (HERE / "vram88.hip").read_text(encoding="utf-8")
    if hashlib.sha256(source.encode()).hexdigest() != "8f56785e487887bc9266002b1dcdda3613aaedf59fda68d45213c95ad37a0ac7":
        raise ValueError("operator drift")
    source = source.replace("#include <hip/hip_runtime.h>", SHIM)
    source = source.replace("values88<<<2048,256>>>", "values88")
    source = source.replace("PASS vram88 gfx1151 wave=32 d2d=1 host_payload=0", "CPU REPLAY ONLY")
    with tempfile.TemporaryDirectory() as work:
        exe = Path(work) / "host"
        subprocess.run(["g++", "-x", "c++", "-DGPU88", "-std=c++20", "-Wall", "-Wextra", "-Werror",
                        "-O3", "-", "-o", exe], input=source, text=True, check=True, timeout=60)
        result = subprocess.run([exe, "--run-gfx1151"], text=True, capture_output=True, timeout=180, check=True)
        lines = result.stdout.splitlines()
        if len(lines) != 9 or lines[-1] != "CPU REPLAY ONLY":
            raise ValueError("incomplete replay")
        for idx, family, sizes in [(0,"nano",(707787520,1424377600,1497598720)),
                                   (4,"qwen",(1297612800,2611361280,2745600000))]:
            for n, value, previous in zip((61440,123644,130000), sizes, (0,*sizes)):
                prefix = f"CASE family={family} n={n} delta={value-previous} rows={value} "
                if not lines[idx].startswith(prefix):
                    raise ValueError("unexpected delta")
                idx += 1
            if lines[idx] != f"VERIFIED family={family} old=61440 branch=123644 epoch=43 mutations=1":
                raise ValueError("rollback")
        print("CPU replay only. Both layouts, all bytes, branch invalidation and mutations passed.")


if __name__ == "__main__":
    if sys.argv[1:] != ["--full"]:
        raise SystemExit("Use --full with at least 7 GiB of free RAM. No device is used.")
    run()
