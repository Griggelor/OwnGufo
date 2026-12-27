"""Read-only comparison of complete Nano-Serie reports. Never starts an engine.

Run python3 -B checks/compare79.py G73.json G79.json or
python3 -B checks/compare79.py G79.json G80.json from stock-studio.
Use the normal grouped G80 series. Deltas are newer minus older. Exit 1
means no comparable long stage. A paired stage does not prove token parity.
"""
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import cache73
import filter80
import probe70
from pairs72 import Invalid, SCHEMES, number, require

ENGINE73 = "ce99bd7f5198539806bffa74384e5ea0ee65e69d63eef2ba05f1e2601abae3bb"
ENGINE79 = "8c313c9a4581f790378ade3f8c29f42955dead9058fa9a615456ca1ff86de7dd"
RUNTIME = "1742ada70fb013062b062f03d7720e7bddcf42c548388d1bb07c32f9ad5f7b16"
MAX = 4 << 20


def read(path):
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj)==len(pairs), "duplicate_field")
        return obj
    require(not path.is_symlink() and path.is_file(), "file")
    with path.open("rb") as f:
        blob = f.read(MAX+1)
    require(len(blob) <= MAX, "size")
    return json.loads(blob, object_pairs_hook=unique, parse_constant=lambda _: require(False,"number"))


FILTER_FIELDS = ("passes", "groups", "submitted", "checks", "overflows", "rejected", "saved_checks")


def grouped(run, long_stage):
    """Match the run aggregate to every observed prefill, including follow-ups."""
    def counts(scope):
        value = scope.get("filter80")
        require(isinstance(value, dict) and type(value.get("enabled")) is int
                and value["enabled"] == 1, "filter80_mode")
        require(all(k in value for k in FILTER_FIELDS), "filter80_missing")
        c = {k: number(value[k], integer=True) for k in FILTER_FIELDS}
        require(c["passes"] > 0 and c["submitted"] + c["rejected"] == c["groups"]
                and c["overflows"] <= c["submitted"]
                and c["saved_checks"] + c["checks"] == c["submitted"]
                and c["groups"] % 8 == 0 and c["groups"] <= 512*c["passes"]
                and c["checks"] <= 8*c["passes"]
                and c["submitted"] <= 64*c["checks"], "filter80_counts")
        passes = scope.get("prefill_passes", {})
        require(isinstance(passes, dict) and sum(number(v["passes"], 1, integer=True)
                for v in passes.values()) == c["passes"], "filter80_passes")
        # Eight MQA layers, up to 64 chunks per layer and at most 512
        # input rows per chunk in the 131k profile. Each rejected or
        # overflowed chunk must correspond to an actual dense replay.
        bad = c["rejected"] + c["overflows"]
        for key, chunks in (("fallback_rows",bad), ("filtered_rows",c["groups"]-bad)):
            rows = sum(number(v[key], integer=True) for v in passes.values())
            require(chunks <= rows <= chunks*512, "filter80_rows")
        return c

    aggregate = counts(run)
    totals = dict.fromkeys(FILTER_FIELDS, 0)
    for i, row in enumerate(run["requests"]):
        tokens = number(row["prefill_tokens"], integer=True)
        if tokens == 0:
            require("filter80" not in row and not row.get("prefill_passes"), "filter80_empty")
            continue
        c = counts(row)
        require(sum(number(v["rows"], 1, integer=True) for v in row["prefill_passes"].values())
                == tokens, "filter80_tokens")
        if long_stage and i == 0:
            require(c["saved_checks"] > 0, "filter80_no_grouping")
        for k in totals:
            totals[k] += c[k]
    require(totals == aggregate, "filter80_totals")
    require(filter80.validate_run(run, 1), "filter80_counts")


def stages(data, g, engine, ids):
    require(data["generation"] == g and data["verdict"]=="pass" and data["stage"]=="complete"
            and len(data["runs"]) == 5, "series")
    require(re.fullmatch(r"[a-f0-9]{64}", engine) and re.fullmatch(r"[a-f0-9]{64}", data["model"])
            and re.fullmatch(r"[a-f0-9]{24}",data["id"]) and data["id"] not in ids, "identity")
    ids.add(data["id"])
    end, scheme, start = 0, None, None
    for i, (run, capacity, chats) in enumerate(zip(data["runs"], (8192,8192,131072,131072,131072), (7,1,1,3,3))):
        info = run["run_info"]
        require(type(run["generation"]) is int and run["generation"]==g and run["requested_context"]==run["context"]==capacity
                and run["verdict"]=="pass" and run["reasons"]==[] and run["chats"]==len(run["requests"])==chats
                and run["temperature"]==run["reasoning_budget_tokens"]==0 and run["idle_ms"]>=60000
                and run["load"]["speculative"]=="mtp" and run["load"]["sessions"]==1, "stage")
        require(info["engine"]==engine and info["series_id"]==data["id"] and info["unchanged"] is True
                and info["model_stat"]==data["model"] and info["id"] not in ids
                and re.fullmatch(r"[a-f0-9]{24}",info["id"]), "identity")
        if g >= 79:
            require(run["loaded_hip_sha256"]==RUNTIME and run["hip_module_status"]=="verified", "runtime")
        if g == 80:
            grouped(run, i >= 3)
        else:
            require("filter80" not in run and all("filter80" not in r for r in run["requests"]), "filter80_generation")
        probe70.check_growth(run)
        ids.add(info["id"])
        begin = number(info["started_ms"], max(1,end),10**14,integer=True)
        end = number(info["ended_ms"],begin+60000,10**14,integer=True)
        if i==0:
            scheme, start = info["scheme"], begin
            require(run["plus"] is True and run["readback"] is True and run["tool_cleanup"] is True, "plus")
        elif i<3:
            require(run["comparison"]["answer_verified"] is True and run["comparison"]["target"]==6001, "capacity")
        require(scheme in (*SCHEMES.values(), "unknown") and info["scheme"]==info["scheme_end"]==scheme, "power")
    return start, end, scheme


