"""Compare the ceiling against explicit per-round sweeps, then check entire field reports."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import json
import random
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parent))
import suffix85
from test_baseline79 import HistoricalComparison, series


def check(ok):
    if not ok:
        raise AssertionError("suffix")


def sweep():
    rng = random.Random(85)
    for i in range(4096):
        p = rng.randint(2,7)
        simple = (f"tree_r{p+1}_d{p}_m0_greedy", f"mtp_r{p+1}_d{p}_m0_linear",
                  f"lookup_r{p+1}_d0_m0_linear")[i%3]
        name = f"{simple}_p{p}"
        hist = {}
        events = []
        for _ in range(rng.randint(1,32)):
            a, us = rng.randint(0,p), rng.randint(0,200)
            events.append((a,us))
            dst = hist.setdefault(f"{name}_a{a}",dict(rounds=0,verify_us=0))
            dst["rounds"] += 1
            dst["verify_us"] += us
        for other in ("tree_r4_d2_m1_greedy_p2_a0", "tree_r4_d3_m2_greedy_p2_a0",
                      "tree_r4_d3_m0_guided_p3_a0", "tree_r4_d3_m0_coupled_p3_a0",
                      "tree_r4_d0_m0_none_p3_a0", "guided_r4_d0_m0_linear_p3_a0",
                      "mtp_r2_d1_m0_linear_p1_a0"):
            hist[other] = dict(rounds=1,verify_us=999)
        got = suffix85.ceilings(hist)
        check(list(got)==[name])
        cell = got[name]
        # Build accepted/rejected bit sequences explicitly. The first
        # rejection, if any, must still be present after truncation.
        seq = [[True]*a + [False]*(p-a) for a,_ in events]
        def ok(bits,n):
            return sum(bits[:n]) == sum(bits) and (False in bits[:n]) == (False in bits)
        fixed = min(n for n in range(1,p+1) if all(ok(bits,n) for bits in seq))
        individual = [min(n for n in range(1,p+1) if ok(bits,n)) for bits in seq]
        check(cell["keep_all_observed"]==fixed)
        check(cell["fixed_removable"]==(p-fixed)*len(seq))
        check(cell["oracle_removable"]==sum(p-n for n in individual))
        check(cell["oracle_rounds"]==sum(n<p for n in individual))
        check(cell["oracle_verify_upper_us"]==sum(us+1 for (_,us),n in zip(events,individual) if n<p))
        check(cell["oracle_removable"]>=cell["fixed_removable"])
    print("4096 fixed and hindsight caps PASS")


def full():
    with redirect_stdout(StringIO()):
        HistoricalComparison.setUpClass()
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"data.json"
        def execute(blob,valid=True):
            path.write_text(blob)
            result=subprocess.run([sys.executable,"-I","-B",suffix85.__file__,path],
                                  capture_output=True,timeout=30)
            check(result.returncode == int(not valid) and not result.stderr and b"private" not in result.stdout)
            answer=json.loads(result.stdout)
            if not valid:
                check(answer=={"status":"incomplete_or_invalid"})
            return answer
        current=suffix85.audit.read(suffix85.HERE.parent/"engine67.json")["exe_sha256"]
        archived=suffix85.audit.ENGINE82
        revisions=("G86","G85","G84","G83","G82R3","G82R2","G81R2","G81R3","G81R4","G81R5","G82","G82R1")
        passed=0
        for rev in revisions:
            g=86 if rev=="G86" else 85 if rev=="G85" else 84 if rev=="G84" else 83 if rev=="G83" else 82 if rev.startswith("G82") else 81
            data=series(g,HistoricalComparison.cases,HistoricalComparison.short)
            data["adapter_revision"]=rev
            digest=current if rev=="G86" else suffix85.audit.ENGINE85 if rev=="G85" else suffix85.audit.ENGINE84 if rev=="G84" else suffix85.audit.ENGINE83 if rev=="G83" else suffix85.audit.ENGINE82R3 if rev=="G82R3" else suffix85.audit.ENGINE82R2 if rev=="G82R2" else archived if g==82 else suffix85.audit.ENGINE81
            for run in data["runs"]:
                run["adapter_revision"]=rev
                run["run_info"]["engine"]=digest
            if rev=="G86" and current in (archived, suffix85.audit.ENGINE85, suffix85.audit.ENGINE84, suffix85.audit.ENGINE83, suffix85.audit.ENGINE82R3):
                # A pre-build checkout must reject a relabelled archive.
                execute(json.dumps(data),False)
                continue
            passed+=1
            result=execute(json.dumps(data))
            for stage in ("text","image"):
                report=result[stage]
                bytes_=report["prefill"]["lab85_logical_sample_read_bytes_per_layer"]
                check(bytes_["baseline"]==2*bytes_["held"]==2*bytes_["reuse"]*2//5)
                for target in report["targets"].values():
                    check(not target["exceeds_verification_only"] or target["exceeds_suffix_only"])
                check(result["recommendation"] is None)
        execute('{"stage":"private",'+json.dumps(data)[1:],False)
        row=data["runs"][4]["requests"][0]
        next(iter(row["prefix83"].values()))["rounds"]+=1
        execute(json.dumps(data),False)
    print(passed, "synthetic series and", 2+len(revisions)-passed, "rejections PASS")


if __name__=="__main__":
    sweep()
    full()
