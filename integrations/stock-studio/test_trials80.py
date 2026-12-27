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
        for r in (cls.single,cls.grouped):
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

    def compare(self, problem=None):
        calls = []
        def run(*args, **kwargs):
            mode = int(not kwargs.get("single"))
            self.assertTrue(kwargs["long_test"])
            self.assertEqual(kwargs["context"],131072)
            calls.append(mode)
            r = deepcopy(self.grouped if mode else self.single)
            cold = r["requests"][0]
            cold["prefill_ms"] = [70000, 64000, 66000, 72000][len(calls)-1]
            if len(calls) == 2 and problem:
                problem(r)
            return r
        with patch.object(p,"ADAPTER", self.root),patch.object(p.config,"engine_home"), \
                patch("pairs72.time.time_ns",side_effect=[i*100_000_000_000 for i in range(1,9)]), \
                patch.object(p.config,"identity",return_value=(p.config.NATIVE80,"a"*64)), \
                patch("driver79.version",return_value="1.2.3.4"),patch.object(p.pairs72,"power",return_value="balanced"), \
                patch.object(p,"run",side_effect=run),redirect_stdout(StringIO()):
            try:
                code = p.filter_trial(self.root / gufo_model.MODEL, "a"*64)
            except p.Stop:
                code = 1
        path, = self.root.glob("Nano-G80-Filter-*.json")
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
