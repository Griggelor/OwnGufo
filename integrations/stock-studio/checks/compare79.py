"""Read-only comparison of complete Nano-Serie reports. Never starts an engine.

Run python3 -B checks/compare79.py G73.json G79.json or
python3 -B checks/compare79.py G79.json G80.json or
python3 -B checks/compare79.py G80.json G81.json or
python3 -B checks/compare79.py G86.json G87.json from stock-studio.
Use normal grouped series, without host controls. Deltas are newer minus older. Exit 1
means no comparable long stage. A paired stage does not prove token parity.
"""
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import agent73
import cache73
import filter80
import long73
import metrics79
import probe70
import pairs72
import smoke71
import trials80
from pairs72 import Invalid, SCHEMES, number, require

ENGINE73 = "ce99bd7f5198539806bffa74384e5ea0ee65e69d63eef2ba05f1e2601abae3bb"
ENGINE79 = "8c313c9a4581f790378ade3f8c29f42955dead9058fa9a615456ca1ff86de7dd"
# Archived G80, G80R1 and G80R2 use the same executable from run 52109027057.
ENGINE80 = "ee612231d5820c9e642ae509024ee3f42cf4af42e4426b93e633680cab0ec2e7"
# G81 through G81R5 share the executable from run 52136086919.
ENGINE81 = "d8d839faeed94ad3557363323d74e6a8a4c79a67c46aebf7b1563ff31da80c29"
# G82 and G82R1 share Windows run 52568490137. G82R2 has a new binary.
ENGINE82 = "2071dbf0253dcf6fcf12f687ff0d9b853750a69371decc6f9d2c95cf28fc7597"
ENGINE82R3 = "08cd512090cfd205e0d6b30d611afa5040d26fac3e2dfa2008e28d2cafde9a42"
ENGINE82R2 = "37d22e485f388852c9b2fc10590d6539de376c0898897897d7927ba935cf02f6"
ENGINE83 = "fb9a05d8aae78d972e9112d1e61330f71459e5bd5513f9e750077369b7199aa6"
ENGINE84 = "c5a1b8e3d3423cf436291e66a946847047f367760ab55d3bbd86d7d80b1afe3b"
ENGINE85 = "33b8cd1a2b0b2393ecd555333f3dd168ff1b53182c29a9471d3d9cbbcfe267af"
ENGINE87 = "7ac6af460f32e319ba5a0c01f2bebb16ec5d2e98fed66e3d19b2b962452bddd0"
ENGINE86 = "a9aac5f463dca0576e224249734a2e5b4975801861315494a7648b67c02b7da9"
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
            # Restore the original partition by group. Some rows from
            # overflowed groups may have kept their exact filtered result.
            if run["generation"] in (84, 85, 86, 87, 88):
                retained = number(value.get("retained84"), integer=True)
                rows += retained if key == "fallback_rows" else -retained
            require(chunks <= rows <= chunks*512, "filter80_rows")
        return c

    aggregate = counts(run)
    totals = dict.fromkeys(FILTER_FIELDS, 0)
    for i, row in enumerate(run["requests"]):
        tokens = number(row["prefill_tokens"], integer=True)
        # Match filter80.finish on the deliberate Plus disconnect. The
        # submitted passes still contribute to the native process total.
        interrupted = (not long_stage and run.get("plus") is True and i == 5
                       and row.get("step") == "cancel" and row.get("finish") == "cancelled")
        if interrupted:
            cached = number(row["cached_tokens"], integer=True)
            require(number(row["prompt_tokens"], 1, integer=True) == tokens + cached
                    and (not cached or row["cache"] != "miss"), "cancel_work")
        if tokens == 0 and not (interrupted and "filter80" in row):
            require("filter80" not in row and not row.get("prefill_passes"), "filter80_empty")
            continue
        c = counts(row)
        submitted = sum(number(v["rows"], 1, integer=True) for v in row["prefill_passes"].values())
        require(interrupted or submitted == tokens, "filter80_tokens")
        if long_stage and i == 0:
            require(c["saved_checks"] > 0, "filter80_no_grouping")
        for k in totals:
            totals[k] += c[k]
    require(totals == aggregate, "filter80_totals")
    require(filter80.validate_run(run, 1), "filter80_counts")


