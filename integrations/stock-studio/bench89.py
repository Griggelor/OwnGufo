"""One process per experiment, with separate control and diagnostic runs."""
import argparse
import math
import os
import secrets
from statistics import median
import sys
import time

if __name__ == "__main__":
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parent))

import driver79
import pairs72
import policy89
import probe70 as p
import profile87
import profile88
import series88

CHOICES = (*profile88.PLAIN, "survey", "baseline", "noise", "overhead", *profile88.TRIALS)


def plan(name):
    if name in profile88.PLAIN:
        return [name] if name=="plain" else ["plain",name,name,"plain"]
    if name == "survey":
        return ["control", "observe"]
    if name == "baseline":
        return ["control"]
    return profile88.plan(name)


def ratios(runs):
    """Four position-matched time ratios. A value >1 means B used less time."""
    if len(runs) != 8:
        raise ValueError("pairs")
    result = {}
    for key in ("decode_ms", "client_ms"):
        t = [r["requests"][0][key] for r in runs]
        if any(isinstance(v, bool) or not 0 < v < 1e9 for v in t):
            raise ValueError("duration")
        values = [t[a]/t[b] for a,b in ((0,1),(3,2),(5,4),(6,7))]
        result[key] = dict(a_over_b=values, minimum=min(values), maximum=max(values),
                           geometric_mean=math.prod(values)**0.25, median=median(values))
    return result


def costs(r):
    # A rotating single block per step. No sum of overlapping streams.
    coverage = profile88.gpu_coverage(r)
    if not coverage["matched"]:
        raise p.Stop("trial89_outer")
    total = r["native87"]["total"]
    row, = r["requests"]
    groups = r["native87"]["by_rows"]
    outputs = row["generated_tokens"]
    if (total["steps"]+total["accepted"] != outputs or any(total[k] != sum(b[k] for b in groups.values())
            for k in ("steps","timed","accepted","trunk_us","head_us"))):
        raise p.Stop("trial89_counts")
    # Only the independently closed outer spans, never an extrapolation of
    # a sampled block. These observations cannot predict a changed width.
    outer = {}
    for key,b in groups.items():
        n = b["steps"]
        emitted = n+b["accepted"]
        if not n or n != b["timed"]:
            raise p.Stop("trial89_width")
        outer[key] = dict(steps=n, outputs=emitted,
                          trunk_us_per_step=round(b["trunk_us"]/n,3),
                          head_us_per_step=round(b["head_us"]/n,3),
                          target_us_per_output=round((b["trunk_us"]+b["head_us"])/emitted,3))
    out = dict(complete=coverage["complete"], coverage=coverage, outer_by_source=outer,
               trunk_us=total["trunk_us"], head_us=total["head_us"],
               decode_ms_to_save={str(t):round(max(0,row["decode_ms"]-1000*outputs/t),3)
                                  for t in (100,130)})
    if not coverage["complete"]:
        return out
    gpu = r["native88"]["gpu"]
    out.update(sampled_blocks=gpu["valid"],by_path={})
    for key, group in gpu.get("experts", {}).items():
        n = group["n"]
        out["by_path"][key] = dict(samples=n, mean_us={
            name:round(group[name+"_us"]/n,3) for name in
            ("block","side","wait","router","latent","up","down","fork")
            if name+"_us" in group})
    return out


