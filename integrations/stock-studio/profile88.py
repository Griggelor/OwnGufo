"""G88 single-slot trials. Only aggregate prevalidated closed-schema events."""
import re

import gpu88parse
import lookup88parse
import mtp88parse
import profile87

MX = {"mx": 63, "values": 21, "scales": 42, "single": 3, "group": 12, "pairs": 48}
DRAFT = ("worth", "next1", "next2", "next3")
TRIALS = (*MX, *DRAFT, "lookup", "head")
PLAIN = ("plain", *("plain-"+x for x in TRIALS))
MODES = ("control", "observe", *PLAIN, *TRIALS, *("check-" + name for name in TRIALS))
EVENT = re.compile(r"(?<!\S)event=(nano_\w+88|trial88)(?=\s|$)")


def config(mode):
    if mode not in MODES:
        raise ValueError("Invalid G88 mode")
    profile = mode == "observe" or mode.startswith("check-")
    name = mode.removeprefix("check-").removeprefix("plain-")
    return dict(profile=int(profile), mx=MX.get(name, 0), lookup=int(name == "lookup"),
                mtp=name if name in DRAFT else "observe" if profile else "off",
                head=int(name == "head"))


def flags(mode):
    c = config(mode)
    env = {}
    if c["profile"]:
        env.update(OWNGUFO_PROFILE87="1", OWNGUFO_GPU88="1", OWNGUFO_TRACE73="1")
    if c["mx"]:
        env["OWNGUFO_MX88"] = str(c["mx"])
    if c["mtp"] != "off":
        env["OWNGUFO_MTP88"] = c["mtp"]
    if c["lookup"]:
        env["OWNGUFO_LOOKUP88"] = "1"
    if c["head"]:
        env["OWNGUFO_HEAD87"] = "1"
    return env


def marker(mode):
    return "event=trial88 mode=" + mode + " " + " ".join(
        f"{k}={v}" for k, v in config(mode).items())


def observe(stats, line):
    """Call once per physical log line. Do not retain free text."""
    matches = EVENT.findall(line)
    if not matches:
        return
    if len(matches) != 1:
        raise ValueError("multiple events")
    event = matches[0]
    if event == "trial88":
        mode = next((name for name in MODES if line == "G88 " + marker(name)), None)
        if mode is None or "mode" in stats:
            raise ValueError("trial marker")
        stats["mode"] = mode
    elif event == "nano_mode88":
        m = re.search(r"event=nano_mode88 mtp=(observe|worth|next[123]) trace=([01])$", line)
        if not m or "announced" in stats:
            raise ValueError("mode marker")
        stats.update(announced=m[1], mtp_trace=int(m[2]))
    elif event == "nano_gpu88":
        return gpu88parse.observe(stats, line)
    elif event == "nano_lookup88":
        v = lookup88parse.parse(line)
        if v is None or stats.setdefault("active", v["active"]) != v["active"]:
            raise ValueError("lookup mode")
        lookup88parse.add(stats.setdefault("lookup", {}), v)
    elif event == "nano_mtp88":
        v = mtp88parse.parse(line)
        if v is None:
            raise ValueError("draft mode")
        mtp88parse.add(stats.setdefault("mtp", {}), v)
    else:
        raise ValueError("unknown G88 marker")