def verified81(run, stage, capacity, duration):
    """Derive coverage from the request counters, not a copied pass verdict."""
    require(run.get("capacity_check") is True and run.get("hip_runtime_verified") is True
            and run["load"]["context_tokens"] == capacity and run.get("mtp_sources")
            and set(run["mtp_sources"]) <= {"top", "lanes"}, "environment81")
    if stage in (1, 2):
        pairs72.normalized(run, capacity, generation=run["generation"])
    elapsed = number(run["load"]["elapsed_ms"], .001) + number(run["idle_ms"], 60000, integer=True)
    require(metrics79.run_consistent81(run), "aggregate81")
    if stage == 0:
        require(run.get("short_gate") is True and tuple(r["step"] for r in run["requests"]) == smoke71.STEPS,
                "plus81")
        elapsed += number(run["short_idle_ms"], 60000, integer=True)
    no_drafts = set()
    for i, row in enumerate(run["requests"]):
        # The deliberate Plus disconnect can discard already submitted work.
        if stage == 0 and i == 5:
            require(row.get("step") == "cancel" and row.get("finish") == "cancelled", "cancel81")
            elapsed += number(row["client_ms"], .001)
            continue
        require(row.get("finish") in ("stop", "stop_sequence")
                and pairs72.clock_valid(row), "clock81")
        elapsed += row["client_ms"]
        if i and metrics79.no_drafts81(row, 1):
            no_drafts.add(i)
            continue
        host = metrics79.handoff81(row)
        require(host is not None and host["mode"] == 1, "coverage81")
    require(elapsed <= duration+34, "duration81")
    profiles = metrics79.summarize(run)
    require(json.dumps(profiles, sort_keys=True) == json.dumps(run.get("verification_profile"), sort_keys=True)
            and all(p["status"] == "matched" for i,p in enumerate(profiles)
                    if i not in no_drafts and (stage != 0 or i != 5)), "profile81")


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
        if g >= 80:
            require(pairs72.matching_mode(run, g) and
                    run.get("adapter_revision") == data.get("adapter_revision")
                    and (g == 80 or data.get("adapter_revision") is not None), "generation_or_arm")
            grouped(run, i >= 3)
            if i >= 3:
                require(trials80.q8_evidence(run, 1, cold=True), "q8_dispatch")
            elif "q8_dispatch80" in run:
                # A short request need not submit all three Q8 shapes.
                split = run["q8_dispatch80"].get("split")
                require(type(split) is int and split == 1, "q8_control")
        else:
            require("filter80" not in run and all("filter80" not in r for r in run["requests"]), "filter80_generation")
        probe70.check_growth(run)
        ids.add(info["id"])
        begin = number(info["started_ms"], max(1,end),10**14,integer=True)
        end = number(info["ended_ms"],begin+60000,10**14,integer=True)
        if g in (81, 82, 83, 84, 85, 86, 87, 88):
            verified81(run, i, capacity, end-begin)
        if i==0:
            scheme, start = info["scheme"], begin
            require(run["plus"] is True and run["readback"] is True and run["tool_cleanup"] is True, "plus")
        elif i<3:
            require(run["comparison"]["answer_verified"] is True and run["comparison"]["target"]==6001, "capacity")
        # Separate engine generations require separate controllers. A custom
        # label has process-local scope and cannot establish equal settings.
        require(scheme in (*SCHEMES.values(), "unknown") and info["scheme"]==info["scheme_end"]==scheme, "power")
    return start, end, scheme


