"""Build the seed-block replay from the actual HIP fragments, with negative controls."""
from pathlib import Path
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import reuse

with tempfile.TemporaryDirectory() as work:
    dest=Path(work)
    body=(HERE/"wave84.cpp").read_text()
    seed=(HERE/"seed.inc").read_text()
    (dest/"ranges84.inc").write_text(reuse.RANGES.replace("__device__ ",""))
    exe=dest/"wave"
    for old,new in (("",""), ("__syncthreads();",""), ("hi84*16,kWave","0,kWave"),
                    ("seeded[tid84];","std::min(unsigned(cap84),seeded[tid84]);"),
                    ("i+8192","i+8191"),("1u<<(lane&15)","1u<<((lane+1)&15)")):
        (dest/"seed.inc").write_text(seed.replace(old,new,1) if old else seed)
        flags=[] if old else ["-O1","-no-pie","-fsanitize=address,undefined","-fno-sanitize-recover=all"]
        subprocess.run(["g++","-x","c++","-std=c++20","-fno-strict-aliasing","-Wall","-Wextra","-Werror",
                        "-Wno-unknown-pragmas",*flags,"-o",exe,"-"],input=body,text=True,cwd=dest,check=True)
        result=subprocess.run([exe],cwd=dest,text=True,capture_output=True,timeout=120)
        if old:
            if result.returncode!=2 or "wave check failed" not in result.stderr:
                raise RuntimeError((old,result.returncode,result.stderr[:200]))
            print(old,result.stderr.strip(),flush=True)
        else:
            result.check_returncode() if not result.stderr else sys.exit(result.stderr)
            print(result.stdout.strip(),flush=True)
