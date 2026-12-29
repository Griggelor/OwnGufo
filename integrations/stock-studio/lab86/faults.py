"""Mutation tests for the CPU oracle and golden transcript. No GPU or model."""
from pathlib import Path
import subprocess
import sys
import tempfile

here = Path(__file__).resolve().parent
sys.path.insert(0,str(here))
import shortlist

if len(sys.argv)!=2:
    raise SystemExit("use a Gufo 07845ea9 checkout")
src = shortlist.generate(Path(sys.argv[1]),False)
gold = (here/"cpu.txt").read_bytes()
cases = [
    ("dense_query", "if(p==3) return (c*17+3)%11-5;", "if(p==3) return 0;", "collision control"),
    ("duplicate_slot", "return 128*local+((slot/2048)^(local&127));",
     "return 128*local+(local&127);", "mapping"),
    ("reverse_ties", "inverse86(arm,a)<inverse86(arm,b)", "inverse86(arm,a)>inverse86(arm,b)", "shortlist drift"),
    ("skip_exact", "for(int c=1;c<K;c+=1024)", "for(int c=1;c<1;c+=1024)", "full argmax"),
    ("reuse_best", "*best=-1000000;", "*best=0x7fffffff;", "shortlist drift"),
]
with tempfile.TemporaryDirectory() as work:
    exe = Path(work)/"fault"
    for label,old,new,why in cases:
        if src.count(old)!=1:
            raise ValueError(label)
        subprocess.run(["g++","-x","c++","-std=c++20","-O3","-","-o",exe],
                       input=src.replace(old,new),text=True,timeout=120,check=True)
        run = subprocess.run([exe],timeout=120,capture_output=True)
        if run.returncode!=1 or run.stderr!=f"FAIL short86 {why}\n".encode() or run.stdout==gold:
            raise ValueError((label,run.returncode,run.stderr[:96]))
        print(label,why,flush=True)