def check_image81(run, row, sample):
    """Replay the decision with the full precision HTTP rates, not the rounded log."""
    observed = dict(row, prefill_tps=sample["prefill_tps"], decode_tps=sample["decode_tps"])
    expected = dict(run)
    expected.pop("cold_image_sample", None)
    probe70.score_image_run(expected, [observed, *run["requests"][1:]])
    rebuilt = expected.get("cold_image_sample", {})
    require("time_budget81" in rebuilt, "image_timing81")
    if run.get("adapter_revision") == "G81":
        # Original G81 allowed only one microsecond for all truncated tree
        # waits. Replay that stored flag, never use it to qualify the pairing.
        budget = rebuilt["time_budget81"]
        for name, target in budget["targets"].items():
            rate = int(name.split("_")[1])
            gap = max(0., row["decode_ms"] - 1000*row["generated_tokens"]/rate)
            target["exceeds_all_recorded_tree_wait"] = gap*1000 > budget["tree_wait_including_gpu_us"] + 1
    # Python equality alone would accept True == 1 inside nested counters.
    left = {key: sample.get(key) for key in rebuilt}
    require(json.dumps(left, sort_keys=True) == json.dumps(rebuilt, sort_keys=True), "image_score81")


def long_case(run, image):
    test = run["long_test"]
    require(test["fixture"]==(2 if image else 1) and test.get("multimodal",False) is image
            and not test.get("boundary79") and not test.get("switch_test")
            and test["answers_verified"]==3 and test["reuse_verified"] is True
            and re.fullmatch("[a-f0-9]{64}", test["fixture_digest"]), "fixture")
    if run["generation"] in (81, 82, 83, 84, 85, 86, 87, 88):
        limits = agent73.LIMITS if image else (long73.LIMIT,) * 3
        require(test.get("target") == long73.TARGET and test.get("max_tokens") == limits[0]
                and tuple(r.get("step") for r in run["requests"]) == long73.STEPS
                and all(number(r["generated_tokens"], 1, limit, integer=True)
                        for r, limit in zip(run["requests"], limits)), "long_work81")
    if image:
        require(test["codes_verified"]==32 and test.get("vision_answer") is True
                and test["readback"] is True and test["tool_cleanup"] is True, "tool")
        if run["generation"] in (81, 82, 83, 84, 85, 86, 87, 88):
            require(re.fullmatch("[a-f0-9]{64}", test.get("cold_image_answer_digest", "")), "image_answer")
    elif run["generation"] >= 80 or "answer_digests" in test:
        digests = test.get("answer_digests")
        require(isinstance(digests, list) and len(digests) == 3 and
                all(re.fullmatch("[a-f0-9]{64}", d) for d in digests), "answers")
    cache = cache73.summarize(run)
    require(cache73.work_observed(cache), "cache")
    row = run["requests"][0]
    require(row["finish"] in ("stop","stop_sequence") and row["cache"]=="miss" and
            row["prompt_tokens"]==row["prefill_tokens"]==130000 and row["cached_tokens"]==0, "fresh")
    output = number(row["generated_tokens"],65 if image else 1, 8192,integer=True)
    stats = {k:number(row[k],.000001) for k in ("ttft_ms","prefill_ms","decode_ms","client_ms","prefill_tps","decode_tps")}
    stats["count_ms"] = number(row["count_ms"])
    require(pairs72.clock_valid(row), "clock")
    for phase, tokens in (("prefill",130000),("decode",output)):
        require(pairs72.rate_valid(row, phase, tokens), "timing")
    if image:
        sample = run["cold_image_sample"]
        if run["generation"] in (81, 82, 83, 84, 85, 86, 87, 88):
            check_image81(run, row, sample)
        require(row["vision_encoded"]==1 and sample["fresh"]==130000 and sample["generated"]==output
                and all(abs(number(sample[k])-stats[k])<=.050001 for k in ("ttft_ms","prefill_tps","decode_tps")), "image")
    stats["peak_shared_mib"] = number(run["max_gpu_shared_mib"],0,4095)
    stats["min_ram_free_mib"] = number(run["min_ram_free_mib"],8192)
    stats["min_commit_free_mib"] = number(run["min_commit_free_mib"],8192)
    stats["followup_prefix_recomputed"] = cache["followups"]["prefix_prefilled_tokens"]
    setup = (test["fixture_digest"], output, number(run["load"]["draft_limit"],1,integer=True),
             number(run["trunk_bytes"],1,2**64,integer=True),number(run["mtp_bytes"],1,2**64,integer=True))
    # For images only the cold answer has a digest, starting with G81.
    answers = test.get("cold_image_answer_digest") if image and run["generation"] in (81, 82, 83, 84, 85, 86, 87, 88) else None
    return setup, stats, answers if image else test.get("answer_digests")


