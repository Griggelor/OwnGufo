"""Exercise the actual G88 CLI, bridge, isolated child process and series controller."""
from copy import deepcopy
import json
from pathlib import Path
import re
import unittest
from unittest.mock import patch

import bridge
import compare87
import driver79
import gpu88parse
import lookup88parse
import pairs72
import probe70 as p
import profile88 as obs
import test_g66
import test_probe70
import test_profile87
from checks import field64


def gpu(rows,mask=0):
    v = dict.fromkeys(gpu88parse.FIELDS, -1)
    v.update(rows=rows, prev=0, keep=0, replay=0, settled=0, pos=128000, block=1,
             mixer="gdp", ffn="dense", route=0, hold=0, e2=0, mx=0, used=0, dsa="none",
             idx=0, trunk_us=5200, head_us=890, embed_us=8, block_us=100, read_us=5,
             mix_us=34, bridge_us=11, ffn_us=38, tail_us=12, valid=1)
    if mask:
        v.update(ffn="moe",route=1,mx=mask,used=mask & (51 if rows==1 else 60),
                 router_us=8,latent_us=10,up_us=20,down_us=30,side_us=74,wait_us=3,
                 fork_us=86,tail_us=9)
    return gpu88parse.EVENT+" "+" ".join(f"{k}={x}" for k,x in v.items())


def lookup(n=3,a=1,copy=False):
    v = dict.fromkeys(lookup88parse.FIELDS, 0)
    v.update(searched=1, ran_mtp=1, proposed=3, accepted=1, emitted=2, us=2000)
    v.update(proposed=n,accepted=a,emitted=a+1)
    if copy:
        v.update(match=10,available=7,gap=1,region=2,sites=1,groups=1,lead=1,recent=1,
                 copied=1,ran_mtp=0,first_reject=a+1)
    return lookup88parse.EVENT+" "+" ".join(f"{k}={x}" for k,x in v.items())


def draft(n,a):
    rows = "|".join(f"1,draw,1,1000000,1000000,{'full' if i<=a else 'unreached'},-1,-1,-1,-1,-1,-1,-1"
                    for i in range(n))
    return (f"event=nano_mtp88 mode=observe stop=budget limit={n} attempts={n+1} calls={n} "
            f"proposed={n} accepted={a} emitted={a+1} eos=0 observer_ns=18 rows={rows}")


def simulate(mode="observe", mutate=lambda x:x):
    original, real = test_probe70.run88, p.run
    def log():
        out = []
        first=True
        for line in original():
            if "event=adapter_input" in line:
                out.append("G88 "+obs.marker(mode))
            if line.startswith("event=nano_cost79 "):
                f = dict(re.findall(r"(\w+)=(\S+)", line))
                n,a,calls = map(int,(f["proposed"],f["accepted"],f["depth"]))
                step=test_profile87.make(n,a,calls,"mtp" if calls else "lookup")
                if mode=="observe":
                    if first:
                        out.append("event=nano_mode88 mtp=observe trace=1")
                        first=False
                    out.extend([gpu(n+1),lookup(n,a,not calls)])
                    if not calls:
                        out.append(f"event=nano_lookup87 active=0 action=base match=10 available=7 requested={n} "
                                   f"ran_mtp=0 proposed={n} accepted={a} emitted={a+1} us=2000 trained=0")
                    out.append(step)
                    if calls:
                        out.append(draft(calls,a))
                else:
                    out.append(step.replace("trunk_us=5200 head_us=890","trunk_us=-1 head_us=-1"))
            out.append(line)
        return mutate(out)
    with patch.object(test_probe70, "run88", log), patch.object(
            p, "run", lambda *a, **k:real(*a, **k, trial88=mode)):
        return test_probe70.Run().simulate(studio=True)


def series(report, experiment):
    runs = []
    for mode in obs.plan(experiment):
        r = deepcopy(report)
        r.update(trial88=mode, run_info=dict(series_id="c"*24,engine="1"*64,model_stat="e"*64,
            unchanged=True,scheme=next(iter(pairs72.SCHEMES.values()))))
        r["run_info"]["scheme_end"] = r["run_info"]["scheme"]
        s = r["native88"]
        s.update(mode=mode)
        if not obs.config(mode)["profile"]:
            r["native87"]["total"]["timed"]=0
            r["native88"] = dict(mode=mode)
            r.pop("timing88",None)
        elif mode.startswith("check-") and experiment in obs.MX:
            # Exercise the actual parser and the actual sampled widths.
            for key in ("gpu","mx","used"):
                del s[key]
            for key, row in r["native87"]["by_rows"].items():
                for _ in range(row["timed"]):
                    gpu88parse.observe(s,gpu(int(key.split("_")[-1]),obs.MX[experiment]))
        elif mode=="check-lookup":
            s.update(active=1)
            s["lookup"].update(trials=2, dispatched=0)
        runs.append(r)
    return runs