def coverage(report, c):
    """Match independently reported steps. Never turn an absent search into a miss."""
    s = report["native88"]
    g = report.get("native87", {})
    by = g.get("by_rows", {})
    errors = profile87.check(report, "head" if c["head"] else "profile")
    if not c["profile"]:
        errors.discard("profile87_timing")
    # These synthetic Studio requests must finish normally, without a direct
    # fallback. A zero-draft step still emits one verified target token.
    if not errors and (g.get("direct") or g["total"]["steps"] + g["total"]["accepted"]
                       != report["requests"][0].get("generated_tokens")):
        errors.add("trial89_emitted")
    if errors:
        return errors

    def total(source, field):
        return sum(v[field] for k,v in by.items() if k.startswith(source + "_"))

    if c["mtp"] != "off":
        m = s.get("mtp", {})
        if (m.get("stops", {}).get("abort") or s.get("mtp_trace") != 1
                or any(m.get(a) != total("mtp", b)
                       for a,b in (("steps","steps"),("calls","calls"),("proposed","proposals"),
                                   ("accepted","accepted")))):
            errors.add("trial88_draft_coverage")
    if c["profile"]:
        l = s.get("lookup", {})
        expected_hits = sum(r["rounds"] for r in g.get("lookup", {}).values())
        # State fallback can return before the history search, and a pending
        # window can be consumed even on a step without a search.
        possible = total("mtp","steps") + total("lookup","steps")
        state = g.get("no_proposal",{}).get("state",{}).get("steps",0)
        if (not possible - state <= l.get("searched",-1) <= possible
                or not l.get("searched",0) <= l.get("events",0) <= g["total"]["steps"]
                or expected_hits != total("lookup","steps")
                or l.get("hits") != expected_hits+l.get("via_mtp",0)
                or l.get("shadow",{}).get("broken")):
            errors.add("trial88_lookup_coverage")
    return errors


def gpu_coverage(report):
    """Keep accepted samples distinct from outer step pairs and unknown gaps."""
    s = report.get("native88", {})
    gpu = s.get("gpu", {})
    g = report.get("native87", {})
    total = g.get("total", {})
    expected = total.get("timed")
    events, valid = gpu.get("events", 0), gpu.get("valid", 0)
    invalid = gpu.get("invalid", 0)
    # Legacy G88 recorded valid=0 only. No cause survives in those summaries.
    native = gpu.get("native_invalid", invalid)
    rejected = gpu.get("timing_rejected", 0)
    reasons = gpu.get("reasons", {})
    result = dict(expected=expected, events=events, valid=valid, native_invalid=native,
                  timing_rejected=rejected, reasons=reasons,
                  missing=max(0, expected-events) if expected is not None else None,
                  matched=False, complete=False)
    legacy = (report.get("adapter_revision") == "G88" and not invalid
              and report.get("package_version", "G88") == "G88")
    if (not expected or events != expected or valid + invalid != events
            or any(type(n) is not int or n < 0 for n in
                   (expected, events, valid, native, rejected, invalid, *reasons.values()))
            or native + rejected != invalid or invalid != sum(reasons.values())
            or s.get("invalid") or s.get("gpu_rejected") or s.get("gpu_pair_error")
            or s.get("gpu_pairs", expected if legacy else None) != expected):
        return result

    # Compare both time totals and the width distribution. An omitted or
    # corrupt GPU record is never inferred from the G87 remainder.
    def insert(out, width, row, count):
        sums = out.setdefault(width, [0, 0, 0])
        for i, key in enumerate((count, "trunk_us", "head_us")):
            sums[i] += row.get(key, 0)

    def totals(groups):
        return [sum(row[i] for row in groups.values()) for i in range(3)]

    reference, measured = {}, {}
    for key, row in g.get("by_rows", {}).items():
        insert(reference, key.rsplit("_", 1)[1], row, "timed")
    for key, row in gpu.get("width", {}).items():
        insert(measured, key.rsplit(".r", 1)[1], row, "n")
    if totals(measured) != [valid, gpu.get("trunk_us", 0), gpu.get("head_us", 0)]:
        return result
    for width, row in gpu.get("excluded_width", {}).items():
        insert(measured, width, row, "n")
    if measured == reference and totals(measured) == [
            expected, total.get("trunk_us"), total.get("head_us")]:
        result.update(matched=True, complete=invalid == 0)
    return result


def partial_observe(report):
    """Diagnostic-only eligibility. Call after independent field and process checks."""
    if (report.get("trial88") != "observe" or report.get("verdict") not in ("pass", "partial")
            or report.get("reasons") not in ([], ["trial88_gpu_coverage"])
            or report.get("studio_sample", {}).get("verified_fields") != 32
            or check(report, "observe") != {"trial88_gpu_coverage"}
            or report["requests"][0].get("finish") != "stop"
            or report["native88"].get("mx") != 0):
        return False
    gpu = gpu_coverage(report)
    return gpu["matched"] and 0 < gpu["valid"] < gpu["expected"]


