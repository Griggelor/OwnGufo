"""Path, evidence, sampling and activation checks for G88."""
import json
import re
import unittest
from unittest.mock import patch

import bridge
import compare87
import probe70 as p
import profile87 as obs
import test_g66
import test_probe70
from checks import field64

STEP = ("event=nano_step87 source=mtp cause=worth proposals=0 accepted=0 calls=1 rows=1 "
        "p_milli=234 offered=1 kept=0 candidates=43 winner=1 compact=1 full=0 round_us=7800 "
        "draft_us=1000 target_us=6400 trunk_us=5200 head_us=890 picker_us=6221 list_us=34 draw_us=8 wait_saved=1")
COPY = ("event=nano_lookup87 active=1 action=copy match=10 available=7 requested=5 ran_mtp=0 "
        "proposed=5 accepted=4 emitted=5 us=11030 trained=1")
HEAD = "event=nano_head87 rows=3 tokens=3 exact=1 stage=submitted"


def observe(*lines):
    result = {}
    for line in lines:
        assert obs.observe(re.findall(r"(\w+)=(\S+)", line), result)
    return result


def make(n, a, calls, source="mtp"):
    return (STEP.replace("source=mtp", "source="+source).replace("cause=worth", "cause=draft")
            .replace("proposals=0", f"proposals={n}").replace("accepted=0", f"accepted={a}")
            .replace("calls=1 rows=1", f"calls={calls} rows={n+1}")
            .replace("p_milli=234 offered=1", "p_milli=955 offered=0")
            .replace("wait_saved=1",f"wait_saved={int(calls>0)}")
            .replace("winner=1 compact=1", "winner=0 compact=0"))


class Profile(unittest.TestCase):
    def test_planner_not_fixed_at_three(self):
        for calls in (4,5,7,8):
            row = observe(make(calls, calls, calls))
            self.assertEqual(bool(row.get("invalid")), calls == 8)
            row = observe(make(1,1,calls))
            self.assertEqual(bool(row.get("invalid")), calls == 8)

    def test_reject_corrupt_or_unexpected_fields(self):
        for bad in (STEP + " user=private", STEP + " calls=1", STEP.replace("offered=1", "offered=0 kept=1"),
                    STEP.replace("rows=1", "rows=2"), STEP.replace("trunk_us=5200", "trunk_us=-1"),
                    STEP.replace("calls=1", "calls=-1"), STEP.replace("mtp","private"),
                    STEP.replace("cause=worth","cause=private"), COPY.replace("trained=1","trained=2"),
                    COPY.replace("match=10","match=18"), COPY.replace("requested=5", "requested=9"),
                    COPY.replace("action=copy", "action=mtp"), HEAD.replace("tokens=3", "tokens=4"),
                    "event=nano_direct87 reason=private", "event=nano_step87"):
            with self.subTest(bad=bad):
                self.assertEqual(observe(bad), {"invalid": True})
        self.assertTrue(observe(HEAD,HEAD)["invalid"])

    def test_unknown_time_and_no_proposals(self):
        base = STEP.replace("trunk_us=5200 head_us=890", "trunk_us=-1 head_us=-1")
        lines = [base, make(2,1,2), COPY, HEAD, "event=nano_direct87 reason=context"]
        m = observe(*lines)
        detail = obs.insights(m,{})
        self.assertEqual(detail["paid_zero"],1)
        self.assertEqual(detail["paid_zero_draft_us"],1000)
        self.assertEqual(detail["lookup_us_per_emitted"], {"08_11_copy_5":2206.0})
        self.assertEqual(detail["mean_device_us"], {"mtp_3":dict(samples=1,trunk=5200.0,head=890.0)})
        self.assertEqual(m["total"]["timed"], 1)
        self.assertEqual(m["total"]["head_us"], 890)
        self.assertEqual(m["by_rows"]["mtp_1"]["rounds"], 0)
        self.assertEqual(m["no_proposal"]["worth"]["steps"], 1)
        self.assertEqual(m["direct"]["context"], 1)
        self.assertEqual(obs.activity(m)["lookup_trained"], 1)
        self.assertEqual(field64.summarize(iter(lines))["native87"], dict(scope="log", **m))
        report = dict(native87=m, requests=[dict(draft_rounds=1,draft_proposed=2,draft_accepted=1)])
        self.assertEqual(obs.check(report,"combined"), {"profile87_timing"})
        self.assertIn("profile87_mode", obs.check(report,"dense"))
        report["requests"][0]["draft_accepted"] = 2
        self.assertIn("profile87_counts", obs.check(report,"combined"))

    def test_loopback_to_actual_report_and_fixture(self):
        original, real = test_probe70.run88, p.run
        def fake_log():
            out = []
            for line in original():
                if line.startswith("event=nano_cost79 "):
                    f = dict(re.findall(r"(\w+)=(\S+)", line))
                    out.append(make(int(f["proposed"]),int(f["accepted"]),int(f["depth"]),f["source"]))
                out.append(line)
            return out
        with patch.object(test_probe70, "run88", fake_log), patch.object(
                p, "run", lambda *a, **k:real(*a, **k, trial87="profile")):
            report = test_probe70.Run().simulate(studio=True)
        self.assertEqual(report["verdict"], "pass", report["reasons"])
        self.assertEqual(report["native87"]["total"]["timed"],6)
        self.assertTrue(obs.same_work(report,report))
        bad=json.loads(json.dumps(report))
        bad["requests"][0]["generated_tokens"] += 1
        self.assertFalse(obs.same_work(report,bad))
        bad.pop("timing87")
        del bad["requests"][0]["cache"]
        self.assertIsNone(obs.same_work(report,bad))
        report["run_info"] = dict(unchanged=True)
        self.assertEqual(compare87.fixture(report, False), p.studio_payload())
        self.assertNotIn("SECRET",json.dumps(report))


