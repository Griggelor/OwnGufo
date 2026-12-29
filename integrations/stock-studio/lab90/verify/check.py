"""Compile the native single-session window meter and vary the prefix independently."""
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

here = Path(__file__).resolve().parent
patch = runpy.run_path(str(here.parents[1] / "native82/verify3.py"))
with tempfile.TemporaryDirectory() as work:
    root = Path(work)
    path = root / patch["SOURCE"]
    path.parent.mkdir(parents=True)
    path.write_bytes((Path(sys.argv[1]) / patch["SOURCE"]).read_bytes())
    patch["apply"](root)
    src = path.read_text()
    meter = src[src.index("struct VerifySlice82"):src.index("struct Session::PendingDecode")]
    body = src[src.index("bool Session::DecodeStep"):src.index("bool Session::DecodeBatchImpl")]
    if not body.index("FinishDecode(") < body.index("if (ok && pending.d2_proposed") < body.index("windows82[pending.sampled].Add"):
        raise ValueError("unverified measurements")
    code = "#include <algorithm>\n#include <cstdio>\n" + meter + r"""
int main() {
  VerifySlice82 meter[2];
  for (int i=0;i<129;++i) {
    meter[0].Add(false,7,5,4,0,1,1+i%6,100,200,300);
    meter[1].Add(true,7,2,2,1,0,1+i%4,1,2,3);
  }
}
"""
    exe = root/"test"
    subprocess.run(["g++", "-std=c++20","-Wall","-Wextra","-Werror","-x","c++","-","-o",exe],
                   input=code,text=True,check=True,timeout=30)
    lines = subprocess.run([exe],check=True,capture_output=True,text=True,timeout=5).stderr.splitlines()
    if len(lines)!=4:
        raise AssertionError(lines)
    for i, line in enumerate(lines):
        fields = dict(p.split("=") for p in line.split())
        sampled = i % 2
        n = 2 if sampled else 4
        kept = [1+j%(n+2) for j in range((i//2)*64,(1+i//2)*64)]
        accepted = [sum(k>p for p in range(1,n+1)) for k in kept]
        t = 64 if sampled else 6400
        expected = dict(event="qwen_verify82",sampled=sampled,rounds=64,proposed=448,
                        selected=128 if sampled else 320,neural=64*n,copied=64*sampled,
                        forced=64*(1-sampled),kept=sum(kept),accepted=sum(accepted),
                        above_three=64*(1-sampled),accepted_above_three=accepted.count(4),
                        host_prepare_us=t,host_forward_us=2*t,host_finish_us=3*t)
        if fields!={key:str(val) for key,val in expected.items()}:
            raise AssertionError((fields,expected))
    print("258 windows, two modes, four closed slices, two partial windows excluded")
