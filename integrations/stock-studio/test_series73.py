"""One explicit opt-in, ordered steps, fixed engine, no unsafe progression."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
import sys
import unittest
from unittest.mock import patch

import bridge
import field70
import gufo_model
import probe70 as p
import test_g66
from test_evidence73 import run73


class Series(unittest.TestCase):
    setUp = test_g66.Launch.setUp
    launch = test_g66.Launch.launch

    def test_trace_reserved_for_field_run(self):
        for label, probe, active in ((p.config.NATIVE73, "1", True), (p.config.NATIVE73, "0", False),
                                      (p.config.NATIVE72, "1", False)):
            with patch.object(bridge, "require67"):
                self.launch(label, env={"OWNGUFO_TRACE73":"1", "OWNGUFO_FIELD_TEST":probe})
            args, env, cmd = self.started[-1]
            self.assertTrue(args.strict_vram)
            self.assertIn("--stream-experts=false", cmd)
            self.assertEqual(env.get("OWNGUFO_TRACE73"), "1" if active else None)

    def test_cli_separation_and_confirmation(self):
        for bad in (["--long-agent", "--plus"], ["--long-test", "--compare-6001"],
                    ["--series", "--long-context"], ["--series", "--flash-plan"]):
            with patch.object(sys, "argv", ["probe", *bad]), redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                p.main()
        for confirm in (p.confirm_series, p.confirm_long_run):
            for answer in ("", "nein", "j", EOFError(), " Ja "):
                with patch("builtins.input", side_effect=[answer]), redirect_stdout(StringIO()):
                    self.assertIs(confirm(), answer == " Ja ")
        with patch.object(p, "child") as proc:
            for opts in (dict(long_test=True), dict(multimodal=True), dict(plus=True, long_test=True, context=131072),
                         dict(compare=True, long_test=True, context=131072)):
                with self.assertRaises(p.Stop):
                    p.run(["-c", "131072"], self.root, 1234, **opts)
            proc.assert_not_called()

    def exercise(self, scenario):
        seen = []
        def run(argv, folder, port, **opts):
            c, plus, compare = opts["context"], opts["plus"], opts["compare"]
            self.assertIn("--strict-vram", argv)
            self.assertEqual(int(argv[argv.index("-c")+1]), c)
            seen.append((c, plus, compare, opts["long_test"], opts["multimodal"]))
            r = field70.evaluate(run73(), measure=True)
            r.update(chats=7 if plus else 3 if opts["long_test"] else 1)
            if len(seen) == 2:
                if scenario == "shared":
                    r["phases"]["idle"]["max_gpu_shared_mib"] = r["initial_shared_mib"] + 512
                elif scenario == "failed":
                    r.update(verdict="fail", reasons=["usage_mismatch"])
                elif scenario == "changed":
                    (self.root / gufo_model.MTP).write_bytes(b"changed")
            return r
        calls = [(p.config.NATIVE73, "a"*64)] * 5
        if scenario == "wrong_engine":
            calls[2] = p.config.NATIVE72, "b"*64
        with patch.object(p.config, "engine_home"), patch.object(p.config, "identity", side_effect=calls), \
                patch.object(p, "ADAPTER", self.root), patch.object(p, "run", side_effect=run), \
                patch.object(p.pairs72,"power",return_value="balanced"), redirect_stdout(StringIO()):
            try:
                code = p.series(self.root / gufo_model.MODEL, "a"*64)
            except p.Stop as exc:
                self.assertEqual(str(exc), "series_changed" if scenario == "wrong_engine" else "shared_growth")
                code = 2
        report, = self.root.glob("Nano-G73-Serie-*.json")
        data = json.loads(report.read_bytes())
        self.assertNotIn(str(self.root), json.dumps(data))
        self.assertEqual(len(seen),len(data["runs"]))
        self.assertTrue(all(r["run_info"]["series_id"] == data["id"] for r in data["runs"]))
        return code, seen, data

    def test_order(self):
        code, seen, result = self.exercise("ok")
        self.assertEqual((code,result["verdict"]), (0,"pass"))
        self.assertEqual(seen, [(8192,True,False,False,False), (8192,False,True,False,False),
                                (131072,False,True,False,False), (131072,False,False,True,False),
                                (131072,False,False,True,True)])

    def test_shared_rise(self):
        self.assertEqual(len(self.exercise("shared")[1]),2)

    def test_failed(self):
        self.assertEqual(len(self.exercise("failed")[1]),2)

    def test_model_changed(self):
        self.assertEqual(len(self.exercise("changed")[1]),2)

    def test_engine_changed(self):
        self.assertEqual(len(self.exercise("wrong_engine")[1]),2)

    def test_final_wait_and_head(self):
        lines = run73()
        pos = next(i for i,s in enumerate(lines) if "event=nano_mtp" in s)
        events = ["event=nano_wait final_us=400", "event=nano_wait final_us=3", "event=nano_head mode=screen"]
        r = field70.evaluate(lines[:pos]+events+lines[pos:], measure=True)
        self.assertEqual(r["verdict"], "pass", r["reasons"])
        self.assertEqual(r["target_head_dispatch"], ["screen"])
        self.assertEqual(r["requests"][0]["prefill_finish"], dict(calls=2,total_us=403,max_us=400))
        for bad in ("event=nano_wait final_us=-1", "event=nano_head mode=PRIVATE", events[-1]):
            r = field70.evaluate(lines[:pos]+events+[bad]+lines[pos:], measure=True)
            self.assertEqual(r["verdict"], "fail")
            self.assertNotIn("PRIVATE", json.dumps(r))