def check(report, mode):
    c = config(mode)
    s = report.get("native88", {})
    errors = set()
    if (s.get("mode") != mode or s.get("invalid") or s.get("rejected_markers")
            or report.get("generation") != 88):
        errors.add("trial88_identity")
    if mode in PLAIN:
        # Distinct evidence contract. No per-step attribution in a Studio timing.
        target = dict(scope="log", mode=mode)
        if c["mtp"] != "off":
            target.update(announced=c["mtp"], mtp_trace=0)
        if (s != target or report.get("package_version") != "G89"
                or report.get("native86") != {"scope":"log","launch_top32":1}
                or report.get("native85",{}).get("compact") != 1
                or len(report.get("requests",())) != 1 or not report.get("mtp_sources")
                or not report.get("draft_rounds") or not report.get("draft_proposed")
                or any(k in report for k in ("native87","verify_costs","draft_sources","fast81"))):
            errors.add("plain89_evidence")
        return errors
    if s and not s.get("invalid"):
        errors.update(coverage(report,c))
    if not c["profile"]:
        # Field controls still carry the pre-existing G73 step/cost trace.
        # No new HIP events, search survey or aggregate overlap probe here.
        if "gpu" in s or "lookup" in s or report.get("native87", {}).get("total", {}).get("timed"):
            errors.add("trial88_unexpected_profile")
        if mode in DRAFT:
            if s.get("announced") != mode or s.get("mtp", {}).get("mode") != mode:
                errors.add("trial88_mode")
        elif "mtp" in s or "announced" in s:
            errors.add("trial88_unexpected_mtp")
        return errors
    totals = report.get("native87", {}).get("total", {})
    mtp = s.get("mtp", {})
    if not gpu_coverage(report)["complete"] or s.get("mx") != c["mx"]:
        errors.add("trial88_gpu_coverage")
    if (s.get("announced") != c["mtp"] or s.get("mtp_trace") != 1 or mtp.get("mode") != c["mtp"]
            or mtp.get("aborted_calls") or mtp.get("calls") != totals.get("calls")):
        errors.add("trial88_draft_coverage")
    if s.get("active") != c["lookup"] or not s.get("lookup", {}).get("events"):
        errors.add("trial88_lookup_coverage")
    return errors


def diagnostics(s):
    """Per-depth denominators. A paid row, a reached row and a tested draw differ."""
    def rate(value, base):
        return round(value/base, 6) if base else None

    def calibrate(b):
        tested = b["tested"]
        drawn = b["drawn"]
        paired = b["paired"]
        return dict(calls=b["calls"], emitted_drafts=b["accepted"],
                    not_drawn=b["calls"]-drawn, hidden_by_rejection=drawn-b["verified"],
                    conditional_acceptance=rate(b["accepted"],tested), tested=tested,
                    mean_predicted=rate(b.get("estimated_ppm",0),1000000*tested),
                    overlap_samples=b["usable"],
                    mean_overlap=rate(b.get("overlap_ppm",0),1000000*b["usable"]),
                    presence_pairs=paired,
                    paired_overlap_change=rate(b.get("adjusted_ppm",0)-b.get("before_ppm",0),
                                               1000000*paired))

    m=s["mtp"]
    result={name:{k:calibrate(b) for k,b in m.get(name,{}).items()}
            for name in ("depth","discarded","calibration")}
    bands={}
    for name,b in s["lookup"].get("bands",{}).items():
        by=b.get("arms",{})
        copy=by.get("copy",{})
        paths={}
        for arm,v in by.items():
            paths[arm]=dict(steps=v["steps"],emitted=v["emitted"],
                            measured_us_per_emitted=rate(v["us"],v["emitted"]) if v["us"] else None)
        by_depth={}
        for d,t in copy.get("depth",{}).items():
            by_depth[d]=dict(reached=t["reached"],accepted=t["accepted"],
                             untested=t["proposed"]-t["reached"],
                             conditional_acceptance=rate(t["accepted"],t["reached"]))
        bands[name]=dict(arms=paths,copy_depth=by_depth,competing=b["competing"],
                         capped=b["capped"],sites=b["sites"])
    result.update(lookup=bands, profile_only=True,
                  mtp_observer_us=round(m["observer_ns"]/1000,3),
                  lookup_survey_us=round(s["lookup"]["survey_ns"]/1000,3))
    # Each step times the whole trunk but just one block. Do not extrapolate
    # a sum of side-stream durations or subtract them from client latency.
    gpu=s["gpu"]
    d={}
    for key,v in gpu.get("width",{}).items():
        cost=v["head_us"]+v["trunk_us"]
        d[key]=dict(samples=v["n"],trunk_us=rate(v["trunk_us"],v["n"]),
                    head_us=rate(v["head_us"],v["n"]),head_fraction=rate(v["head_us"],cost))
    result["target"]=d
    return result


