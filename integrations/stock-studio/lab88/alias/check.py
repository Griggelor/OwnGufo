"""Compile Gufo excerpts with the actual G82 transform and simulated HIP/Windows."""
from pathlib import Path
import hashlib
import runpy
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
overlay = runpy.run_path(str(HERE.parents[1] / 'native82/apply.py'))
name = "src/runtime/hip/committed_backing.cpp"
fallback = "    if (hipHostMalloc(&data, bytes, hipHostMallocDefault) != hipSuccess)"
digests = {
    "pin": "4a2099976a76359f066868b8b559adfd355c7c66f1cfc4626e4962dd29dc0ced",
    "pr2690": "2aec3c4fcc51905eb67452a5b86364b7850841cda1e0ccc111ad66e94db7d9c4",
}
with tempfile.TemporaryDirectory(dir=HERE) as tmp:
    for mode in ("pin", "pr2690", "recheck"):
        source = "pin" if mode == "pin" else "pr2690"
        raw = (HERE / (source + ".inc")).read_text(encoding="utf-8")
        if hashlib.sha256(raw.encode()).hexdigest() != digests[source]:
            raise ValueError(f"{source} source drift")
        # The strict header normally includes HIP. Provide the narrow shim instead.
        fragment = overlay["transform"](name, raw).replace(
            '#include "src/runtime/hip/strict_vram.hpp"', '')
        if mode == "recheck":
            fragment = overlay['once'](fragment, fallback,
                                      "    if (strict71::CacheLimit(bytes)) return {};\n" + fallback)
        code = (HERE / 'harness.cpp.in').read_text().replace('G82_FRAGMENT', fragment)
        path = Path(tmp) / mode
        subprocess.run(["g++", "-x", "c++", "-std=c++20", "-pthread", "-fsanitize=undefined",
                        "-fno-sanitize-recover=all", "-D" + mode.upper() + "_CASE",
                        "-", "-o", str(path)], input=code, text=True, check=True, timeout=30)
        subprocess.run([str(path)], check=True, timeout=5)
