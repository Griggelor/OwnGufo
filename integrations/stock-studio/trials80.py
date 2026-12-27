"""One controlled 130k Nano filter or Q8 trial on synthetic text, same executable in A/B/B/A order."""
import re
from statistics import median

import cache73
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


def _same_run(run, mode, trial):
    q8 = trial["experiment"] == "Q8"
    require(q8_evidence(run, mode if q8 else 1, cold=True), "q8_dispatch")
    shapes = run["q8_dispatch80"]["first"]
    if q8:
        mode = 1  # Same grouped filter in both Q8 arms.
    info, task, cold = run["run_info"], run["long_test"], run["requests"][0]
    f = cold["filter80"]
    require(filter80.validate_run(run, mode), "filter")
    require(run["generation"] == 80 and run["verdict"] == "pass" and run["reasons"] == []
            and run["chats"] == len(run["requests"]) == 3 and run["idle_ms"] >= 60000
            and run["temperature"] == run["reasoning_budget_tokens"] == 0
            and run["context"] == run["requested_context"] == 131072
            and run["load"]["speculative"] == "mtp" and run["load"]["sessions"] == 1
            and run["hip_module_status"] == "verified" and SHA.fullmatch(run["loaded_hip_sha256"]),
            "invalid_run")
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
    return (info["scheme"], run["loaded_hip_sha256"], run["load"]["draft_limit"],
            task["fixture_digest"], task["answer_digests"], [x["generated_tokens"] for x in run["requests"]],
            cold["prefill_passes"], shapes, tuple(f[k] for k in ("passes", "groups", "submitted", "overflows", "rejected")))


def check(trial):
    """Check all completed stages before proceeding, compare only four complete runs."""
    require(isinstance(trial, dict) and trial.get("experiment") in ("Filter","Q8"),"experiment")
    require(type(trial.get("generation")) is int and trial["generation"] == 80
            and trial.get("order") == "ABBA" and isinstance(trial.get("runs"), list)
            and isinstance(trial.get("display_driver"), str), "setup")
    q8 = trial["experiment"] == "Q8"
    ids, last = set(), 0
    runs = trial["runs"]
    require(0 < len(runs) <= 4, "length")
    require((trial.get("verdict") == "pass" and trial.get("stage") == "complete" and len(runs) == 4)
            or (trial.get("verdict") == "incomplete" and type(trial.get("stage")) is int
                and trial["stage"] == len(runs)), "stage")
    try:
        for i, run in enumerate(runs):
            setup = _same_run(run, ORDER[i], trial)
            if not i:
                reference = setup
            elif reference[4] != setup[4]:
                raise Stop("trial_answer_changed")
            require(reference == setup, "work_changed")
            info = run["run_info"]
            require(info["id"] not in ids and last <= info["started_ms"] < info["ended_ms"], "overlap")
            last = info["ended_ms"]
            ids.add(info["id"])
    except (AttributeError, KeyError, TypeError, IndexError, ValueError, OverflowError) as exc:
        raise Stop("trial_incomplete") from exc
    if len(runs) < 4:
        return None
    samples = [r["requests"][0] for r in runs]
    summary = dict(scope="cold_text_130000", paired_checks=[s["filter80"]["checks"] for s in samples],
                   identical_answers=True, power_known=reference[0] in pairs72.SCHEMES.values(),
                   driver_known=trial["display_driver"] != "unknown", metrics={})
    summary["experiment"] = trial["experiment"]
    summary["paired_q8_split"] = [run["q8_dispatch80"]["split"] for run in runs]
    summary["first_q8_submission"] = reference[7]
    for key in METRICS:
        values = [s[key] for s in samples]
        single, grouped = median((values[0], values[3])), median(values[1:3])
        change = round(100*(grouped/single-1), 4)
        delta = (dict(original=single, split=grouped, split_change_pct=change) if q8 else
                 dict(single=single, grouped=grouped, grouped_change_pct=change))
        delta["paired_changes_pct"] = [round(100*(values[b]/values[a]-1), 4)
                                       for a,b in ((0,1),(3,2))]
        summary["metrics"][key] = delta
    return summary
