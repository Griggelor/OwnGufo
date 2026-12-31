"""G88 single-slot trials. Only aggregate prevalidated closed-schema events."""
import re

import gpu88parse
import lookup88parse
import mtp88parse
import profile87

MX = {"mx": 63, "values": 21, "scales": 42, "single": 3, "group": 12, "pairs": 48}
DRAFT = ("worth", "next1", "next2", "next3")
TRIALS = (*MX, *DRAFT, "lookup", "head")
MODES = ("control", "observe", *TRIALS, *("check-" + name for name in TRIALS))
EVENT = re.compile(r"(?<!\S)event=(nano_\w+88|trial88)(?=\s|$)")


def config(mode):
    if mode not in MODES:
        raise ValueError("Invalid G88 mode")
    profile = mode == "observe" or mode.startswith("check-")
    name = mode.removeprefix("check-")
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
        v = gpu88parse.parse(line)
        if v is None or stats.setdefault("mx", v["mx"]) != v["mx"]:
            raise ValueError("gpu mode")
        stats["used"] = stats.get("used", 0) | v["used"]
        gpu88parse.add(stats.setdefault("gpu", {}), v)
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
        def widths(groups, gpu):
            out = {}
            for name,v in groups.items():
                width = int(name.rsplit(".r" if gpu else "_",1)[1])
                row = out.setdefault(width,[0,0,0])
                for i,k in enumerate(("n" if gpu else "timed","trunk_us","head_us")):
                    row[i] += v.get(k,0)
            return out
        if widths(by,False) != widths(s.get("gpu",{}).get("width",{}),True):
            errors.add("trial88_gpu_coverage")
    return errors


def check(report, mode):
    c = config(mode)
    s = report.get("native88", {})
    errors = set()
    if s.get("mode") != mode or s.get("invalid") or report.get("generation") != 88:
        errors.add("trial88_identity")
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
    gpu, mtp = s.get("gpu", {}), s.get("mtp", {})
    if not (gpu.get("events") and gpu.get("events") == gpu.get("valid") == totals.get("timed")
            and gpu.get("trunk_us") == totals.get("trunk_us")
            and gpu.get("head_us") == totals.get("head_us") and s.get("mx") == c["mx"]):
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
    out = dict(settings=c, field_trace=True, gpu_samples=s.get("gpu", {}).get("valid", 0),
               mx_observed=s.get("used", 0), lookup_trials=s.get("lookup", {}).get("trials", 0),
               lookup_dispatched=s.get("lookup", {}).get("dispatched", 0),
               mtp_calls=m.get("calls", 0), mtp_discarded=m.get("discarded", {}),
               head_rows=report.get("native87", {}).get("head_submission"))
    if c["profile"]:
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
        if (experiment in MX and proof["mx_observed"] != MX[experiment]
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
