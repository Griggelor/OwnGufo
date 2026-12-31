"""Optional GCC scope/type check of all changed Nano host TUs without a HIP SDK."""
from pathlib import Path
import subprocess
import sys
import tempfile

HIP = """#pragma once
#include <cstddef>
#include <cstdint>
using hipStream_t = struct Stream*;
using hipEvent_t = struct Event*;
using hipGraph_t = struct Graph*;
using hipGraphExec_t = struct GraphExec*;
using hipMemGenericAllocationHandle_t = unsigned long long;
struct hipMemAccessDesc {};
struct hipMemAllocationProp {};
struct hipDeviceProp_t {
  char gcnArchName[32];
  int multiProcessorCount, warpSize;
  unsigned luidDeviceNodeMask;
  char luid[8];
};
using hipMemcpyKind = int;
using hipError_t = int;
enum {
  hipSuccess, hipErrorAssert, hipErrorContextIsDestroyed, hipErrorDeinitialized,
  hipErrorECCNotCorrectable, hipErrorIllegalAddress, hipErrorInvalidKernelFile,
  hipErrorLaunchFailure, hipErrorLaunchTimeOut, hipErrorNoDevice, hipErrorNotReady,
  hipErrorOutOfMemory, hipMemcpyDeviceToDevice, hipMemcpyDeviceToHost, hipMemcpyHostToDevice,
  hipStreamNonBlocking, hipHostMallocDefault, hipHostMallocNonCoherent,
  hipMemAdviseSetCoarseGrain, hipMemAttachGlobal, hipEventDisableTiming, hipDeviceAttributeIntegrated
};
using __half = _Float16;
struct uint2 { unsigned x,y; };
struct uint4 { unsigned x,y,z,w; };
struct float2 { float x,y; };
struct float4 { float x,y,z,w; };
const char* hipGetErrorString(int);
#define __host__
#define __device__
#define __forceinline__ inline
int hipEventCreate(hipEvent_t*);
int hipEventDestroy(hipEvent_t);
int hipEventElapsedTime(float*, hipEvent_t, hipEvent_t);
int hipEventQuery(hipEvent_t);
int hipEventRecord(hipEvent_t, hipStream_t);
int hipEventSynchronize(hipEvent_t);
int hipStreamWaitEvent(hipStream_t, hipEvent_t, unsigned);
"""
OTHER = """
DeviceGetAttribute DeviceSynchronize EventCreateWithFlags Free GetDevice GetDeviceProperties
GetLastError GraphInstantiate HostFree HostGetDevicePointer HostMalloc Malloc MallocManaged
MemAdvise MemCreate MemGetInfo MemMap MemUnmap Memcpy Memcpy2DAsync MemcpyAsync Memset
MemsetAsync PeekAtLastError StreamCreate StreamCreateWithFlags StreamDestroy StreamQuery
StreamSynchronize
""".split()


def validate(root):
    with tempfile.TemporaryDirectory() as work:
        stub = Path(work) / "hip"
        stub.mkdir()
        (stub / "hip_runtime.h").write_text(
            HIP + "".join(f"int hip{fn}(...);\n" for fn in OTHER), encoding="utf-8")
        for header in ("hip_runtime_api.h", "hip_fp16.h"):
            (stub / header).write_text('#include "hip_runtime.h"\n', encoding="utf-8")
        includes = ["-I"+str(d) for d in sorted((root / "src").rglob("include")) if d.is_dir()]
        for file in ("engine", "runner", "speculative"):
            unit = root / "src/models/nemochonk_nano" / f"nemochonk_{file}.cpp"
            subprocess.run(["g++", "-std=c++20", "-DENGINE_ENABLE_HIP=1", "-fsyntax-only",
                            "-Wall", "-Wextra", "-Wformat=2", "-Wconversion", "-Werror",
                            "-I"+work, "-I"+str(root), "-I"+str(root / "include"),
                            *includes, str(unit)], timeout=120, check=True)
            print("Host syntax with HIP declarations only:", unit.name)


if __name__ == "__main__":
    validate(Path(sys.argv[1]).resolve())
