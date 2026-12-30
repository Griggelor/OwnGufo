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
import filter80
import gufo_model
import metrics79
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
            cls.host_original = controller.simulate("ok", host_base=True)
        for r in (cls.single,cls.grouped,cls.original,cls.host_original):
            if r["verdict"] != "pass":
                raise AssertionError(r["reasons"])

    def test_enable_only_in_filter_control(self):
        for label,field,control,expected in ((p.config.NATIVE84,"1","single","0"),
                                             (p.config.NATIVE84,"0","single",None),
                                             (p.config.NATIVE84,"1","0",None),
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

    def compare(self, problem=None, *, q8=False, host=False):
        calls = []
        def run(*args, **kwargs):
            option = "host_base" if host else "q8_base" if q8 else "single"
            mode = int(not kwargs.get(option))
            for key in ("host_base", "q8_base", "single"):
                if key != option:
                    self.assertFalse(kwargs.get(key))
            self.assertTrue(kwargs["long_test"])
            self.assertEqual(kwargs["context"],131072)
            calls.append(mode)
            r = deepcopy(self.grouped if mode else self.host_original if host else self.original if q8 else self.single)
            cold = r["requests"][0]
            cold["prefill_ms"] = [70000, 64000, 66000, 72000][len(calls)-1]
            ms = cold["prefill_ms"]
            cold.update(prefill_tps=round(130000000/ms, 1), ttft_ms=ms+11,
                        duration_ms=ms+500, client_ms=ms+510)
            if host:
                decode = [3000, 2500, 2700, 3500][len(calls)-1]
                cold.update(decode_ms=decode, decode_tps=round(1000*cold["generated_tokens"]/decode, 1),
                            duration_ms=ms+decode+50, client_ms=ms+decode+60)
            if len(calls) == 2 and problem:
                problem(r)
            return r
        with patch.object(p,"ADAPTER", self.root),patch.object(p.config,"engine_home"), \
                patch("pairs72.time.time_ns",side_effect=[i*200_000_000_000 for i in range(1,9)]), \
                patch.object(p.config,"identity",return_value=(p.config.NATIVE84,"a"*64)), \
                patch("driver79.version",return_value="1.2.3.4"),patch.object(p.pairs72,"power",return_value="balanced"), \
                patch.object(p,"run",side_effect=run),redirect_stdout(StringIO()):
            try:
                code = p.filter_trial(self.root / gufo_model.MODEL, "a"*64, q8=q8, host=host)
            except p.Stop:
                code = 1
        name = "Host" if host else "Q8" if q8 else "Filter"
        path, = self.root.glob(f"Nano-G84-{name}-*.json")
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

    def test_generation_and_host_arms(self):
        for opts in ({}, {"q8": True}, {"host": True}):
            _, trial = self.compare(**opts)
            self.assertEqual(trial["generation"], 84)
            self.assertEqual(trials80.check(trial), trial["summary"])
            for edit in (lambda r: r.pop("fast81"), lambda r: r.update(fast81=True),
                         lambda r: r.update(fast81=0), lambda r: r.update(generation=80),
                         lambda r: r.update(generation=84.0), lambda r: r.update(adapter_revision="G82")):
                wrong = deepcopy(trial)
                edit(wrong["runs"][1])
                with self.assertRaises(p.Stop):
                    trials80.check(wrong)
            archived = deepcopy(trial)
            archived["generation"] = 81
            archived.pop("adapter_revision")
            for run in archived["runs"]:
                run.update(generation=81, adapter_revision="G81R5")
                for scope in (run, *run["requests"]):
                    for key in filter80.RECOVERY:
                        scope.get("filter80", {}).pop(key, None)
            self.assertEqual(trials80.check(archived)["generation"], 81)
            if not opts.get("host"):
                old = deepcopy(trial)
                old["generation"] = 80
                for run in old["runs"]:
                    run.update(generation=80, adapter_revision="G80R2")
                    for scope in (run, *run["requests"]):
                        for key in filter80.RECOVERY:
                            scope.get("filter80", {}).pop(key, None)
                    run.pop("fast81")
                    for scope in (run, *run["requests"]):
                        for cell in scope["verify_costs"].values():
                            for key in ("fast81", *metrics79.HOST81):
                                cell.pop(key)
                self.assertEqual(trials80.check(old)["generation"], 80)
                with self.assertRaises(p.Stop):
                    trials80.check(dict(old, stage=4, verdict="incomplete"))

    def test_cache_and_restoration_must_match_in_every_arm(self):
        for opts in ({}, {"host": True}, {"q8": True}):
            _, trial = self.compare(**opts)
            for reason in ("cache_budget_changed", "restoration_changed", "cache_budget"):
                changed = deepcopy(trial)
                run = changed["runs"][1]
                if reason == "cache_budget_changed":
                    run["cache_budget82"]["budget_bytes"] -= 4096
                    run["cache_budget82"]["capacity_bytes"] -= 4096
                elif reason == "restoration_changed":
                    row = run["requests"][2]
                    row["cache_restore_bytes"] += 4096
                    if "component_restored_bytes" in row:
                        row["component_restored_bytes"] = row["cache_restore_bytes"]
                else:
                    run.pop("cache_budget82")
                with self.subTest(opts=opts, reason=reason), self.assertRaisesRegex(p.Stop, "trial_" + reason):
                    trials80.check(changed)

    def test_host_abba_with_matching_work(self):
        calls, data = self.compare(host=True)
        self.assertEqual(calls, [0, 1, 1, 0])
        summary = data["summary"]
        self.assertEqual(summary["experiment"], "Host")
        self.assertEqual(summary["paired_fast81"], calls)
        self.assertEqual(summary["paired_q8_split"], [1]*4)
        self.assertEqual(summary["paired_checks"], [16]*4)
        self.assertEqual([int(x>0) for x in summary["paired_skipped_syncs"]], calls)
        self.assertEqual(summary["metrics"]["decode_ms"], dict(
            original=3250, fast=2600, fast_change_pct=-20,
            paired_changes_pct=[-16.6667, -22.8571]))
        self.assertEqual(trials80.check(data), summary)
        # The cached profile cannot substitute for measurements on each row.
        for change in (lambda r: r["requests"][0].pop("verify_costs"),
                       lambda r: r["requests"][1].update(draft_accepted=0),
                       lambda r: r["requests"][2].update(verify_costs={}),
                       lambda r: r["q8_dispatch80"].update(split=0),
                       lambda r: r["filter80"].update(enabled=0),
                       lambda r: r["long_test"]["answer_digests"].__setitem__(2, "f"*64)):
            calls, bad = self.compare(change, host=True)
            self.assertEqual(calls, [0, 1])
            self.assertNotIn("summary", bad)
        # Swapping tree depths preserves every total, even the number of
        # greedy calls. Only checking the per-shape work catches the swap.
        bad = deepcopy(data)
        row = bad["runs"][1]["requests"][1]
        totals = metrics79.handoff81(row)
        costs = row["verify_costs"]
        left, right = sorted(k for k in costs if k.startswith("tree_"))
        a, b = left.split("_d"), right.split("_d")
        costs[a[0]+"_d"+b[1]] = costs.pop(left)
        costs[b[0]+"_d"+a[1]] = costs.pop(right)
        self.assertEqual(metrics79.handoff81(row), totals)
        with self.assertRaisesRegex(p.Stop, "work_changed"):
            trials80.check(bad)

    def test_handoff_evidence_is_required_in_both_arms(self):
        _, good = self.compare(host=True)
        real = metrics79.handoff81
        for arm, change in ((0, {"skipped_syncs": 1}), (1, {"skipped_syncs": 0}),
                            (1, {"mode": 0}), (0, {"guided_rounds": 0}), (1, {"guided_rounds": 0}),
                            (1, {"head_calls": 999}), (1, {"eligible_handoffs": 999})):
            target = good["runs"][arm]["requests"][0]
            def faulty(row):
                return dict(real(row), **change) if row is target else real(row)
            with self.subTest(arm=arm, change=change), patch.object(metrics79, "handoff81", faulty), self.assertRaises(p.Stop):
                trials80.check(good)

    def test_studio_trace_is_independent_of_control_arms(self):
        with patch.object(bridge,"require67"):
            hostile = dict(OWNGUFO_BASE81="1", OWNGUFO_HOST_CONTROL81="original", OWNGUFO_TRACE73="1")
            self.launch(p.config.NATIVE84,env=hostile)
            self.assertNotIn("OWNGUFO_TRACE73", self.started[-1][1])
            self.launch(p.config.NATIVE84,["--nano-trace"],env=hostile)
            _, env, cmd = self.started[-1]
            self.assertEqual(env["OWNGUFO_TRACE73"],"1")
            self.assertNotIn("--nano-trace",cmd)
            self.assertNotIn("OWNGUFO_BASE81",env)
            self.assertEqual(cmd,self.started[-2][2])
            for mode in ("--direct","--memory-check","--memory-plan"):
                with self.assertRaisesRegex(ValueError,"nano-trace"):
                    self.launch(p.config.NATIVE84,[mode,"--nano-trace"])
            with self.assertRaisesRegex(ValueError,"nano-trace"):
                self.launch(p.config.NATIVE80,["--nano-trace"])

    def test_host_control_isolation(self):
        for label, field, control, expected in ((p.config.NATIVE84, "1", "original", "1"),
                                                (p.config.NATIVE84, "0", "original", None),
                                                (p.config.NATIVE84, "1", "1", None),
                                                (p.config.NATIVE80, "1", "original", None)):
            with patch.object(bridge, "require67"):
                self.launch(label, env=dict(OWNGUFO_FIELD_TEST=field, OWNGUFO_BASE81="1",
                                            OWNGUFO_HOST_CONTROL81=control))
            _, env, _ = self.started[-1]
            self.assertEqual(env.get("OWNGUFO_BASE81"), expected)
            for name in ("OWNGUFO_HOST_CONTROL81", "OWNGUFO_PREFILL80", "OWNGUFO_Q8_BASE80"):
                self.assertNotIn(name, env)
        for option, value in (("OWNGUFO_Q8_CONTROL80","original"), ("OWNGUFO_FILTER_CONTROL80","single")):
            with patch.object(bridge, "require67"), self.assertRaises(ValueError):
                self.launch(p.config.NATIVE84, env={"OWNGUFO_FIELD_TEST":"1",
                            "OWNGUFO_HOST_CONTROL81":"original", option:value})
        with patch.object(p,"child") as proc:
            for opts in ({}, {"multimodal":True}, {"boundary":True}, {"switch_test":True},
                         {"single":True}, {"q8_base":True}):
                with self.assertRaises(p.Stop):
                    p.run(["-c", "131072"], self.root, 1234, host_base=True, long_test=bool(opts),
                          context=131072, **opts)
            proc.assert_not_called()
        for other in ("--q8-trial", "--filter-trial", "--long-context", "--plus", "--series",
                      "--boundary", "--long-test", "--long-agent", "--prefill-cancel"):
            with patch.object(sys, "argv", ["probe", "--host-trial", other]), redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                p.main()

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
        for label,field,control,expected in ((p.config.NATIVE84,"1","original","1"),
                                             (p.config.NATIVE84,"0","original",None),
                                             (p.config.NATIVE84,"1","1",None),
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