def valid_row(seq, i, mode, rc):
    if len(seq["runs"]) != i:
        raise p.Stop("trial89_launch")
    r = seq["runs"][-1]
    diagnostic = (rc == 2 and seq["experiment"] == "survey" and mode == "observe"
                  and r.get("verdict") == "partial" and profile88.partial_observe(r))
    if not diagnostic and (rc or r["verdict"] != "pass" or r["reasons"]):
        raise p.Stop("trial89_measurement")
    if (r["trial88"] != mode or r["package_version"] != "G89"
            or r["adapter_revision"] != seq["adapter_revision"]
            or not diagnostic and profile88.check(r, mode)
            or r["requested_context"] != seq["requested_context"] or r["chats"] != 1
            or r["studio_sample"] != seq["runs"][0]["studio_sample"]
            or r["studio_sample"]["verified_fields"] != 32):
        raise p.Stop("trial89_proof")
    p.check_growth(r)
    info = r["run_info"]
    if (info["engine"] != seq["engine"] or info["series_id"] != seq["id"]
            or info["model_stat"] != seq["model"] or info["unchanged"] is not True
            or info["scheme"] != info["scheme_end"]
            or info["scheme"] != seq["runs"][0]["run_info"]["scheme"]
            or info["started_ms"] >= info["ended_ms"]
            or any(t["run_info"]["id"] == info["id"] or
                   t["run_info"]["ended_ms"] > info["started_ms"] for t in seq["runs"][:-1])):
        raise p.Stop("trial89_identity")
    row, = r["requests"]
    if (row["finish"] != "stop" or row["cache"] != "miss" or row["cached_tokens"] != 0
            or row["prefill_tokens"] != row["prompt_tokens"]
            or not pairs72.rate_valid(row,"decode",row["generated_tokens"])
            or not pairs72.rate_valid(row,"prefill",row["prefill_tokens"])
            or not pairs72.clock_valid(row)):
        raise p.Stop("trial89_request")
    if profile88.config(mode)["profile"]:
        seq.setdefault("profiles", {})[i] = costs(r)
    if mode == "observe" and seq["experiment"] == "survey":
        try:
            seq["policy89"] = policy89.evaluate(r)
        except (ValueError, KeyError, TypeError, IndexError, ArithmeticError, AttributeError):
            seq["policy89"] = dict(automatic_promotion=False, status="insufficient_evidence")
    return diagnostic


def record(first, parts, digest, context, experiment, weights):
    order = plan(experiment)
    seq = dict(id=secrets.token_hex(12), model=pairs72.model_stat(parts), engine=digest,
               generation=88, adapter_revision=p.config.ADAPTER_REVISION, package_version="G89",
               order=order, experiment=experiment, runs=[], verdict="incomplete",
               display_driver=driver79.version(), requested_context=context,
               automatic_promotion=False, trace73=experiment not in profile88.PLAIN)
    if weights:
        seq["weights"] = weights
    tag = "Lang" if context == 131072 else "Kurz"
    path = p.ADAPTER / (time.strftime(f"Nano-G89-{experiment}-{tag}-%Y%m%d-%H%M%S-") + seq["id"][:12] + ".json")
    path.touch(exist_ok=False)
    print("Sammelbericht",path.name,flush=True)
    try:
        for i, mode in enumerate(order, 1):
            pairs72.replace_report(path, seq)
            if driver79.version() != seq["display_driver"]:
                raise p.Stop("driver_changed")
            print("Messung",i,"von",len(order),mode,flush=True)
            rc = p.launch(first,digest,context,False,False,False,False,sequence=seq,
                          studio_sample=True,trial88=mode)
            if driver79.version() != seq["display_driver"]:
                raise p.Stop("driver_changed")
            partial = valid_row(seq,i,mode,rc)
            if partial:
                seq.update(verdict="partial",reasons=["trial88_gpu_coverage"],
                           comparison=dict(comparable=False,reasons=["diagnostic_only"]))
                return seq, path
        runs = seq["runs"]
        if experiment in profile88.PLAIN:
            result = dict(comparable=False, reasons=["no_step_trace"],
                          observed=[{k:r["requests"][0][k] for k in (
                              "decode_tps","prefill_tps","client_ms","generated_tokens",
                              "draft_rounds","draft_proposed","draft_accepted")} for r in runs])
            print("Ohne Schrittprofil. Keine Pfadzuordnung oder automatische Freigabe.")
        elif len(order) < 8:
            result = dict(comparable=False, reasons=["diagnostic_only"])
            if experiment == "survey":
                result["same_work"] = profile87.same_work(*runs)
                result["decode_tps"] = [r["requests"][0]["decode_tps"] for r in runs]
                print("Decode im Feldtest, dann mit GPU-Profil",*result["decode_tps"],"t/s.")
                print("Ein Paar liefert keinen Geschwindigkeitsnachweis.")
        else:
            result = profile88.comparison(runs,experiment)
            if seq["display_driver"] == "unknown":
                result.update(comparable=False, reasons=result["reasons"]+["unknown_driver"])
            if result["comparable"]:
                seq["paired_ratios"] = ratios(runs[-8:])
        seq.update(verdict="pass",comparison=result)
        return seq,path
    except p.Stop as exc:
        seq.update(verdict="fail",reasons=[str(exc)])
        raise
    except (ValueError, KeyError, TypeError, IndexError, ArithmeticError, AttributeError):
        seq.update(verdict="fail",reasons=["trial89_proof"])
        raise p.Stop("trial89_proof") from None
    finally:
        pairs72.replace_report(path,seq)