def engine82(revision, pin=None):
    """Pin the exact revision before accepting any of its five run hashes."""
    history = {"G82": ENGINE82, "G82R1": ENGINE82,
               "G82R2": ENGINE82R2, "G82R3": ENGINE82R3}
    require(isinstance(revision, str) and revision in history, "revision")
    expected = history[revision]
    if pin is not None:
        require(isinstance(pin, dict) and type(pin.get("generation")) is int
                and pin["generation"] == 82 and pin.get("native") is True
                and pin.get("hip_sha256") == RUNTIME and pin.get("exe_sha256") == expected, "engine_pin")
    return expected


def current(revision, pin, generation):
    require(revision == f"G{generation}", "revision")
    if pin is None and generation == 87:
        return ENGINE87
    if pin is None and generation == 86:
        return ENGINE86
    if pin is None and generation == 85:
        return ENGINE85
    if pin is None and generation == 84:
        return ENGINE84
    if pin is None and generation == 83:
        return ENGINE83
    if pin is None:
        pin = read(ROOT/"engine67.json")
    require(isinstance(pin, dict) and type(pin.get("generation")) is int
            and pin["generation"] == generation and pin.get("native") is True
            and pin.get("hip_sha256") == RUNTIME, "engine_pin")
    digest = pin.get("exe_sha256")
    require(isinstance(digest, str) and re.fullmatch("[a-f0-9]{64}", digest)
            and ((generation == 87) == (digest == ENGINE87))
            and ((generation == 86) == (digest == ENGINE86))
            and ((generation == 85) == (digest == ENGINE85))
            and ((generation == 84) == (digest == ENGINE84))
            and ((generation == 83) == (digest == ENGINE83))
            and digest not in (ENGINE73, ENGINE79, ENGINE80, ENGINE81, ENGINE82, ENGINE82R2, ENGINE82R3),
            "engine_pin")
    return digest


