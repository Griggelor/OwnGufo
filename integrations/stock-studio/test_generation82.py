"""G82 field and archive contracts. Synthetic traces, no model access."""
from copy import deepcopy
import unittest

import field70
import metrics79
import pairs72
from test_evidence73 import run81, run82 as trace82
from test_pairs72 import make


class Generation82(unittest.TestCase):
    def test_only_generation_changes_in_identical_native_work(self):
        for fast in (0, 1):
            old = field70.evaluate(run81(fast), measure=True)
            run = field70.evaluate(trace82(fast), measure=True)
            self.assertEqual(run["verdict"], "pass", run["reasons"])
            self.assertEqual(run, dict(old, generation=82, cache_budget82=run["cache_budget82"]))
            self.assertEqual(run["fast81"], fast)
            self.assertTrue(metrics79.run_consistent81(run))
            summary, = metrics79.summarize(run)
            self.assertEqual(summary["host81"]["mode"], fast)
            self.assertIn("prefix83", summary)
            self.assertIn("planner80", summary)
            self.assertIn("filter80", run)
            del run["requests"][0]["prefix83"]
            self.assertFalse(metrics79.run_consistent81(run))
            self.assertEqual(metrics79.summarize(run)[0]["status"], "partial")

    def test_mixed_protocol_and_incomplete_evidence(self):
        for old, new, reason in (
                ("G82 input_tokens=", "G81 input_tokens=", "mixed_session"),
                ("G82 event=chat_forward", "G81 event=chat_forward", "mixed_session"),
                ("G82 event=memory_guard", "G81 event=memory_guard", "mixed_session"),
                ("OwnGufo-G82-", "OwnGufo-G81-", "mixed_session"),
                ("OwnGufo-G82-", "OwnGufo-G84-", "mixed_session"),
                ("OwnGufo-G82-", "OwnGufo-G88-", "mixed_session"),
                ("OwnGufo-G82-", "OwnGufo-G89-", "engine_identity"),
                (" fast81=1", "", "host81"),
                ("input_tokens=42 context=8192", "input_tokens=42 context=131072", "count_context")):
            with self.subTest(old=old, new=new):
                run = field70.evaluate([s.replace(old, new) for s in trace82()], measure=True)
                self.assertEqual(run["verdict"], "fail")
                self.assertIn(reason, run["reasons"])

    def test_effective_budget_and_disabled_backing(self):
        import cache73
        for selected in (0, 512, 1024, 2048):
            cap = selected << 20
            admission = max(cap, 1 << 30)
            lines = trace82(selected=selected, actual=max(0, cap-4096))
            run = field70.evaluate(lines, measure=True)
            self.assertEqual(run["verdict"], "pass", run["reasons"])
            self.assertEqual(cache73.budget_key82(run), (2048, 8192, cap, max(0, cap-4096)))
            from checks.field64 import summarize
            diag = summarize(lines)
            self.assertEqual(diag["host82"], dict(budget_consistent=True, requested_mib=2048,
                              floor_mib=8192, selected_bytes=cap, backing_limit_bytes=max(0, cap-4096)))
            self.assertEqual(diag["nano_native"]["generation"], 82)
            for key, value in (("admission_bytes", True), ("host_bytes", admission-1),
                               ("checkpoint_bytes", cap+1), ("budget_bytes", cap+1), ("plan_bytes", None)):
                damaged = deepcopy(run)
                damaged["cache_budget82"][key] = value
                self.assertIsNone(cache73.budget_key82(damaged))
            changed = [s.replace("event=nano_host82 checkpoint_bytes=", "event=nano_host82 unknown=")
                       for s in lines]
            self.assertIn("cache_budget82", field70.evaluate(changed, measure=True)["reasons"])

    def test_missing_budget_cannot_be_a_successful_load(self):
        old = run81()
        relabelled = [line.replace("G81", "G82") for line in old]
        self.assertEqual(field70.evaluate(old)["verdict"], "pass")
        self.assertIn("cache_budget82", field70.evaluate(relabelled)["reasons"])
        for request in (0, 2048):
            lines = trace82(requested=request, selected=request)
            expected = ["nano_budget82", "nano_host82", "configured"] + (["nano_cache82"] if request else [])
            for event in expected:
                index = next(i for i, line in enumerate(lines) if "event=" + event + " " in line)
                for copies in (0, 2):
                    with self.subTest(request=request, event=event, copies=copies):
                        broken = lines[:index] + [lines[index]] * copies + lines[index+1:]
                        self.assertEqual(field70.evaluate(broken)["verdict"], "fail")
            i = next(i for i, line in enumerate(lines) if "event=configured " in line)
            if not request:
                for extra in ("", " budget_bytes=0 margin_mib=512"):
                    added = lines[:i] + ["event=nano_cache82" + extra] + lines[i:]
                    self.assertIn("cache_budget82", field70.evaluate(added)["reasons"])
            for name in ("schema", "capacity_bytes", "ram_cache", "disk_capacity_bytes", "disk_backing_bytes"):
                with self.subTest(request=request, field=name):
                    damaged = lines.copy()
                    damaged[i] = damaged[i].replace(" " + name + "=", " " + name + "=1")
                    self.assertIn("cache_budget82", field70.evaluate(damaged)["reasons"])

    def test_tiny_and_impossible_budgets(self):
        import cache73
        for requested, selected, good in ((0, 0, True), (1, 0, True), (43, 0, True),
                                          (43, 43, False), (44, 44, True), (2049, 2048, False)):
            with self.subTest(requested=requested, selected=selected):
                lines = trace82(requested=requested, selected=selected)
                run = field70.evaluate(lines)
                self.assertEqual(run["verdict"] == "pass", good)
                self.assertEqual(cache73.budget_key82(run) is not None, good)
        self.assertIn("cache_budget82", field70.evaluate(trace82(actual=0))["reasons"])
        run = field70.evaluate(trace82(requested=0, selected=0))
        run["cache_budget82"].update(budget_bytes=0, margin_mib=512)
        self.assertIsNone(cache73.budget_key82(run))

    def test_primary_refusal_survives_watcher_exit_in_either_order(self):
        for phase in ("prepare", "direct"):
            for action in ("requested", "job_cleanup"):
                run = field70.evaluate([f"G82 event=memory_stop phase={phase} reason=ram action={action}"])
                self.assertEqual(run["stop_details"], dict(event="memory_stop", phase=phase, reason="ram", action=action))
        denied = "event=strict_vram phase=host_plan result=deny reason=host bytes=100"
        after = "G82 event=memory_stop phase=load reason=gpu_unknown action=already_exited"
        for lines in ((denied, after), (after, denied)):
            run = field70.evaluate(lines)
            self.assertEqual(run["stop_details"], dict(event="strict_vram", phase="host_plan", result="deny",
                                                       reason="host", bytes=100))
            self.assertEqual(run["post_exit_stop"], dict(event="memory_stop", phase="load",
                                                         reason="gpu_unknown", action="already_exited"))
        self.assertNotIn("stop_details", field70.evaluate([after]))

    def test_guard_does_not_allow_comparison(self):
        run = field70.evaluate(trace82() + ["G82 event=memory_stop reason=ram ram_free_mib=8176"], measure=True)
        self.assertIn("memory_stop", run["reasons"])
        self.assertEqual(metrics79.summarize(run)[0]["status"], "excluded")

    def test_pair_needs_both_arms_of_the_same_revision(self):
        sid = "1" * 24
        a, b = [dict(make(i, lambda: trace82(requested=0, selected=0)), adapter_revision="G82") for i in range(2)]
        for run in (a, b):
            run["run_info"]["series_id"] = sid
        self.assertEqual(pairs72.current_pair(a, b, sid)["pairs"], 1)
        for key, value in (("adapter_revision", "G81R5"), ("adapter_revision", "G82R1"),
                           ("generation", 81), ("generation", 82.0), ("fast81", 0)):
            self.assertEqual(pairs72.current_pair(a, dict(b, **{key: value}), sid)["pairs"], 0)
        altered = deepcopy(b)
        del altered["cache_budget82"]
        self.assertEqual(pairs72.current_pair(a, altered, sid)["boundary"], "cache_budget")
        altered = deepcopy(b)
        del altered["adapter_revision"]
        self.assertEqual(pairs72.current_pair(a, altered, sid)["pairs"], 0)

    def test_adjacent_series_recheck_image_answer_and_engine(self):
        from checks import compare79 as diff
        from test_baseline79 import HistoricalComparison, series, PIN82
        from unittest.mock import patch

        HistoricalComparison.setUpClass()
        old = series(81, HistoricalComparison.cases, HistoricalComparison.short)

        pin = PIN82
        new = series(82, HistoricalComparison.cases, HistoricalComparison.short)
        for item in (new, *new["runs"]):
            item["adapter_revision"] = "G82R3"
        with patch.object(diff, "read", return_value=pin):
            result = diff.compare(old, new)
            archive = series(80, HistoricalComparison.cases, HistoricalComparison.short)
            self.assertEqual(diff.compare(archive, old)["image"]["status"], "paired")
        self.assertTrue(result["image"]["answer_digests_equal"])
        self.assertEqual(result["text"]["metrics"]["prefill_ms"]["g82_minus_g81"], 0)
        with self.assertRaisesRegex(diff.Invalid, "engine_pin"):
            diff.compare(old, new, dict(pin, exe_sha256=diff.ENGINE81))
        archive = deepcopy(old)
        for run in archive["runs"]:
            run.pop("cache_budget82", None)
        diagnostic = diff.compare(archive, new, pin)
        self.assertEqual(diagnostic["status"], "no_pair")
        self.assertEqual(diagnostic["image"]["reason"], "budget_unverified")
        self.assertNotIn("metrics", diagnostic["text"])
        self.assertEqual(diagnostic["image"]["g82_budget_bytes"], 2 << 30)
        changed = deepcopy(new)
        changed["runs"][3]["cache_budget82"]["budget_bytes"] -= 4096
        changed["runs"][3]["cache_budget82"]["capacity_bytes"] -= 4096
        changed["runs"][4]["requests"][2]["cache_restore_bytes"] += 4096
        row = changed["runs"][4]["requests"][2]
        if "component_restored_bytes" in row:
            row["component_restored_bytes"] = row["cache_restore_bytes"]
        result = diff.compare(old, changed, pin)
        self.assertEqual(result["text"]["reason"], "different_budget")
        self.assertEqual(result["image"]["reason"], "different_restoration")
        self.assertEqual(result["status"], "no_pair")
        sample = new["runs"][4]["long_test"]
        sample["cold_image_answer_digest"] = "f"*64 if sample["cold_image_answer_digest"] != "f"*64 else "e"*64
        self.assertEqual(diff.compare(old, new, pin)["image"]["status"], "different_answers")