def execute(model, digest, context, experiment, paired):
    first, profile = p.first_split(model)
    if profile.name != "gufo-nano":
        raise p.Stop("nano_only")
    parts = p.resolve(str(first),studio=True)
    stamp = pairs72.model_stat(parts)
    weights = None
    if len(plan(experiment)) > 1:
        print("Pruefe Gewichte einmal vor der Messung.", flush=True)
        weights = series88.content(parts)
    if pairs72.model_stat(parts) != stamp:
        raise p.Stop("model_changed")
    if paired:
        # Keep custom power scheme pseudonyms local to this process.
        control, _ = record(first,parts,digest,context,"noise",weights)
        if not control["comparison"]["comparable"] or pairs72.model_stat(parts) != stamp:
            raise p.Stop("control_unmatched")
        series88.validate(control)
    seq,path = record(first,parts,digest,context,experiment,weights)
    if paired:
        try:
            seq["screen89"] = series88.evaluate(control,seq)
        except ValueError:
            seq["screen89"] = dict(status="unmatched",automatic_promotion=False)
        seq["control_id"] = control["id"]
        pairs72.replace_report(path,seq)
        print("Kontrollvergleich",seq["screen89"])
    print(seq["verdict"].upper(),path.name,*seq["comparison"]["reasons"])
    return 0 if seq["verdict"] == "pass" else 2


def main(args):
    cli = argparse.ArgumentParser()
    cli.add_argument("--experiment",choices=CHOICES,default="survey")
    cli.add_argument("--paired",action="store_true")
    cli.add_argument("--long-context",action="store_true")
    cli.add_argument("--check-install",action="store_true")
    cli.add_argument("--model")
    a = cli.parse_args(args)
    if a.paired and a.experiment not in ("overhead","head",*profile88.MX):
        cli.error("Streuung nur fuer Vergleiche bei gleicher Arbeit")
    if a.check_install:
        print("G89 bench OK")
        return 0
    context = 131072 if a.long_context else 8192
    count = len(plan(a.experiment)) + 8*int(a.paired)
    print("Nano G89",a.experiment,context,"Kontextplaetze,",count,"Starts mit je 65 s Leerlauf.")
    try:
        ok = input("Andere Server beenden. Messung starten? [ja/Nein] ").strip().casefold()=="ja"
    except EOFError:
        ok = False
    if not ok:
        print("Abgebrochen. Kein Modellstart.")
        return 0
    if os.name!="nt" or not (p.ADAPTER/"llama-server.exe").is_file():
        raise p.Stop("matching_G89_required")
    label,digest = p.config.identity(p.config.engine_home(p.ADAPTER))
    if label!=p.config.NATIVE88:
        raise p.Stop("matching_G89_required")
    model = a.model or p.select_model()
    return execute(model,digest,context,a.experiment,a.paired) if model else 0


if __name__=="__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except p.Stop as exc:
        print("Abbruch",exc)
    except (ValueError, OSError, KeyboardInterrupt):
        print("Abgebrochen. Paket, Schreibrechte und Modellteile pruefen.")
    raise SystemExit(2)