class Evidence(unittest.TestCase):
    def test_loopback_and_reference(self):
        r = simulate()
        self.assertEqual(r["verdict"], "pass",r["reasons"])
        self.assertEqual(r["timing88"]["gpu_samples"],6)
        self.assertEqual(r["timing88"]["mtp_calls"],15)
        a=r["timing88"]["analysis88"]
        self.assertEqual(a["depth"]["1"]["tested"],4)
        self.assertEqual(a["depth"]["1"]["conditional_acceptance"],.75)
        self.assertEqual(a["depth"]["3"]["hidden_by_rejection"],2)
        self.assertIsNone(a["depth"]["3"]["paired_overlap_change"])
        self.assertIsNone(a["depth"]["5"]["conditional_acceptance"])
        self.assertEqual(a["lookup"]["08_11"]["copy_depth"]["2"]["conditional_acceptance"],.5)
        self.assertTrue(all(x["head_us"]==890 for x in a["target"].values()))
        self.assertEqual(r["native88"]["lookup"]["events"],6)
        r["run_info"] = dict(unchanged=True,series_id="d"*24)
        self.assertEqual(compare87.fixture(r,False),p.studio_payload())
        r["trial87"]="profile"
        with self.assertRaises(p.Stop):
            compare87.fixture(r,False)
        ctrl = simulate("control")
        self.assertEqual(ctrl["verdict"], "pass", ctrl["reasons"])
        self.assertEqual(ctrl["timing88"]["gpu_samples"],0)

    def test_corrupt_missing_and_duplicate(self):
        for event in ("nano_gpu88","nano_mtp88","nano_lookup88","trial88","nano_mode88"):
            def remove(lines):
                lines.pop(next(i for i,s in enumerate(lines) if "event="+event+" " in s))
                return lines
            with self.subTest(event=event):
                r = simulate(mutate=remove)
                self.assertEqual(r["verdict"], "fail")
                self.assertTrue(any(x.startswith("trial88_") for x in r["reasons"]))
        for line in (gpu(4)+" free=secret", lookup()+" private=1",draft(3,1)+" text=abc",
                     "event=nano_unknown88 state=0", "G88 "+obs.marker("observe")):
            s = field64.summarize(iter(["G88 "+obs.marker("observe"),line]))
            self.assertTrue(s["native88"]["invalid"])
            self.assertNotIn("secret",json.dumps(s))

    def test_native_coverage_mutations(self):
        r=simulate()
        for event in (lookup(),lookup().replace("overlap=0","overlap=1"),
                      "event=nano_mtp88 mode=observe stop=abort limit=7 attempts=0 calls=0 "
                      "proposed=0 accepted=0 emitted=0 eos=0 observer_ns=0 rows=-"):
            bad=simulate(mutate=lambda lines:[event,*lines])
            self.assertEqual(bad["verdict"],"fail")
            self.assertIn("native88_order",bad["reasons"])
        bad=simulate(mutate=lambda lines:[re.sub(r"rows=[0-9]", "rows=8", s, count=1)
                                           if "event=nano_gpu88 " in s else s for s in lines])
        self.assertIn("trial88_gpu_coverage",bad["reasons"])
        bad=deepcopy(r)
        bad["native88"]["mtp"]["stops"]["abort"]=1
        self.assertIn("trial88_draft_coverage",obs.check(bad,"observe"))
        bad=deepcopy(r)
        bad["native88"]["lookup"]["shadow"]["broken"]=1
        self.assertIn("trial88_lookup_coverage",obs.check(bad,"observe"))
        bad=deepcopy(r)
        bad["native88"]["lookup"]["searched"]-=1
        self.assertIn("trial88_lookup_coverage",obs.check(bad,"observe"))
        bad=deepcopy(r)
        bad["native88"]["mtp"]["steps"]-=1
        self.assertIn("trial88_draft_coverage",obs.check(bad,"observe"))
        bad=simulate("control")
        bad["native88"].update(mode="worth",announced="worth",mtp_trace=0,
                              mtp=dict(mode="worth",aborted_calls=3,stops={"abort":1}))
        self.assertIn("trial88_draft_coverage",obs.check(bad,"worth"))

    def test_hidden_extra_zero_draft_step(self):
        def extra(lines):
            step = test_profile87.make(0,0,1,"mtp").replace("trunk_us=5200 head_us=890","trunk_us=-1 head_us=-1")
            lines.insert(next(i for i,s in enumerate(lines) if "event=nano_cost79 " in s), step)
            return lines
        result = simulate("control",extra)
        self.assertIn("trial89_emitted",result["reasons"])
        runs = series(simulate(),"noise")
        runs[-1]["requests"][0]["generated_tokens"]+=1
        with self.assertRaises(ValueError):
            obs.comparison(runs,"noise")

    def test_series_guards(self):
        report=simulate()
        # No width-one sample in this recording. The complete mask is unproven.
        self.assertIn("path_not_observed",obs.comparison(series(report,"mx"),"mx")["reasons"])
        for exp in ("noise","overhead","group","lookup"):
            runs=series(report,exp)
            result=obs.comparison(runs,exp)
            self.assertEqual(result["comparable"], exp!="lookup",result)
            self.assertEqual(result["delta_ms"],[0]*4)
            self.assertEqual(result["count"],8 if exp in ("noise","overhead") else 10)
            if exp=="group":
                runs[1]["native88"]["used"]=60
                self.assertIn("path_not_observed",obs.comparison(runs,exp)["reasons"])
            if exp=="lookup":
                self.assertIn("path_not_observed",result["reasons"])
                runs[1]["native88"]["lookup"]["dispatched"]=1
                self.assertEqual(obs.comparison(runs,exp)["reasons"],["policy_changes_work"])
            runs[-1]["run_info"]["scheme_end"]="unknown"
            runs[-1]["run_info"]["model_stat"]="b"*64
            runs[-1]["requests"][0]["prefill_tokens"]+=1
            self.assertTrue({"inputs","power","different_work"}<=set(obs.comparison(runs,exp)["reasons"]))
            with self.assertRaises(ValueError):
                obs.comparison(runs[:-1],exp)


