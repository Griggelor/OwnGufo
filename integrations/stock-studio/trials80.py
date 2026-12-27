"""One controlled 130k Nano filter trial on synthetic text, same executable in A/B/B/A order."""
from math import isfinite
import re
from statistics import median

import pairs72
import filter80
from smoke71 import Stop

ORDER = (0, 1, 1, 0)
METRICS = ("prefill_ms", "prefill_tps", "ttft_ms", "client_ms")
SHA = re.compile("[0-9a-f]{64}")


def require(ok, reason):
    if not ok:
        raise Stop("trial_" + reason)


def _same_run(run, mode, trial):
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
    require(all(type(cold[k]) in (int,float) and isfinite(cold[k]) and cold[k] > 0 for k in METRICS), "timings")
    return (info["scheme"], run["loaded_hip_sha256"], run["load"]["draft_limit"],
            task["fixture_digest"], task["answer_digests"], [x["generated_tokens"] for x in run["requests"]],
            cold["prefill_passes"], tuple(f[k] for k in ("passes", "groups", "submitted", "overflows", "rejected")))


def check(trial):
    """Check all completed stages before proceeding, compare only four complete runs."""
    ids, last = set(), 0
    runs = trial["runs"]
    require(0 < len(runs) <= 4, "length")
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
    except (KeyError, TypeError, IndexError, ValueError, OverflowError) as exc:
        raise Stop("trial_incomplete") from exc
    if len(runs) < 4:
        return None
    samples = [r["requests"][0] for r in runs]
    summary = dict(scope="cold_text_130000", paired_checks=[s["filter80"]["checks"] for s in samples],
                   identical_answers=True, power_known=reference[0] in pairs72.SCHEMES.values(),
                   driver_known=trial["display_driver"] != "unknown", metrics={})
    for key in METRICS:
        values = [s[key] for s in samples]
        single, grouped = median((values[0], values[3])), median(values[1:3])
        summary["metrics"][key] = dict(single=single, grouped=grouped,
                                       grouped_change_pct=round(100*(grouped/single-1), 4),
                                       paired_changes_pct=[round(100*(values[b]/values[a]-1), 4)
                                                           for a,b in ((0,1),(3,2))])
    return summary
