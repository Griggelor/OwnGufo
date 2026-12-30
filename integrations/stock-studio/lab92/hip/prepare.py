"""Generate both kernel bodies from pinned sources without changing either engine."""
from pathlib import Path
import runpy
import sys

here = Path(__file__).resolve().parent
lab = runpy.run_path(str(here.parent/"codegen/lds.py"))
qwen = runpy.run_path(str(here.parents[1]/"native83/qwen.py"))
source = (Path(sys.argv[1])/qwen["SOURCE"]).read_text()
control = qwen["transform"](source)
variant = lab["variant"](control, True)
out = Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
for path, text in (("current", control), ("rolled", variant)):
    a = text.index("// G83: fixed wave")
    b = text.index("template<int K, int T = 1>", a)
    code = text[a:b].replace("mul_mat_vec_q8_g83", path)
    if code.count("__syncthreads();") != int(path=="rolled"):
        raise ValueError("unexpected barrier count")
    (out/(path+".inc")).write_text(code)
