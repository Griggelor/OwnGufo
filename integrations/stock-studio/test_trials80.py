"""One real loopback controller per mode. Never load a model."""
from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import bridge
import gufo_model
import probe70 as p
import test_g66
import test_probe_long73
import trials80


class FilterTrial(unittest.TestCase):
    setUp = test_g66.Launch.setUp
    launch = test_g66.Launch.launch

    @classmethod
    def setUpClass(cls):
        controller = test_probe_long73.LongController()
        with patch.dict(p.os.environ, {"OWNGUFO_FILTER_CONTROL80":"single", "OWNGUFO_PREFILL80":"0"}):
            cls.single = controller.simulate("ok", single=True)
            cls.grouped = controller.simulate("ok")
            cls.original = controller.simulate("ok", q8_base=True)
        for r in (cls.single,cls.grouped,cls.original):
            if r["verdict"] != "pass":
                raise AssertionError(r["reasons"])

    def test_enable_only_in_filter_control(self):
        for label,field,control,expected in ((p.config.NATIVE80,"1","single","0"),
                                             (p.config.NATIVE80,"0","single",None),
                                             (p.config.NATIVE80,"1","0",None),
                                             (p.config.NATIVE79,"1","single",None)):
            with patch.object(bridge,"require67"):
                self.launch(label,env=dict(OWNGUFO_PREFILL80="0",OWNGUFO_FIELD_TEST=field,
                                           OWNGUFO_FILTER_CONTROL80=control))
            _,env,_ = self.started[-1]
            self.assertEqual(env.get("OWNGUFO_PREFILL80"), expected)
            self.assertNotIn("OWNGUFO_FILTER_CONTROL80",env)
        with patch.object(p,"child") as proc:
            for opts in ({}, {"multimodal":True}, {"boundary":True}, {"switch_test":True}):
                with self.assertRaises(p.Stop):
                    p.run(["-c","131072"], self.root, 1234, single=True, long_test=bool(opts), context=131072, **opts)
            proc.assert_not_called()
        for other in ("--long-context","--plus","--series","--boundary","--long-test","--long-agent","--prefill-cancel"):
            with patch.object(sys, "argv", ["probe", "--filter-trial", other]), redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                p.main()

    def compare(self, problem=None, *, q8=False):
        calls = []
        def run(*args, **kwargs):
            mode = int(not kwargs.get("q8_base" if q8 else "single"))
            self.assertFalse(kwargs.get("single" if q8 else "q8_base"))
            self.assertTrue(kwargs["long_test"])
            self.assertEqual(kwargs["context"],131072)
            calls.append(mode)
            r = deepcopy(self.grouped if mode else self.original if q8 else self.single)
            cold = r["requests"][0]
            cold["prefill_ms"] = [70000, 64000, 66000, 72000][len(calls)-1]
            ms = cold["prefill_ms"]
            cold.update(prefill_tps=round(130000000/ms, 1), ttft_ms=ms+11,
                        duration_ms=ms+500, client_ms=ms+510)
            if len(calls) == 2 and problem:
                problem(r)
            return r
        with patch.object(p,"ADAPTER", self.root),patch.object(p.config,"engine_home"), \
                patch("pairs72.time.time_ns",side_effect=[i*200_000_000_000 for i in range(1,9)]), \
                patch.object(p.config,"identity",return_value=(p.config.NATIVE80,"a"*64)), \
                patch("driver79.version",return_value="1.2.3.4"),patch.object(p.pairs72,"power",return_value="balanced"), \
                patch.object(p,"run",side_effect=run),redirect_stdout(StringIO()):
            try:
                code = p.filter_trial(self.root / gufo_model.MODEL, "a"*64, q8=q8)
            except p.Stop:
                code = 1
        path, = self.root.glob("Nano-G80-Q8-*.json" if q8 else "Nano-G80-Filter-*.json")
        data = json.loads(path.read_text())
        self.assertNotIn(str(self.root), path.read_text())
        path.unlink()
        self.assertEqual(len(calls),len(data["runs"]))
        self.assertEqual(code, int(problem is not None), (calls, data.get("reason")))
        return calls,data

    def test_order_and_early_failure(self):
        calls, trial = self.compare()
        self.assertEqual(calls, [0,1,1,0])
        self.assertEqual(trial["verdict"], "pass")
        s = trial["summary"]
        self.assertTrue(s["identical_answers"])
        self.assertEqual(s["paired_checks"], [1008,16,16,1008])
        self.assertEqual(s["metrics"]["prefill_ms"]["grouped_change_pct"], -8.4507)
        for key, fail in (("answer", lambda r:r["long_test"]["answer_digests"].__setitem__(0,"0"*64)),
                          ("mode", lambda r:r["requests"][0]["filter80"].update(enabled=0)),
                          ("replay", lambda r:r["requests"][0]["filter80"].update(overflows=1)),
                          ("growth", lambda r:r.update(peak_since_ready_mib=r["initial_shared_mib"]+512)),
                          ("hip", lambda r:r.update(loaded_hip_sha256="b"*64)),
                          ("duration", lambda r:r["requests"][0].update(prefill_ms=0)),
                          ("reuse", lambda r:r["long_test"].update(reuse_verified=False))):
            with self.subTest(key=key):
                calls,trial = self.compare(fail)
                self.assertEqual(calls,[0,1])
                self.assertEqual(trial["verdict"],"fail")
                self.assertNotIn("summary",trial)
                if key == "answer":
                    self.assertEqual(trial["reason"],"trial_answer_changed")

    def test_damaged_reports(self):
        _,data = self.compare()
        for field in ("answer_digests","fixture_digest","fixture"):
            t = deepcopy(data)
            del t["runs"][1]["long_test"][field]
            with self.assertRaises(p.Stop):
                trials80.check(t)
        data["runs"][3]["run_info"]["started_ms"] = data["runs"][2]["run_info"]["started_ms"]
        with self.assertRaisesRegex(p.Stop,"overlap"):
            trials80.check(data)

    def test_conflicting_measurements_cannot_reenter_a_trial(self):
        _, good = self.compare(q8=True)
        for label, change in (
                ("milliseconds", lambda r: r["requests"][0].update(prefill_ms=1)),
                ("decode", lambda r: r["requests"][0].update(decode_tps=200)),
                ("client", lambda r: r["requests"][0].update(client_ms=45)),
                ("duration", lambda r: r["requests"][0].update(duration_ms=1)),
                ("cancelled", lambda r: r["requests"][0].update(finish="cancelled")),
                ("metadata", lambda r: r["run_info"].update(ended_ms=r["run_info"]["started_ms"]+1)),
                ("growth", lambda r: r.update(peak_since_ready_mib=r["initial_shared_mib"]+512)),
                ("prefix", lambda r: r["requests"][1].update(cached_tokens=0, cache="miss")),
                ("warmup", lambda r: r["q8_dispatch80"].update(first={"f32_add":1})),
                ("absent", lambda r: r["q8_dispatch80"]["first"].pop("f16_write"))):
            damaged = deepcopy(good)
            for run in damaged["runs"]:
                change(run)
            with self.subTest(label=label), self.assertRaises(p.Stop):
                trials80.check(damaged)
        for invalid in (dict(generation=79), dict(order="BAAB"), dict(runs=None), dict(runs=[None]),
                        dict(verdict="fail"), dict(stage=3), dict(verdict="incomplete",stage="complete")):
            with self.subTest(invalid=invalid), self.assertRaises(p.Stop):
                trials80.check({**good, **invalid})

    def test_optional_cold_diagnostics_do_not_erase_measured_work(self):
        _, good = self.compare()
        fields = ("cache_miss_reason", "common_prefix_tokens", "nearest_checkpoint_tokens")
        for mask in range(1,8):
            trial = deepcopy(good)
            for run in trial["runs"]:
                for i,key in enumerate(fields):
                    if mask & (1<<i):
                        del run["requests"][0][key]
            if mask == 7:
                result = trials80.check(trial)
                self.assertEqual(result["metrics"], good["summary"]["metrics"])
                self.assertNotIn("cache_miss_reason",trial["runs"][0]["requests"][0])
            else:
                with self.assertRaises(p.Stop):
                    trials80.check(trial)
        for key in ("cache_restore_ms", "cache_restore_bytes", "cache_reuse"):
            damaged = deepcopy(trial)
            del damaged["runs"][0]["requests"][0][key]
            with self.assertRaises(p.Stop):
                trials80.check(damaged)
        del trial["runs"][1]["long_test"]["empty_fixture_tokens"]
        with self.assertRaises(p.Stop):
            trials80.check(trial)

    def test_isolated_q8_controller(self):
        calls, trial = self.compare(q8=True)
        self.assertEqual(calls, [0,1,1,0])
        summary = trial["summary"]
        self.assertEqual(summary["experiment"], "Q8")
        self.assertEqual(summary["first_q8_submission"], {"f16_add":1, "f16_write":1, "f32_write":1})
        self.assertEqual(summary["paired_q8_split"], calls)
        self.assertEqual(summary["paired_checks"], [16]*4)
        self.assertEqual(summary["metrics"]["prefill_ms"]["split_change_pct"], -8.4507)
        self.assertNotIn("grouped_change_pct", summary["metrics"]["prefill_ms"])
        for bad in (lambda r:r.pop("q8_dispatch80"),
                    lambda r:r["q8_dispatch80"].update(split=0),
                    lambda r:r["q8_dispatch80"].update(split=True),
                    lambda r:r["q8_dispatch80"].update(first={"f16_add":0}),
                    lambda r:r["q8_dispatch80"].update(first={"f16_add":True}),
                    lambda r:r["q8_dispatch80"].update(first={"f16_add":1,"f32_write":2}),
                    lambda r:r["q8_dispatch80"].update(first={"f16_add":1,"private":1}),
                    lambda r:r["filter80"].update(enabled=0)):
            calls, trial = self.compare(bad,q8=True)
            self.assertEqual(calls,[0,1])
            self.assertEqual(trial["verdict"],"fail")
            self.assertNotIn("summary",trial)

    def test_q8_control_isolation(self):
        for label,field,control,expected in ((p.config.NATIVE80,"1","original","1"),
                                             (p.config.NATIVE80,"0","original",None),
                                             (p.config.NATIVE80,"1","1",None),
                                             (p.config.NATIVE79,"1","original",None)):
            with patch.object(bridge,"require67"):
                self.launch(label,env=dict(OWNGUFO_Q8_BASE80="1", OWNGUFO_FIELD_TEST=field,
                                           OWNGUFO_Q8_CONTROL80=control))
            _,env,_ = self.started[-1]
            self.assertEqual(env.get("OWNGUFO_Q8_BASE80"),expected)
            self.assertNotIn("OWNGUFO_Q8_CONTROL80",env)
            self.assertNotIn("OWNGUFO_PREFILL80",env)
        with patch.object(p,"child") as proc:
            for opts in ({}, {"multimodal":True}, {"boundary":True}, {"switch_test":True}, {"single":True}):
                with self.assertRaises(p.Stop):
                    p.run(["-c","131072"], self.root, 1234, q8_base=True, long_test=bool(opts), context=131072, **opts)
            proc.assert_not_called()
        for other in ("--filter-trial","--long-context","--plus","--series","--boundary","--long-test","--long-agent","--prefill-cancel"):
            with patch.object(sys, "argv", ["probe", "--q8-trial", other]), redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                p.main()

    def test_q8_markers(self):
        import field70
        from test_filter80 import run79, no_filter
        lines = [s.replace("G79","G80") for s in run79()]
        i = next(i for i,s in enumerate(lines) if "event=nano_prefill " in s)
        a,b = no_filter(42)
        a.update(wide="0", capacity_rows="5632", saved_bytes="141295616")
        lines[i:i+1] = [" ".join(f"{key}={value}" for key,value in f.items()) for f in (a,b)]
        text = "event=nano_q8_80 split=1 xh=1 add=1 stage=submitted"
        def report(*markers):
            return field70.evaluate(lines[:i]+list(markers)+lines[i:],measure=True)
        good = report(text)
        self.assertEqual(good["verdict"],"pass")
        self.assertEqual(good["q8_dispatch80"],dict(split=1,first={"f16_add":1}))
        for invalid in (text,text.replace("xh=1","xh=2"),text.replace("add=1","add=-1"),
                        text.replace("split=1","split=0").replace("xh=1","xh=0"),
                        text.replace("submitted","executed"),text+" add=0"):
            self.assertEqual(report(text,invalid)["verdict"],"fail")
