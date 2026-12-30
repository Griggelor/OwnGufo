"""One explicit opt-in, ordered steps, fixed engine, no unsafe progression."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
import os
import sys
import unittest
from unittest.mock import patch

import bridge
import field70
import gufo_model
import probe70 as p
import test_g66
from test_evidence73 import run82


class Series(unittest.TestCase):
    setUp = test_g66.Launch.setUp
    launch = test_g66.Launch.launch

    def test_trace_reserved_for_field_run(self):
        for label, probe, active in ((p.config.NATIVE82, "1", True), (p.config.NATIVE82, "0", False),
                                      (p.config.NATIVE72, "1", False)):
            with patch.object(bridge, "require67"):
                self.launch(label, env={"OWNGUFO_TRACE73":"1", "OWNGUFO_FIELD_TEST":probe})
            args, env, cmd = self.started[-1]
            self.assertTrue(args.strict_vram)
            self.assertIn("--stream-experts=false", cmd)
            self.assertEqual(env.get("OWNGUFO_TRACE73"), "1" if active else None)

    def test_cli_separation_and_confirmation(self):
        for bad in (["--long-agent", "--plus"], ["--long-test", "--compare-6001"],
                    ["--series", "--long-context"], ["--series", "--flash-plan"],
                    ["--series", "--switch-test"], ["--switch-test", "--long-agent"],
                    ["--switch-test", "--long-test"]):
            with patch.object(sys, "argv", ["probe", *bad]), redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                p.main()
        for confirm in (p.confirm_series, p.confirm_long_run, lambda: p.confirm_long_run(switch_test=True)):
            for answer in ("", "nein", "j", EOFError(), " Ja "):
                with patch("builtins.input", side_effect=[answer]), redirect_stdout(StringIO()):
                    self.assertIs(confirm(), answer == " Ja ")
        with patch.object(p, "child") as proc:
            for opts in (dict(long_test=True), dict(multimodal=True), dict(plus=True, long_test=True, context=131072),
                         dict(switch_test=True),dict(switch_test=True,multimodal=True,long_test=True,context=131072),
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
            r = field70.evaluate(run82(), measure=True)
            r.update(chats=7 if plus else 3 if opts["long_test"] else 1)
            if len(seen) == 2:
                if scenario == "shared":
                    r["phases"]["idle"]["max_gpu_shared_mib"] = r["initial_shared_mib"] + 512
                elif scenario == "failed":
                    r.update(verdict="fail", reasons=["usage_mismatch"])
                elif scenario == "changed":
                    (self.root / gufo_model.MTP).write_bytes(b"changed")
            return r
        calls = [(p.config.NATIVE82, "a"*64)] * 5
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
        report, = self.root.glob("Nano-G82-Serie-*.json")
        data = json.loads(report.read_bytes())
        self.assertNotIn(str(self.root), json.dumps(data))
        self.assertEqual(data["adapter_revision"], "G82R3")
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

    def test_overlap_escalation(self):
        for peak, stop in ((None, True), (611, False), (612, True), (900, True)):
            lines = run82()
            lines.append("event=memory_window phase=idle samples=1 gpu_pairs=1 min_ram_free_mib=9500 "
                         "min_commit_free_mib=10000 max_gpu_dedicated_mib=65000 max_gpu_shared_mib=100 min_gpu_dedicated_mib=65000")
            lines.append(f"G82 event=memory_summary unix_ms=166002 pid=112 adapter_pid={os.getpid()} phase=idle samples=245 "
                         "min_ram_free_mib=9500 min_commit_free_mib=10000 max_gpu_dedicated_mib=65000 "
                         "max_gpu_shared_mib=900 phase_overlaps=1" +
                         ("" if peak is None else f" peak_since_ready_mib={peak}"))
            r = field70.evaluate(lines, measure=True)
            self.assertEqual(r["verdict"], "pass", r["reasons"])
            if stop:
                with self.assertRaisesRegex(p.Stop, "shared_growth"):
                    p.check_plus(r, set(), 1)
            else:
                p.check_plus(r, set(), 1)

    def test_require_finish_evidence(self):
        lines = [line for line in run82() if "event=nano_wait " not in line]
        self.assertIn("prefill_finish", field70.evaluate(lines, measure=True)["reasons"])

    def test_failed(self):
        self.assertEqual(len(self.exercise("failed")[1]),2)

    def test_model_changed(self):
        self.assertEqual(len(self.exercise("changed")[1]),2)

    def test_engine_changed(self):
        self.assertEqual(len(self.exercise("wrong_engine")[1]),2)

    def test_final_wait_and_head(self):
        lines = [line for line in run82() if "event=nano_wait " not in line]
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

    def test_refused_probe_vs_failed_allocation(self):
        lines = run82()
        pos = next(i for i,s in enumerate(lines) if "event=nano_prefill" in s)
        for result, reasons in (("failed", ["wide_allocation"]), ("denied", [])):
            event = "event=nano_wide result=" + result + " bytes=9000000000"
            report = field70.evaluate(lines[:pos] + [event] + lines[pos:], measure=True)
            self.assertEqual(report["reasons"], reasons)
            self.assertEqual(report["wide_attempts"][result], 1)
            self.assertEqual(report["verdict"], "fail" if reasons else "pass")

    def test_no_rounding_or_best_of_different_requests(self):
        for pre, dec, target in ((1999.9999,130,False),(3000,49.9999,False),(2000,50,True)):
            report = dict(verdict="pass", long_test=dict(multimodal=True, codes_verified=32),
                          requests=[dict(vision_encoded=1,prefill_tokens=130000,cached_tokens=0,
                                         generated_tokens=100,ttft_ms=75000),{},{}])
            p.score_image_run(report, [dict(step="long_cold",prefill_tps=pre,decode_tps=dec),
                                       dict(prefill_tps=4000,decode_tps=180),{}])
            self.assertIs(report["cold_image_sample"]["at_least_2000_50"], target)
            self.assertEqual(report["cold_image_sample"]["mtp_first_dispatch"], [])
            self.assertEqual(report["cold_image_sample"]["verified_rounds"], {})
            self.assertFalse(report["cold_image_sample"]["at_least_2500_100"])

    def test_phase_targets_use_only_one_cold_image(self):
        for pre, dec, first, second in (
                (1250, 65, (50, 35), (100 * 1750 / 3000, 50)),
                (2500, 130, (0, 0), (100 / 6, 0)),
                (4000, 200, (0, 0), (0, 0))):
            report = dict(verdict="pass", long_test=dict(multimodal=True, codes_verified=32),
                          requests=[dict(vision_encoded=1, prefill_tokens=130000, cached_tokens=0,
                                         generated_tokens=100, ttft_ms=75000), {}, {}])
            p.score_image_run(report, [dict(step="long_cold", prefill_tps=pre, decode_tps=dec),
                                       dict(prefill_tps=4000, decode_tps=180), {}])
            cuts = report["cold_image_sample"]["required_time_cut_pct"]
            for target, (pp, tg) in (("2500_100", first), ("3000_130", second)):
                self.assertAlmostEqual(cuts[target]["prefill"], pp)
                self.assertAlmostEqual(cuts[target]["decode"], tg)