class Modes(unittest.TestCase):
    setUp = test_g66.Launch.setUp
    launch = test_g66.Launch.launch

    def test_bridge_never_inherits_a_trial(self):
        with patch.object(bridge,"require67"):
            hostile = dict(OWNGUFO_TRIAL88="mx", OWNGUFO_GPU88="1", OWNGUFO_MX88="63",
                           OWNGUFO_MTP88="worth", OWNGUFO_LOOKUP88="1")
            self.launch(p.config.NATIVE88, env=hostile)
            self.assertFalse(any(k.endswith("88") for k in self.started[-1][1]))
            for mode in obs.MODES:
                self.launch(p.config.NATIVE88, ["--nano-trial88",mode],env=hostile)
                _, env, cmd = self.started[-1]
                self.assertNotIn("--nano-trial88",cmd)
                self.assertEqual({k:v for k,v in env.items() if k.endswith(("87","88")) or k=="OWNGUFO_TRACE73"},
                                 obs.flags(mode))
                self.launch(p.config.NATIVE88, env=dict(OWNGUFO_FIELD_TEST="1", OWNGUFO_TRIAL88=mode))
                _, env, _ = self.started[-1]
                self.assertEqual("OWNGUFO_TRACE73" in env, mode not in obs.PLAIN)
                for k,v in obs.flags(mode).items():
                    self.assertEqual(env[k],v)
            for extra in (["--nano-trace"],["--memory-plan"],["--nano-trial87","profile"]):
                with self.assertRaises(ValueError):
                    self.launch(p.config.NATIVE88, ["--nano-trial88","head",*extra])
            with self.assertRaises(ValueError):
                self.launch(p.config.NATIVE87, ["--nano-trial88","observe"])
            with self.assertRaises(ValueError):
                self.launch(p.config.NATIVE88,env=dict(OWNGUFO_FIELD_TEST="1", OWNGUFO_TRIAL88="mx",
                                                      OWNGUFO_CONTROL86="original"))

    def test_controller_commits_or_stops(self):
        r = simulate()
        for fail in (False,True):
            def launch(first,digest,ctx,*args,sequence,studio_sample,trial88):
                self.assertTrue(studio_sample)
                self.assertEqual((ctx,trial88),(8192,"observe"))
                sequence["runs"].append(deepcopy(r))
                return 0
            with patch.object(p,"launch",launch),patch.object(p,"ADAPTER", self.root),patch.object(
                    driver79,"version",side_effect=["1","1","2" if fail else "1"]):
                if fail:
                    with self.assertRaisesRegex(p.Stop,"driver_changed"):
                        p.laboratory88(self.base[1],"d"*64,8192,"observe")
                else:
                    self.assertEqual(p.laboratory88(self.base[1],"d"*64,8192,"observe"),0)
            path, = self.root.glob("Nano-G88-Messung-*.json")
            data=json.loads(path.read_bytes())
            self.assertEqual(data["verdict"],"fail" if fail else "pass")
            path.unlink()
