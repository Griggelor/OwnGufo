"""One controlled 130k Nano filter, Q8 or host trial on synthetic text, same executable in A/B/B/A order."""
import json
import re
from statistics import median

import cache73
import metrics79
import pairs72
import filter80
from smoke71 import Stop

ORDER = (0, 1, 1, 0)
METRICS = ("prefill_ms", "prefill_tps", "ttft_ms", "client_ms")
SHA = re.compile("[0-9a-f]{64}")


def require(ok, reason):
    if not ok:
        raise Stop("trial_" + reason)


def q8_evidence(run, mode, *, cold):
    # Pinned Nano kF16 prefill. UpDownF16 stores from half, MoE latent_up
    # adds from half, MQA writes from float. No FP32 Add on this path.
    # A first launch during warmup (0) says nothing about a specific chat.
    branch = run.get("q8_dispatch80")
    shapes = branch.get("first") if isinstance(branch, dict) else None
    return (isinstance(shapes, dict) and set(shapes) == {"f16_add", "f16_write", "f32_write"}
            and all(type(i) is int and (i == 1 if cold else i in (0, 1)) for i in shapes.values())
            and type(branch.get("split")) is int and branch["split"] == mode)


def _host_work(run, mode):
    """Match observed work for all three requests, independently of wall times.

    Histogram equality covers source, verifier width, head depth, tree shape
    and invocation counts. It does not assert an identical order of rounds.
    """
    require(metrics79.run_consistent81(run), "work_changed")
    profiles = metrics79.summarize(run)
    if "verification_profile" in run:
        require(json.dumps(profiles, sort_keys=True) == json.dumps(run["verification_profile"], sort_keys=True),
                "profile")
    require(len(profiles) == 3 and all(p["status"] == "matched" for p in profiles), "coverage")
    work = []
    skipped = None
    for i, row in enumerate(run["requests"]):
        handoff = profiles[i]["host81"]
        require(handoff is not None and handoff["mode"] == mode, "handoff")
        if not i:
            skipped = handoff["skipped_syncs"]
            require(handoff["guided_rounds"] + handoff["greedy_rounds"] > 0 and (skipped > 0 if mode else skipped == 0),
                    "handoff")
        cells = {}
        for shape, cell in row["verify_costs"].items():
            # The key includes depth, independently of the proposal length.
            fields = ("rounds", "proposed", "accepted", "direct", "inline_ids", "greedy81", "guided81", "possible81")
            cells[shape] = tuple(pairs72.number(cell[k], int(k == "rounds"), 2**64-1, integer=True)
                                 for k in fields) + (pairs72.number(cell.get("proposing_rounds", 0), integer=True),)
        calls = tuple(handoff[k] for k in ("rounds", "head_calls", "eligible_handoffs",
                                          "greedy_rounds", "greedy_calls", "guided_rounds", "guided_calls"))
        expanded = row["draft_sources"].get("lookup", {}).get("expanded", 0)
        # Equal proposal/acceptance sums can mask a different distribution
        # of accepted prefixes. Compare work, never timings, across arms.
        prefix = {k:v["rounds"] for k,v in row.get("prefix83", {}).items()}
        work.append((cells, calls, expanded, prefix, row["finish"], row["prompt_tokens"], row["cached_tokens"],
                     row["cache_reuse"], row.get("mtp_first_dispatch")))
    return work, skipped