def long_case(run, image):
    test = run["long_test"]
    require(test["fixture"]==(2 if image else 1) and test.get("multimodal",False) is image
            and not test.get("boundary79") and not test.get("switch_test")
            and test["answers_verified"]==3 and test["reuse_verified"] is True
            and re.fullmatch("[a-f0-9]{64}", test["fixture_digest"]), "fixture")
    if image:
        require(test["codes_verified"]==32 and test["readback"] is True and test["tool_cleanup"] is True, "tool")
    cache = cache73.summarize(run)
    require(cache["status"]=="observed", "cache")
    row = run["requests"][0]
    require(row["finish"] in ("stop","stop_sequence") and row["cache"]=="miss" and
            row["prompt_tokens"]==row["prefill_tokens"]==130000 and row["cached_tokens"]==0, "fresh")
    output = number(row["generated_tokens"],65 if image else 1, 8192,integer=True)
    stats = {k:number(row[k],.000001) for k in ("ttft_ms","prefill_ms","decode_ms","client_ms","prefill_tps","decode_tps")}
    stats["count_ms"] = number(row["count_ms"])
    require(max(stats[k] for k in ("ttft_ms","prefill_ms","decode_ms","count_ms")) <= stats["client_ms"]+.051, "clock")
    for phase, tokens in (("prefill",130000),("decode",output)):
        ms, tps = stats[phase+"_ms"], stats[phase+"_tps"]
        require(abs(ms*tps-1000*tokens) <= .050001*ms + .000501*tps, "timing")
    if image:
        sample = run["cold_image_sample"]
        require(row["vision_encoded"]==1 and sample["fresh"]==130000 and sample["generated"]==output
                and all(abs(number(sample[k])-stats[k])<=.050001 for k in ("ttft_ms","prefill_tps","decode_tps")), "image")
    stats["peak_shared_mib"] = number(run["max_gpu_shared_mib"],0,4095)
    stats["min_ram_free_mib"] = number(run["min_ram_free_mib"],8192)
    stats["min_commit_free_mib"] = number(run["min_commit_free_mib"],8192)
    stats["followup_prefix_recomputed"] = cache["followups"]["prefix_prefilled_tokens"]
    setup = (test["fixture_digest"], output, number(run["load"]["draft_limit"],1,integer=True),
             number(run["trunk_bytes"],1,2**64,integer=True),number(run["mtp_bytes"],1,2**64,integer=True))
    return setup, stats


def compare(a, b, pin=None):
    ids=set()
    ga, gb = a["generation"], b["generation"]
    require(type(ga) is type(gb) is int and (ga, gb) in ((73,79),(79,80)), "generation_pair")
    engines = {73: ENGINE73, 79: ENGINE79}
    if gb == 80:
        if pin is None:
            pin = read(ROOT/"engine67.json")
        require(type(pin.get("generation")) is int and pin["generation"] == 80
                and pin.get("native") is True and pin.get("hip_sha256") == RUNTIME
                and pin.get("exe_sha256") not in (*engines.values(), None), "engine_pin")
        engines[80] = pin["exe_sha256"]
    require(a["model"]==b["model"],"different_setup")
    s1,e1,p1 = stages(a,ga,engines[ga],ids)
    s2,e2,p2 = stages(b,gb,engines[gb],ids)
    require(e1<=s2 or e2<=s1,"overlap")
    require(p1==p2,"power")
    out = dict(status="exploratory", power_known=p1!="unknown", clocks_verified=False,
               token_identity_verified=False, hardware_identity_verified=False)
    for i, key in ((3,"text"),(4,"image")):
        old,x = long_case(a["runs"][i],i==4)
        new,y = long_case(b["runs"][i],i==4)
        if old!=new:
            out[key] = dict(status="different_work")
            continue
        out[key] = dict(status="paired", generated=old[1], metrics={
            name: {f"g{ga}": x[name], f"g{gb}": y[name], f"g{gb}_minus_g{ga}": round(y[name]-x[name],5)}
            for name in x})
        if gb == 80:
            evidence = b["runs"][i]["requests"][0]["filter80"]
            out[key]["filter80"] = {k: evidence[k] for k in ("enabled", *FILTER_FIELDS)}
    if all(out[k]["status"]!="paired" for k in ("text","image")):
        out["status"]="no_pair"
    return out


if __name__=="__main__":
    try:
        require(len(sys.argv)==3,"usage_G73_G79_or_G79_G80")
        result=compare(read(Path(sys.argv[1])),read(Path(sys.argv[2])))
    except (Invalid,probe70.Stop) as exc:
        result=dict(status="no_pair",reason=str(exc))
    except (ValueError,TypeError,KeyError,AttributeError,IndexError,RecursionError,OverflowError,OSError):
        result=dict(status="no_pair",reason="invalid_report")
    print(json.dumps(result, indent=2, allow_nan=False))
    raise SystemExit(int(result["status"]=="no_pair"))