class Modes(unittest.TestCase):
    setUp = test_g66.Launch.setUp
    launch = test_g66.Launch.launch

    def test_cli_and_sanitized_child(self):
        with patch.object(bridge,"require67"):
            hostile = dict(OWNGUFO_TRIAL87="combined", OWNGUFO_PROFILE87="1", OWNGUFO_HEAD87="1")
            self.launch(p.config.NATIVE88, env=hostile)
            self.assertFalse(any(k.endswith("87") for k in self.started[-1][1]))
            for mode in obs.MODES:
                self.launch(p.config.NATIVE88, ["--nano-trial87",mode])
                _, env, cmd = self.started[-1]
                self.assertNotIn("--nano-trial87", cmd)
                self.assertEqual({k:v for k,v in env.items() if k.endswith("87") or k=="OWNGUFO_TRACE73"},
                                 obs.flags(mode,profile=mode=="profile"))
                self.launch(p.config.NATIVE88, env=dict(OWNGUFO_FIELD_TEST="1", OWNGUFO_TRIAL87=mode))
                _, env, _ = self.started[-1]
                self.assertEqual({k:v for k,v in env.items() if k.endswith("87") or k=="OWNGUFO_TRACE73"},
                                 obs.flags(mode,profile=True))
            for opts in (["--nano-trial87","bad"], ["--nano-trial87","head","--memory-plan"]):
                with self.assertRaises(ValueError):
                    self.launch(p.config.NATIVE88,opts)
            with self.assertRaises(ValueError):
                self.launch(p.config.NATIVE86, ["--nano-trial87","lookup"])
            with self.assertRaises(ValueError):
                self.launch(p.config.NATIVE88,env=dict(OWNGUFO_FIELD_TEST="1", OWNGUFO_TRIAL87="head",
                                                      OWNGUFO_CONTROL86="original"))

    def test_lab_order_and_stop(self):
        for long, fail in ((True,False), (False,False), (False,True)):
            calls = []
            def run(first,digest,ctx,*args,sequence,studio_sample,trial87):
                self.assertEqual(ctx, 131072 if long else 8192)
                self.assertTrue(studio_sample)
                calls.append(trial87)
                sequence["runs"].append(dict(
                    trial87=trial87, studio_sample=dict(fixture_digest="a"*64),
                    native87=observe(make(2,1,2)),
                    requests=[dict(draft_rounds=1,draft_proposed=2,draft_accepted=1)]))
                return int(fail and len(calls)==2)
            with patch.object(p,"launch",run), patch.object(p,"ADAPTER", self.root):
                if fail:
                    with self.assertRaises(p.Stop):
                        p.laboratory87(self.base[1],"d"*64,long)
                else:
                    self.assertEqual(p.laboratory87(self.base[1],"d"*64,long),0)
            self.assertEqual(tuple(calls), ("profile","combined") if long else obs.MODES[:2] if fail else obs.MODES)
            path, = self.root.glob("Nano-G88-Labor-*.json")
            data = json.loads(path.read_bytes())
            self.assertEqual(data["verdict"],"fail" if fail else "pass")
            self.assertEqual(len(data["runs"]),len(calls))
            path.unlink()