def evidence(report):
    """Describe actual selection separately from dispatch and timings."""
    s = report["native88"]
    c = config(s["mode"])
    m = s.get("mtp", {})
    out = dict(settings=c, field_trace=s["mode"] not in PLAIN, gpu_samples=s.get("gpu", {}).get("valid", 0),
               mx_observed=s.get("used", 0), lookup_trials=s.get("lookup", {}).get("trials", 0),
               lookup_dispatched=s.get("lookup", {}).get("dispatched", 0),
               mtp_calls=m.get("calls", 0), mtp_discarded=m.get("discarded", {}),
               head_rows=report.get("native87", {}).get("head_submission"))
    if c["profile"]:
        out["gpu_coverage"] = gpu_coverage(report)
        out["analysis88"] = diagnostics(s)
        out.update(profile87.insights(report["native87"], report["requests"][0]))
    return out


def plan(experiment):
    if experiment == "observe":
        return ["observe"]
    if experiment not in (*TRIALS, "overhead", "noise"):
        raise ValueError("unknown comparison")
    challenge = {"overhead": "observe", "noise": "control"}.get(experiment, experiment)
    # First prove the dispatch separately. Keep it out of the performance pairs.
    runs = [] if experiment in ("noise", "overhead") else ["observe", "check-" + experiment]
    return runs + ["control" if x == "A" else challenge for x in "ABBABAAB"]


def mx_proof(report, expected):
    """Rebuild sampled activation, including the shapes unable to use a requested bit."""
    from collections import Counter
    try:
        stats = report["native88"]
        groups = stats["gpu"]
        def size(row):
            n = row["n"]
            if type(n) is not int or n <= 0:
                raise ValueError("count")
            return n
        pairs = stats.get("gpu_pairs",groups["events"] if report.get("package_version","G88")=="G88" else None)
        if not (stats["mx"] == expected == stats["used"] and expected in MX.values()
                and groups["valid"] == groups["events"] == pairs):
            return False
        # The aggregate bitset alone cannot prove seeing both single and grouped Up.
        main, routed, paths, masks = Counter(), Counter(), Counter(), Counter()
        for key,row in groups["main"].items():
            region,width,mixer,ffn,side = key.split(".")
            if mixer not in gpu88parse.LABELS["mixer"] or ffn not in gpu88parse.LABELS["ffn"]:
                return False
            main[region+"."+width] += size(row)
            if side == "side1" and ffn == "moe":
                routed[region,width,mixer] += size(row)
            elif side == "side0":
                masks[f"{expected}.0"] += size(row)
            else:
                return False
        used = 0
        for key,row in groups["experts"].items():
            region,width,mixer,hold,e2,mask = key.split(".")
            bits = expected & (51 if width == "r1" else 60)
            if (not re.fullmatch("r[1-8]",width) or mask != f"used{bits}"
                    or hold not in ("hold0","hold1") or hold=="hold1" and width!="r1"
                    or e2 not in ("e2_0","e2_1")):
                return False
            used |= bits
            masks[f"{expected}.{bits}"] += size(row)
            paths[region,width,mixer] += size(row)
        return (used == expected and paths == routed and sum(main.values()) == groups["valid"]
                and main == {key:size(row) for key,row in groups["width"].items()}
                and masks == {key:size(row) for key,row in groups["mx"].items()})
    except (ValueError,TypeError,KeyError,AttributeError):
        return False


