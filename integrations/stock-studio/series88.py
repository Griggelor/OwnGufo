"""Independent, conservative re-evaluation of local paired G88 measurements."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from statistics import median
import sys

import pairs72
import profile87
import profile88


def content(parts):
    """Stream all four weights once, before the measured sessions. No filenames in the result."""
    second = parts.model.with_name(parts.model.name.replace("-00001-", "-00002-"))
    inputs = (parts.model, second, parts.draft, parts.mmproj)
    def stamp(st):
        return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns
    if None in inputs or len(set(inputs)) != 4:
        raise ValueError("weights")
    initial = tuple(stamp(p.stat()) for p in inputs)
    result = {}
    for key, path in zip(("first", "second", "mtp", "projector"), inputs, strict=True):
        checksum = sha256()
        with path.open("rb") as f:
            before = stamp(os.fstat(f.fileno()))
            while data := f.read(4 << 20):
                checksum.update(data)
            if not before[2] or before != stamp(os.fstat(f.fileno())):
                raise ValueError("file_changed")
        result[key] = checksum.hexdigest()
    if tuple(stamp(p.stat()) for p in inputs) != initial:
        raise ValueError("file_changed")
    return result


def require(ok):
    if not ok:
        raise ValueError("unmatched_series")


def version(series):
    versions = {r.get("package_version","G88") for r in series["runs"]}
    require(len(versions) == 1)
    actual = versions.pop()
    require(actual in ("G88","G89") and series.get("package_version",actual) == actual)
    return actual


def validate(series):
    version(series)
    exp = series["experiment"]
    order = profile88.plan(exp)
    require(series["verdict"]=="pass" and series["generation"]==88 and
            series["adapter_revision"]=="G88" and series["order"]==order and len(order)>=8 and
            series["requested_context"] in (8192,131072) and series["display_driver"]!="unknown")
    require(set(series["weights"])=={"first","second","mtp","projector"} and
            all(re.fullmatch(r"[a-f0-9]{64}",v) for v in series["weights"].values()))
    runs=series["runs"]
    measured=profile88.comparison(runs,exp)
    require(measured["comparable"] and measured==series["comparison"])
    ids=set()
    end=0
    for report in runs:
        info=report["run_info"]
        row,=report["requests"]
        require(report["reasons"]==[] and report["adapter_revision"]=="G88" and
                report["studio_sample"]["verified_fields"]==32 and
                report["requested_context"]==series["requested_context"] and
                info["engine"]==series["engine"] and info["model_stat"]==series["model"] and
                info["series_id"]==series["id"] and re.fullmatch("[a-f0-9]{24}",info["id"]) and
                info["id"] not in ids and end <= info["started_ms"] < info["ended_ms"])
        require(row["finish"]=="stop" and row["cache"]=="miss" and
                row["prefill_tokens"]==row["prompt_tokens"] and row["cached_tokens"]==0 and
                pairs72.rate_valid(row,"decode",row["generated_tokens"]) and
                pairs72.rate_valid(row,"prefill",row["prefill_tokens"]) and pairs72.clock_valid(row))
        require(profile87.same_work(runs[0],report) is True)
        ids.add(info["id"])
        end=info["ended_ms"]
    return ids


def delta(runs,metric):
    times=[x["requests"][0][metric] for x in runs[-8:]]
    return [round(times[b]-times[a],3) for a,b in ((0,1),(3,2),(5,4),(6,7))]


def evaluate(noise,trial):
    require(noise["experiment"]=="noise" and trial["experiment"] not in ("noise","observe"))
    a,b=validate(noise),validate(trial)
    require(version(noise)==version(trial))
    require(noise["id"]!=trial["id"] and not a.intersection(b))
    require(all(noise[k]==trial[k] for k in ("engine","model","weights","requested_context","display_driver")))
    x,y=noise["runs"][0],trial["runs"][0]
    require(x["studio_sample"]==y["studio_sample"] and x["run_info"]["scheme"]==y["run_info"]["scheme"]
            and profile87.same_work(x,y) is True)
    result=dict(experiment=trial["experiment"], trace73=True, automatic_promotion=False)
    for metric in ("decode_ms","client_ms"):
        spread=max(map(abs,delta(noise["runs"],metric)))
        values=delta(trial["runs"],metric)
        direction=("lower" if max(values)<-spread else "higher" if min(values)>spread else "unresolved")
        result[metric]=dict(max_control_ms=spread, paired_ms=values, median_ms=median(values),
                            direction=direction)
    result["repeat_candidate"]=(trial["experiment"]!="overhead" and all(
        result[k]["direction"]=="lower" for k in ("decode_ms","client_ms")))
    return result


def read(path):
    def unique(items):
        result=dict(items)
        require(len(result)==len(items))
        return result
    with Path(path).open("rb") as f:
        data=f.read((32<<20)+1)
    require(len(data)<=32<<20)
    return json.loads(data,object_pairs_hook=unique,parse_constant=lambda k:require(False))


def main(args):
    if args==["--check-install"]:
        print("G88 series OK")
        return 0
    try:
        if not args:
            args=[input(label+" JSON: ").strip().strip('"') for label in ("Streuung", "Vergleich")]
        require(len(args)==2)
        print(json.dumps(evaluate(*map(read,args)),indent=2,allow_nan=False))
        return 0
    except (OSError,ValueError,TypeError,KeyError,IndexError,AttributeError,ArithmeticError,EOFError,RecursionError):
        print("Keine vergleichbaren G88-Serien. Keine Freigabe.")
        return 2


if __name__=="__main__":
    raise SystemExit(main(sys.argv[1:]))
