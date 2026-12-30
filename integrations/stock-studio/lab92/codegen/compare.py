"""Compare HIP assembly from the verified Windows SDK. No model or driver needed."""
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile

root = Path.cwd()
sdk = Path(sys.argv[1])
driver = next((sdk/"lib/llvm/bin").glob("*clang-cl.exe"))
device = next(sdk.rglob("ockl.bc")).parent
here = Path(__file__).resolve().parents[2]
nano = Path("src/models/nemochonk_nano/hip")
qwen = Path("src/families/qwen/qwen4exp_mmq/mmvq.hip.cpp")
sources = [nano/("nemochonk_"+suffix+".hip") for suffix in (
    "draft_head", "mega_batch", "sparse_gemv", "mega_gdp", "kernels")] + [qwen]
wanted = ("SignScoresChunkTopKernel", "SignChunkTopLanesKernel", "ColGemvPartialKernel",
          "GdpMegaKernel", "GdpBatchKernel", "GemvQ8", "mul_mat_vec_q8_g83", "BuildSignKernel")


def resources(assembly):
    result = []
    for m in re.finditer(r"(?ms)^\s*\.amdhsa_kernel\s+(\S+)(.*?)\.end_amdhsa_kernel", assembly):
        name, block = m.groups()
        data = {k:int(v) for k,v in re.findall(r"\.amdhsa_(\w+)\s+(\d+)", block)}
        key = next((k for k in wanted if k in name), None)
        if key:
            result.append(dict(name=name, kernel=key, vgpr=data["next_free_vgpr"],
                               scratch=data["private_segment_fixed_size"],
                               lds=data["group_segment_fixed_size"]))
    return result


def compare(revision, items=sources):
    result=[]
    with tempfile.TemporaryDirectory() as work:
        for path in items:
            assembly = Path(work)/"device.s"
            flags = (["-std=c++17", "-DGGML_HIP_NO_VMM", "-ffast-math", "-fno-finite-math-only"]
                     if path==qwen else ["-std=c++20"])
            args=[driver, "--driver-mode=g++", "-x", "hip", "--offload-device-only",
                  "--offload-arch=gfx1151", "--rocm-path="+sdk.as_posix(),
                  "--rocm-device-lib-path="+device.as_posix(), "-I.", "-Iinclude",
                  "-I"+(sdk/"include").as_posix(), "-DNDEBUG", "-DNOMINMAX",
                  "-DENGINE_ENABLE_HIP=1", "-Wno-unused-value", "-O3", *flags,
                  "-S", path, "-o", assembly]
            subprocess.run(args, check=True, timeout=360)
            text=assembly.read_text(encoding="utf-8")
            if "gfx1151" not in text or ".amdhsa_kernel" not in text:
                raise ValueError("unexpected device output")
            data=resources(text)
            print(revision, path, len(data), "selected entries", flush=True)
            result += [dict(file=path.name, **d) for d in data]
            assembly.unlink()
    for key in wanted:
        matches = [d for d in result if d["kernel"]==key]
        if matches:
            print(revision, key, len(matches), "vgpr/scratch/lds",
                  sorted(set((d["vgpr"], d["scratch"], d["lds"]) for d in matches)))
    required = {wanted[0], wanted[1], wanted[2], wanted[-1]}
    if nano/"nemochonk_draft_head.hip" in items and not required <= {d["kernel"] for d in result}:
        raise ValueError("missing Nano entry")
    if sum(d["kernel"]=="mul_mat_vec_q8_g83" for d in result) != (11 if revision!="G82R3" else 0):
        raise ValueError("unexpected Qwen instances")
    Path("build",revision+".json").write_text(json.dumps(result, indent=2))


def apply(folder, names):
    for name in names:
        subprocess.run([sys.executable,"-IB",here/folder/(name+".py"),root],check=True)


subprocess.run([driver,"--version"],check=True)
apply("native82",("apply","revision2","revision3"))
compare("G82R3")
apply("native83",("memory","draft","sampling","lookup","qwen"))
compare("G83")

# This experimental body never enters the native build or distribution.
original = qwen.read_bytes()
try:
    stage = runpy.run_path(str(Path(__file__).with_name("lds.py")))["variant"]
    base = qwen.read_text(encoding="utf-8")
    for rolled, label in ((False, "G83-LDS"), (True, "G83-Rolled")):
        qwen.write_text(stage(base, rolled), encoding="utf-8")
        compare(label, [qwen])
finally:
    qwen.write_bytes(original)