def comparison(runs, experiment):
    order = plan(experiment)
    if len(runs) != len(order) or any(r.get("verdict") != "pass" or r.get("trial88") != mode
                                      or check(r, mode) for r, mode in zip(runs, order)):
        raise ValueError("incomplete or mismatched trial")
    out = dict(comparable=False, count=len(runs), reasons=[], trace73=True)
    if experiment == "observe":
        out["reasons"].append("diagnostic_only")
        return out
    import pairs72
    first = runs[0]
    base = first["run_info"]
    reasons = set()
    for r in runs:
        info = r["run_info"]
        if not (info.get("unchanged") is True and re.fullmatch("[a-f0-9]{24}", base.get("series_id",""))
                and all(re.fullmatch("[a-f0-9]{64}", base.get(k,"")) for k in ("engine","model_stat"))
                and all(info.get(k) == base.get(k) for k in ("engine", "model_stat", "series_id"))
                and r["requested_context"] == first["requested_context"]
                and r["studio_sample"] == first["studio_sample"]):
            reasons.add("inputs")
        if not pairs72.known_scheme(info.get("scheme")) or info["scheme"] != info.get("scheme_end") or (
                info["scheme"] != base.get("scheme")):
            reasons.add("power")
    if len(order) == 10:
        proof = evidence(runs[1])
        if (experiment in MX and not mx_proof(runs[1],MX[experiment])
                or experiment == "lookup" and not proof["lookup_dispatched"]
                or experiment == "head" and proof["head_rows"] != 3):
            reasons.add("path_not_observed")
        if experiment == "worth" and not any(
                step.get("choice",{}).get("retain") for step in
                runs[1]["native88"]["mtp"].get("depth",{}).values()):
            reasons.add("path_not_observed")
        if experiment in DRAFT:
            reasons.add("draft_observer_active")
    if experiment in DRAFT or experiment == "lookup":
        reasons.add("policy_changes_work")
    def key(r):
        row, = r["requests"]
        return tuple(row.get(k) for k in ("prompt_tokens", "prefill_tokens", "cached_tokens",
                    "generated_tokens", "finish", "draft_proposed", "draft_accepted", "draft_rounds"))
    if (None in key(first) or any(key(r) != key(first) for r in runs)
            or any(profile87.same_work(first,r) is not True for r in runs)):
        reasons.add("different_work")
    pairs = []
    for arm in "AB":
        rows = [r["requests"][0] for r,x in zip(runs[-8:], "ABBABAAB") if x == arm]
        if any(isinstance(r.get(k), bool) or not isinstance(r.get(k), (int, float))
               or not (0 < r[k] < 1e9) for r in rows for k in ("decode_ms", "client_ms", "generated_tokens")):
            raise ValueError("timing")
        pairs.append(dict(arm=arm, outputs=sum(r["generated_tokens"] for r in rows),
                          decode_ms=sum(r["decode_ms"] for r in rows),
                          client_ms=sum(r["client_ms"] for r in rows)))
    for p in pairs:
        p["decode_tps"] = round(1000 * p["outputs"] / p["decode_ms"], 3)
    # Per-position differences show noise even for a control-vs-control run.
    spans = [r["requests"][0]["decode_ms"] for r in runs[-8:]]
    delta = [round(spans[b]-spans[a], 3) for a,b in ((0,1),(3,2),(5,4),(6,7))]
    out.update(arms=pairs, delta_ms=delta, comparable=not reasons, reasons=sorted(reasons))
    return out