def compare(a, b, pin=None):
    ids=set()
    ga, gb = a["generation"], b["generation"]
    require(type(ga) is type(gb) is int and (ga, gb) in ((73,79),(79,80),(80,81),(81,82),(82,83),(83,84),(84,85),(85,86),(86,87),(87,88)), "generation_pair")
    engines = {73: ENGINE73, 79: ENGINE79, 80: ENGINE80}
    if gb == 88:
        engines[87] = current(a.get("adapter_revision"), None, 87)
        engines[88] = current(b.get("adapter_revision"), pin, 88)
    elif gb == 87:
        engines[86] = current(a.get("adapter_revision"), None, 86)
        engines[87] = current(b.get("adapter_revision"), pin, 87)
    elif gb == 86:
        engines[85] = current(a.get("adapter_revision"), None, 85)
        engines[86] = current(b.get("adapter_revision"), pin, 86)
    elif gb == 85:
        engines[84] = current(a.get("adapter_revision"), None, 84)
        engines[85] = current(b.get("adapter_revision"), pin, 85)
    elif gb == 84:
        engines[83] = current(a.get("adapter_revision"), None, 83)
        engines[84] = current(b.get("adapter_revision"), pin, 84)
    elif gb == 83:
        engines[82] = engine82(a.get("adapter_revision"))
        engines[83] = current(b.get("adapter_revision"), pin, 83)
    elif gb == 82:
        engines[81] = ENGINE81
        engines[82] = engine82(b.get("adapter_revision"), pin)
    elif gb == 81 or (gb == 80 and pin is not None):
        if pin is None:
            pin = read(ROOT/"engine67.json")
            if gb == 81 and pin.get("generation") in (82, 83, 84, 85, 86, 87, 88):
                pin = dict(generation=81, native=True, hip_sha256=RUNTIME, exe_sha256=ENGINE81)
        digest = pin.get("exe_sha256")
        require(type(pin.get("generation")) is int and pin["generation"] == gb
                and pin.get("native") is True and pin.get("hip_sha256") == RUNTIME
                and isinstance(digest, str) and re.fullmatch("[a-f0-9]{64}", digest)
                and (digest == ENGINE80 if gb == 80 else digest not in engines.values()), "engine_pin")
        engines[gb] = digest
    require(a["model"]==b["model"],"different_setup")
    s1,e1,p1 = stages(a,ga,engines[ga],ids)
    s2,e2,p2 = stages(b,gb,engines[gb],ids)
    require(e1<=s2 or e2<=s1,"overlap")
    require(p1==p2,"power")
    out = dict(status="exploratory", power_known=p1!="unknown", clocks_verified=False,
               token_identity_verified=False, hardware_identity_verified=False)
    for i, key in ((3,"text"),(4,"image")):
        old,x,old_answers = long_case(a["runs"][i],i==4)
        new,y,new_answers = long_case(b["runs"][i],i==4)
        if old!=new:
            out[key] = dict(status="different_work")
            continue
        # No G80 image digest exists. Tool readback and semantic checks
        # qualify an exploratory comparison only, never exact token parity.
        known = old_answers is not None and new_answers is not None
        if known and old_answers != new_answers:
            out[key] = dict(status="different_answers")
            continue
        if gb in (82, 83, 84, 85, 86, 87, 88):
            left, right = a["runs"][i], b["runs"][i]
            before, after = cache73.budget_key82(left), cache73.budget_key82(right)
            reason = ("budget_unverified" if before is None or after is None else
                      "different_budget" if before != after else
                      "different_restoration" if cache73.restoration_key(left) != cache73.restoration_key(right)
                      else None)
            if reason:
                out[key] = dict(status="diagnostic_only", reason=reason, answer_digests_equal=known,
                                **{f"g{ga}_budget_bytes": before[-1] if before else None,
                                   f"g{gb}_budget_bytes": after[-1] if after else None,
                                   f"g{ga}_recomputed": x["followup_prefix_recomputed"],
                                   f"g{gb}_recomputed": y["followup_prefix_recomputed"]})
                continue
        out[key] = dict(status="paired", generated=old[1], answer_digests_equal=True if known else None, metrics={
            name: {f"g{ga}": x[name], f"g{gb}": y[name], f"g{gb}_minus_g{ga}": round(y[name]-x[name],5)}
            for name in x})
        if gb in (81, 82, 83, 84, 85, 86, 87, 88):
            out[key]["host81"] = metrics79.handoff81(b["runs"][i]["requests"][0])
        if gb >= 80:
            evidence = b["runs"][i]["requests"][0]["filter80"]
            out[key]["filter80"] = {k: evidence[k] for k in ("enabled", *FILTER_FIELDS)}
            if gb in (84, 85, 86, 87, 88):
                out[key]["filter80"].update({k: evidence[k] for k in filter80.RECOVERY})
    if all(out[k]["status"]!="paired" for k in ("text","image")):
        out["status"]="no_pair"
    return out


if __name__=="__main__":
    try:
        require(len(sys.argv)==3,"usage_G73_G79_or_G79_G80_or_G80_G81_or_G81_G82_or_G82_G83_or_G83_G84_or_G84_G85_or_G85_G86_or_G86_G87_or_G87_G88")
        result=compare(read(Path(sys.argv[1])),read(Path(sys.argv[2])))
    except (Invalid,probe70.Stop) as exc:
        result=dict(status="no_pair",reason=str(exc))
    except (ValueError,TypeError,KeyError,AttributeError,IndexError,RecursionError,ArithmeticError,OSError):
        result=dict(status="no_pair",reason="invalid_report")
    print(json.dumps(result, indent=2, allow_nan=False))
    raise SystemExit(int(result["status"]=="no_pair"))
