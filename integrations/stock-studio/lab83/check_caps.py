"""Independent prefix truncation and end-to-end report checks, no model."""
from contextlib import redirect_stdout
from copy import deepcopy
from fractions import Fraction
from io import StringIO
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import caps
from test_baseline79 import HistoricalComparison, series


def check(ok):
    if not ok:
        raise AssertionError("caps")


def verify_screen():
    tested = 0
    for p in range(2,8):
        for obs in product(range(p+1), repeat=3):
            hist = dict(rounds=3, accepted=sum(obs), round_us=17,
                        at_least=[sum(a>=i for a in obs) for i in range(1,p+1)])
            for budget in (0,1,7,16):
                result = caps.screen(hist,budget)
                check(len(result) == (p-1 if sum(obs) else 0))
                for width, cell in enumerate(result,1):
                    kept = sum(min(a,width) for a in obs)
                    valid = [cut for cut in range(17)
                             if Fraction(kept,17-cut) > Fraction(sum(obs),17)]
                    check(cell["lost_drafts"] == sum(obs)-kept)
                    check(cell["min_recorded_us_to_save"] == min(valid))
                    check(cell["excluded_even_if_verify_free"] == (min(valid)>budget))
                    tested += 1
    print("truncations",tested)


def replay(revision):
    with redirect_stdout(StringIO()):
        HistoricalComparison.setUpClass()
    data = series(81,HistoricalComparison.cases,HistoricalComparison.short)
    data["adapter_revision"] = revision
    engine = caps.audit.read(caps.ROOT/"engine67.json")["exe_sha256"]
    for run in data["runs"]:
        run["adapter_revision"] = revision
        run["run_info"]["engine"] = engine
    result = caps.analyze(data)
    check(result["image"] and result["text"] and result["recommendation"] is None)
    with tempfile.TemporaryDirectory() as work:
        path = Path(work)/"sample.json"
        def execute(blob, valid):
            path.write_text(blob)
            proc = subprocess.run([sys.executable,"-I","-B",HERE/"caps.py",path],capture_output=True,timeout=20)
            check(proc.returncode == int(not valid) and not proc.stderr and b"private" not in proc.stdout)
            check(json.loads(proc.stdout)==(result if valid else {"status":"incomplete_or_invalid"}))
        execute(json.dumps(data),True)
        execute('{"stage":"private",'+json.dumps(data)[1:],False)
        for edit in (lambda d:d.update(adapter_revision="G81R1"),
                     lambda d:d["runs"][3]["requests"][0].pop("prefix83"),
                     lambda d:d["runs"][4]["verification_profile"][0].update(prefix83={"private":1}),
                     lambda d:d["runs"][4]["cold_image_sample"].update(fresh=131072),
                     lambda d:d["runs"][0].update(readback=False)):
            sample = deepcopy(data)
            edit(sample)
            execute(json.dumps(sample),False)
    print("synthetic series and 6 rejections PASS")


if __name__=="__main__":
    verify_screen()
    replay("G81R2")
    replay("G81R3")