def _same_run(run, mode, trial):
    q8 = trial["experiment"] == "Q8"
    host = trial["experiment"] == "Host"
    if trial["generation"] in (82, 83, 84, 85, 86, 87, 88):
        require(run.get("adapter_revision"), "environment")
        require(trial.get("adapter_revision") == run["adapter_revision"], "revision")
    require(pairs72.matching_mode(run, trial["generation"], mode if host else 1), "generation_or_arm")
    require(q8_evidence(run, mode if q8 else 1, cold=True), "q8_dispatch")
    shapes = run["q8_dispatch80"]["first"]
    fast = mode if host else 1
    if q8 or host:
        mode = 1  # Only the filter trial may disable grouping.
    info, task, cold = run["run_info"], run["long_test"], run["requests"][0]
    f = cold["filter80"]
    require(filter80.validate_run(run, mode), "filter")
    require(run["verdict"] == "pass" and run["reasons"] == []
            and run["chats"] == len(run["requests"]) == 3 and run["idle_ms"] >= 60000
            and run["temperature"] == run["reasoning_budget_tokens"] == 0
            and run["context"] == run["requested_context"] == 131072
            and run["load"]["speculative"] == "mtp" and run["load"]["sessions"] == 1
            and run["hip_module_status"] == "verified" and SHA.fullmatch(run["loaded_hip_sha256"]),
            "invalid_run")
    if trial["generation"] in (81, 82, 83, 84, 85, 86, 87, 88):
        require(run.get("capacity_check") is True and run.get("hip_runtime_verified") is True
                and run["load"]["context_tokens"] == 131072 and run.get("adapter_revision")
                and pairs72.valid_scheme(info["scheme"])
                and SHA.fullmatch(info["engine"]) and SHA.fullmatch(info["model_stat"])
                and all(re.fullmatch("[a-f0-9]{24}", info[k]) for k in ("id", "series_id")),
                "environment")
    require(info["engine"] == trial["engine"] and info["series_id"] == trial["id"]
            and info["model_stat"] == trial["model"] and info["unchanged"] is True
            and info["scheme"] == info["scheme_end"], "setup")
    require(task["fixture"] == 1 and task["target"] == cold["prompt_tokens"] == cold["prefill_tokens"] == 130000
            and cold["cached_tokens"] == 0 and cold["cache"] == "miss"
            and not any(task.get(k) for k in ("boundary79", "switch_test", "multimodal"))
            and task["answers_verified"] == 3 and task["reuse_verified"] is True
            and SHA.fullmatch(task["fixture_digest"]) and len(task["answer_digests"]) == 3
            and all(SHA.fullmatch(x) for x in task["answer_digests"]), "fixture")
    require(f["enabled"] == mode == run["filter80"]["enabled"]
            and all(r["filter80"]["enabled"] == mode for r in run["requests"] if r["prefill_tokens"])
            and f["groups"] == f["submitted"] + f["rejected"] and f["submitted"] >= f["overflows"]
            and f["submitted"] > 0 and f["checks"] > 0
            and f["saved_checks"] == f["submitted"] - f["checks"]
            and (f["saved_checks"] > 0 if mode else f["saved_checks"] == 0), "filter")
    require(cache73.work_observed(cache73.summarize(run))
            and all(r["finish"] in ("stop", "stop_sequence") and pairs72.clock_valid(r)
                    for r in run["requests"])
            and all(r["cached_tokens"] > task["counts"][0] for r in run["requests"][1:]), "requests")
    require(pairs72.growth_ok(run), "memory")
    pairs72.number(run["max_gpu_shared_mib"], 0, 4095)
    for k in ("min_ram_free_mib", "min_commit_free_mib"):
        pairs72.number(run[k], 8192)
    require(pairs72.rate_valid(cold, "prefill", 130000) and
            pairs72.rate_valid(cold, "decode", cold["generated_tokens"]), "timings")
    start = pairs72.number(info["started_ms"], 1, 10**14, integer=True)
    end = pairs72.number(info["ended_ms"], start+60000, 10**14, integer=True)
    elapsed = pairs72.number(run["load"]["elapsed_ms"], .001) + pairs72.number(run["idle_ms"], 60000, integer=True)
    # Same two coarse wall-clock ticks as the HIP control. Each client
    # request is serial and disjoint from model loading and final idle.
    require(elapsed + sum(r["client_ms"] for r in run["requests"]) <= end-start+34, "timings")
    budget = None
    if trial["generation"] in (82, 83, 84, 85, 86, 87, 88):
        budget = cache73.budget_key82(run)
        require(budget is not None and budget[0] == 2048, "cache_budget")
    work, skipped = _host_work(run, fast) if host else (None, None)
    return (info["scheme"], run["loaded_hip_sha256"], run["load"]["draft_limit"],
            task["fixture_digest"], task["answer_digests"], [x["generated_tokens"] for x in run["requests"]],
            cold["prefill_passes"], shapes, tuple(f[k] for k in ("passes", "groups", "submitted", "overflows", "rejected")),
            run.get("adapter_revision"), work, budget, cache73.restoration_key(run)), skipped


