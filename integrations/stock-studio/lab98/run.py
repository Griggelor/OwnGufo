"""Run reproducible G88 host tests starting with an untouched assembled G87 tree."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent


def run(program,*args):
    print("G88",program,flush=True)
    subprocess.run([sys.executable,"-IB",str(HERE/program),*map(str,args)],
                   check=True,timeout=420)


def check(before):
    run("check_archives.py")
    run("overlay.py",before)
    with tempfile.TemporaryDirectory() as tmp:
        after=Path(tmp)/"trial88"
        shutil.copytree(before,after,ignore=shutil.ignore_patterns(".git","__pycache__"))
        run("../native88/apply.py",after)
        run("prefill/host.py",before,after)
        for lab in ("gpu","mtp","lookup","head","width","index","checkpoint","streams"):
            run(lab+"/host.py",after)
        run("mtp/syntax.py",after)
        for program in ("mtp/exact.py","head/oracle.py","warm/test_warm.py","qwen/test_qwen88.py",
                        "continuation/test_continuation.py"):
            run(program)
    print("G88 host checks PASS")


if __name__=="__main__":
    check(Path(sys.argv[1]).resolve())
