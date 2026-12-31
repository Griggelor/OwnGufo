"""Cross-check suffix bounds against explicit causal positions and complete series."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import screen84
from test_baseline79 import HistoricalComparison, series


def check(ok):
    if not ok:
        raise AssertionError("screen")


def geometry():
    rng=random.Random(84)
    for case in range(1024):
        pos=rng.randrange(49152,81920)
        start=pos
        covered=total=groups=passes=0
        while pos<130000:
            length=min(130000-pos,rng.randint(1,32768))
            passes+=1
            for t in range(pos,pos+length,512):
                rows=min(512,pos+length-t)
                groups+=1
                end=t//16*16
                # Count whole blocks fully inside each 4096-element window.
                n=sum(1 for j in range(0,t,512) if j+512<=4096 or end-4096<=j and j+512<=end)
                covered+=n*512*rows
                total+=(t+16385)*rows+sum(range(rows))
            pos+=length
        width=dict(filtered_rows=(pos-start)*8,fallback_rows=0)
        if case%2:
            width["fallback_rows"]=1
            width["filtered_rows"]-=1
        f=dict(submitted=groups*8,checks=passes*8,overflows=case%2,enabled=1)
        got=screen84.prefill(dict(prefill_tokens=pos,cached_tokens=0,
                                  filter80=f,prefill_passes={"wide":width}))
        lo,hi=got["saved_scores_range_per_layer"]
        check(lo<=covered<=hi and total==got["logical_scores_per_layer"])
    print("1024 suffix bounds PASS")


def replay():
    with redirect_stdout(StringIO()):
        HistoricalComparison.setUpClass()
    with tempfile.TemporaryDirectory() as work:
        path=Path(work)/"sample.json"
        def execute(blob,valid):
            path.write_text(blob)
            p=subprocess.run([sys.executable,"-I","-B",HERE/"screen84.py",path],capture_output=True,timeout=20)
            check(p.returncode==int(not valid) and not p.stderr and b"private" not in p.stdout)
            result=json.loads(p.stdout)
            if not valid:
                check(result=={"status":"incomplete_or_invalid"})
            return result
        current=screen84.audit.read(HERE.parent/"engine67.json")["exe_sha256"]
        archived=screen84.audit.ENGINE82
        revisions=("G86","G85","G84","G83","G82R3","G82R2","G81R2","G81R3","G81R4","G81R5","G82","G82R1")
        passed=0
        for revision in revisions:
            g=86 if revision=="G86" else 85 if revision=="G85" else 84 if revision=="G84" else 83 if revision=="G83" else 82 if revision.startswith("G82") else 81
            data=series(g,HistoricalComparison.cases,HistoricalComparison.short)
            data["adapter_revision"]=revision
            digest=current if revision=="G86" else screen84.audit.ENGINE85 if revision=="G85" else screen84.audit.ENGINE84 if revision=="G84" else screen84.audit.ENGINE83 if revision=="G83" else screen84.audit.ENGINE82R3 if revision=="G82R3" else screen84.audit.ENGINE82R2 if revision=="G82R2" else archived if g==82 else screen84.audit.ENGINE81
            for run in data["runs"]:
                run["adapter_revision"]=revision
                run["run_info"]["engine"]=digest
            if revision=="G86" and current in (archived, screen84.audit.ENGINE85, screen84.audit.ENGINE84, screen84.audit.ENGINE83, screen84.audit.ENGINE82R3):
                # A pre-build checkout must reject a relabelled archive.
                execute(json.dumps(data),False)
                continue
            passed+=1
            out=execute(json.dumps(data),True)
            check(out["recommendation"] is None)
            for stage in ("text","image"):
                report=out[stage]
                check(report["prefill"]["logical_scores_per_layer"]==7358726760)
                check(report["prefill"]["saved_scores_range_per_layer"][1]==528089088)
                check(report["routes"]["tree_guided"]["accepted"]==4)
                check(report["routes"]["tree_guided"]["verify_us"]==14)
                check(report["routes"]["mtp_linear"]["rejected_all_verify_us"]==7)
                check(not any("guided" in key for key in report["eligible_fixed_prefix_cuts"]))
                upper=sum(x["verify_us"]+x["rounds"] for x in report["routes"].values())
                check(report["verification_upper_us"]==upper)
                # Independent check from the source histograms. A route may
                # combine zero-accept and accepted proposals.
                histogram=data["runs"][3+(stage=="image")]["requests"][0]["prefix83"]
                zero=sum(v["verify_us"] for k,v in histogram.items()
                         if k.endswith("_a0") and not k.endswith("_p0_a0"))
                check(report["zero_accept_verify_us"]==zero)
                margin=sum(v["rounds"] for v in histogram.values())+.501
                for rate in (100,130):
                    row=data["runs"][3+(stage=="image")]["requests"][0]
                    target=report["targets"][str(rate)]
                    remaining=row["decode_ms"]*1000-row["generated_tokens"]*1000000/rate-zero-margin
                    check(target["exceeds_zero_accept_verify_only"]==(remaining>0))
                    check(abs(target["gap_after_zero_accept_verify_us_min"]-max(0,remaining))<=.00051)
                    check(target["exceeds_verification_only"]==(
                        (row["decode_ms"]*1000-upper-.501)*rate>row["generated_tokens"]*1000000))
        execute('{"stage":"private",'+json.dumps(data)[1:],False)
        for edit in (lambda d:d.update(adapter_revision="G81R1"),
                     lambda d:d["runs"][3]["requests"][0].pop("prefix83"),
                     lambda d:d["runs"][4]["requests"][0]["filter80"].update(submitted=0),
                     lambda d:d["runs"][4]["cold_image_sample"].update(fresh=131072),
                     lambda d:d["runs"][4]["requests"][0].update(decode_ms=0),
                     lambda d:d["runs"][0].update(readback=False)):
            sample=deepcopy(data)
            edit(sample)
            execute(json.dumps(sample),False)
    print(passed, "synthetic series and", 7+len(revisions)-passed, "rejections PASS")


if __name__=="__main__":
    geometry()
    replay()