def check(trial):
    """Check all completed stages before proceeding, compare only four complete runs."""
    require(isinstance(trial, dict) and trial.get("experiment") in ("Filter", "Q8", "Host"), "experiment")
    host = trial["experiment"] == "Host"
    archived = not host and trial.get("generation") == 80 and trial.get("stage") == "complete"
    require(type(trial.get("generation")) is int and (trial["generation"] in (81, 82, 83, 84, 85, 86, 87, 88) or archived)
            and trial.get("order") == "ABBA" and isinstance(trial.get("runs"), list)
            and isinstance(trial.get("display_driver"), str), "setup")
    q8 = trial["experiment"] == "Q8"
    ids, last, skipped_syncs = set(), 0, []
    runs = trial["runs"]
    require(0 < len(runs) <= 4, "length")
    require((trial.get("verdict") == "pass" and trial.get("stage") == "complete" and len(runs) == 4)
            or (trial.get("verdict") == "incomplete" and type(trial.get("stage")) is int
                and trial["stage"] == len(runs)), "stage")
    try:
        for i, run in enumerate(runs):
            setup, skipped = _same_run(run, ORDER[i], trial)
            skipped_syncs.append(skipped)
            if not i:
                reference = setup
            elif reference[4] != setup[4]:
                raise Stop("trial_answer_changed")
            require(reference[-2] == setup[-2], "cache_budget_changed")
            require(reference[-1] == setup[-1], "restoration_changed")
            require(reference == setup, "work_changed")
            info = run["run_info"]
            require(info["id"] not in ids and last <= info["started_ms"] < info["ended_ms"], "overlap")
            last = info["ended_ms"]
            ids.add(info["id"])
    except (AttributeError, KeyError, TypeError, IndexError, ValueError, ArithmeticError) as exc:
        raise Stop("trial_incomplete") from exc
    if len(runs) < 4:
        return None
    samples = [r["requests"][0] for r in runs]
    summary = dict(scope="cold_text_130000", paired_checks=[s["filter80"]["checks"] for s in samples],
                   identical_answers=True, power_known=pairs72.known_scheme(reference[0]),
                   driver_known=trial["display_driver"] != "unknown", metrics={})
    summary["experiment"] = trial["experiment"]
    summary["generation"] = trial["generation"]
    if host:
        summary["paired_fast81"] = [run["fast81"] for run in runs]
        summary["paired_skipped_syncs"] = skipped_syncs
    summary["paired_q8_split"] = [run["q8_dispatch80"]["split"] for run in runs]
    summary["first_q8_submission"] = reference[7]
    for key in (METRICS + ("decode_ms", "decode_tps") if host else METRICS):
        values = [s[key] for s in samples]
        single, grouped = median((values[0], values[3])), median(values[1:3])
        change = round(100*(grouped/single-1), 4)
        if host:
            delta = dict(original=single, fast=grouped, fast_change_pct=change)
        elif q8:
            delta = dict(original=single, split=grouped, split_change_pct=change)
        else:
            delta = dict(single=single, grouped=grouped, grouped_change_pct=change)
        delta["paired_changes_pct"] = [round(100*(values[b]/values[a]-1), 4)
                                       for a,b in ((0,1),(3,2))]
        summary["metrics"][key] = delta
    return summary
