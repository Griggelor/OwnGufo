"""Offline screening of shorter verification widths on an unchanged draft prefix.

Nothing here changes a model. Do not select a winning width from observational
means at different depths. The sets of prompts reaching them are different.
"""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from checks import compare79 as audit
import prefix83


def screen(hist, verify):
    """What would verification alone have to save for this fixed set of rounds?

    Replay only truncation, leaving the drafter cost in place. The metric is
    *accepted draft tokens per host microsecond*, excluding any correction.
    The integer test is per bucket, before display rounding.
    """
    survival = hist["at_least"]
    accepted, us = hist["accepted"], hist["round_us"]
    audit.require(type(verify) is int and 0 <= verify <= us and sum(survival) == accepted
                  and all(type(n) is int and 0 <= n <= hist["rounds"] for n in survival)
                  and all(a >= b for a,b in zip(survival,survival[1:])), "prefix")
    if not accepted or not us:
        return []
    out = []
    for keep in range(1,len(survival)):
        retained = sum(survival[:keep])
        lost = accepted - retained
        # retained/(us-cut) > accepted/us iff accepted*cut > us*lost.
        minimum_integer_cut = (us*lost)//accepted + 1
        out.append(dict(keep=keep, lost_drafts=lost, retained_drafts=retained,
                        min_recorded_us_to_save=minimum_integer_cut,
                        excluded_even_if_verify_free=verify < minimum_integer_cut))
    return out


def bounds(row):
    summary = prefix83.rebuild(row)
    audit.require(summary, "profile")
    out = {}
    for key, hist in summary.items():
        shape, route, _ = key.rsplit("_", 2)
        source, _, _, mode = shape.split("_")
        if (mode != "m0" or route in ("guided", "none", "coupled")
                or source == "guided" or len(hist["at_least"]) < 2):
            continue
        # A shape may have several routes. Use only its own elapsed verification.
        verify = sum(cell["verify_us"] for k,cell in row["prefix83"].items()
                     if k.rsplit("_a", 1)[0] == key)
        out[key] = dict(rounds=hist["rounds"], verify_us=verify, accepted=hist["accepted"],
                        round_us=hist["round_us"], caps=screen(hist,verify))
    return out


def analyze(data):
    revision = data.get("adapter_revision")
    audit.require(type(data.get("generation")) is int, "generation")
    if revision in ("G81R2", "G81R3", "G81R4", "G81R5"):
        audit.stages(data, 81, audit.ENGINE81, set())
    elif revision in ("G83", "G84", "G85", "G86", "G87", "G88"):
        g = int(revision[1:])
        audit.stages(data, g, audit.current(revision, None, g), set())
    else:
        audit.stages(data, 82, audit.engine82(revision), set())
    result = {}
    for i, stage in ((3,"text"),(4,"image")):
        run = data["runs"][i]
        audit.long_case(run, i == 4)
        result[stage] = bounds(run["requests"][0])
    return dict(scope="fixed_prefix_cold_only", metric="accepted_drafts_per_host_us",
                recommendation=None, **result)


if __name__ == "__main__":
    try:
        audit.require(len(sys.argv)==2, "usage")
        print(json.dumps(analyze(audit.read(Path(sys.argv[1]))), allow_nan=False, indent=2))
    except (ValueError,TypeError,KeyError,AttributeError,IndexError,RecursionError,
            ArithmeticError,OSError,audit.Invalid,audit.probe70.Stop):
        print('{"status":"incomplete_or_invalid"}')
        raise SystemExit(1)
