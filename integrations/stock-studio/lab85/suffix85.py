"""Optimistic ceiling for shorter proposals. No prompt material, policy or speed claims."""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"lab84"))
import screen84
from screen84 import audit, require, prefix83


def ceilings(hist):
    """Keep the original prefix through the first unaccepted proposal.

    Observe only simple shapes. Count the whole measured verification time
    as avoidable whenever ANY trailing proposal could have been removed.
    This is deliberately optimistic. A future planner cannot see acceptance.
    """
    buckets = {}
    for key, cell in hist.items():
        shape, route, proposed, accepted = prefix83._parse(key)
        source, _, _, mode = shape.split("_")
        if (proposed < 2 or mode != "m0" or source == "guided"
                or route not in ("linear", "greedy")):
            continue
        name = key.rsplit("_a", 1)[0]
        acc = buckets.setdefault(name, dict(rounds=0, keep_all_observed=0, oracle_removable=0,
                                             oracle_rounds=0, oracle_verify_upper_us=0))
        n = cell["rounds"]
        keep = min(accepted + 1, proposed)
        acc["rounds"] += n
        acc["keep_all_observed"] = max(acc["keep_all_observed"], keep)
        if keep < proposed:
            acc["oracle_removable"] += (proposed - keep)*n
            acc["oracle_rounds"] += n
            acc["oracle_verify_upper_us"] += cell["verify_us"] + n
    for name, acc in buckets.items():
        proposed = int(name[-1])
        acc["fixed_removable"] = (proposed - acc["keep_all_observed"])*acc["rounds"]
    return buckets


def analyze(data):
    report = screen84.screen(data)
    for i, stage in ((3,"text"), (4,"image")):
        row = data["runs"][i]["requests"][0]
        out = report[stage]
        groups = ceilings(row["prefix83"])
        upper = sum(x["oracle_verify_upper_us"] for x in groups.values())
        require(upper <= out["verification_upper_us"],"times")
        out["unchanged_prefix"] = dict(groups=groups, oracle_verify_upper_us=upper)
        for rate in (100,130):
            # Use unrounded durations. A positive gap beyond the whole cost
            # rules out verification-only savings under this replay contract.
            out["targets"][str(rate)]["exceeds_suffix_only"] = (
                (row["decode_ms"]*1000 - upper - .501)*rate > row["generated_tokens"]*1_000_000)
        rows = out["prefill"]["filtered_rows_including_retries_per_layer"]
        out["prefill"]["lab85_logical_sample_read_bytes_per_layer"] = {
            "baseline": rows*2*16384*4, "reuse": rows*(2*16384+8192)*4, "held": rows*16384*4}
    return report


if __name__=="__main__":
    try:
        require(len(sys.argv)==2,"usage")
        print(json.dumps(analyze(audit.read(Path(sys.argv[1]))),indent=2,allow_nan=False))
    except (ValueError,TypeError,KeyError,AttributeError,IndexError,RecursionError,
            ArithmeticError,OSError,audit.Invalid,audit.probe70.Stop):
        print('{"status":"incomplete_or_invalid"}')
        sys.exit(1)
