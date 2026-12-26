"""Independent expectations on synthetic G73 controller reports."""
from copy import deepcopy
import json
import unittest

from cache73 import summarize
import test_probe_long73


class CacheEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = test_probe_long73.LongController().simulate("ok")

    def setUp(self):
        self.report = deepcopy(self.base)
        self.row = self.report["requests"][2]
        self.long = self.report["long_test"]
        self.turn = self.long["turns"][2]

    def miss(self):
        self.row.update(cache_reuse="none", cache="miss", cached_tokens=0, prefill_tokens=130128,
                        component_selected_tokens=0, component_prefilled_tokens=130128,
                        component_restored_bytes=0, cache_restore_ms=0, cache_restore_bytes=0,
                        cache_miss_reason="no_compatible_boundary", common_prefix_tokens=129999,
                        nearest_checkpoint_tokens=0, prefill_ms=65064, ttft_ms=65076)
        self.turn.update(reuse="none", original_prefix_not_reused=130000)
        self.long["reuse_verified"] = False
        self.report.update(verdict="fail", reasons=["long_reuse"])

    def test_controller_output_is_unchanged(self):
        self.row.update(text="PRIVATE", checkpoint_ids=["PRIVATE"])
        before = deepcopy(self.report)
        result = summarize(self.report)
        self.assertEqual(self.report, before)
        self.assertNotIn("PRIVATE", json.dumps(result, allow_nan=False))
        self.assertEqual(result["status"], "observed")
        cold, live, ram = result["turns"]
        self.assertEqual(cold["miss_reason"], "no_checkpoint")
        self.assertNotIn("prefix_reused_pct", cold)
        self.assertEqual(live["prefix_reused_pct"], 100)
        self.assertEqual(live["beyond_prefix_cached_tokens"], 16)
        self.assertEqual(live["beyond_prefix_prefilled_tokens"], 48)
        self.assertEqual(ram["prefix_prefilled_tokens"], 80)
        self.assertEqual(ram["beyond_prefix_prefilled_tokens"], 128)
        self.assertEqual(ram["restore_to_prefill_ratio"], .01923)
        self.assertEqual(result["followups"], dict(turns_by_source=dict(live=1, ram=1, none=0),
                         prefix_positions=260000, prefix_reused_tokens=259920,
                         prefix_prefilled_tokens=80, prefix_reused_pct=99.96923, prefill_tokens=256))
        self.assertEqual(result["eviction_evidence"], "not_measured")

    def test_boundary_miss_preserves_completed_failure(self):
        self.miss()
        result = summarize(self.report)
        self.assertEqual(result["status"], "observed")
        self.assertEqual(self.report["verdict"], "fail")
        self.assertEqual(result["turns"][2]["common_beyond_candidate_tokens"], 129999)
        self.assertEqual(result["followups"]["prefix_prefilled_tokens"], 130000)
        self.row.update(common_prefix_tokens=0, nearest_checkpoint_tokens=129920)
        self.assertEqual(summarize(self.report)["turns"][2]["common_beyond_candidate_tokens"], 0)
        self.row.update(cache_miss_reason="disabled", nearest_checkpoint_tokens=0)
        self.assertNotIn("common_beyond_candidate_tokens", summarize(self.report)["turns"][2])

    def test_missing_is_unknown_not_zero(self):
        self.miss()
        del self.row["common_prefix_tokens"], self.row["cache_restore_ms"]
        result = summarize(self.report)
        self.assertEqual(result["status"], "incomplete")
        row = result["turns"][2]
        self.assertEqual(row["missing"], ["cache_restore_ms","common_prefix_tokens"])
        self.assertNotIn("common_beyond_candidate_tokens", row)
        self.assertNotIn("cache_restore_ms", row)
        self.assertEqual(row["prefix_reused_tokens"], 0)

    def test_deeper_candidate_does_not_change_selected_work(self):
        self.row.update(component_deepest_live_tokens=130010, component_deepest_ram_tokens=129920)
        row = summarize(self.report)["turns"][2]
        self.assertEqual(row["candidate_beyond_selection_tokens"], 90)
        self.assertEqual(row["prefix_prefilled_tokens"], 80)

    def test_only_header_reused(self):
        self.row.update(cached_tokens=118, component_selected_tokens=118, prefill_tokens=130010,
                        component_prefilled_tokens=130010, prefill_ms=65005, ttft_ms=65020)
        self.turn["original_prefix_not_reused"] = 129882
        self.long["reuse_verified"] = False
        result = summarize(self.report)
        self.assertEqual(result["status"], "observed")
        self.assertFalse(result["turns"][2]["exceeds_empty_fixture"])

    def test_agent_controller_embeds_summary(self):
        report = test_probe_long73.LongController().simulate("agent")
        result = report["prefix_analysis"]
        self.assertEqual(result, summarize(report))
        self.assertTrue(result["multimodal"])
        self.assertEqual(result["status"], "observed")
        self.assertEqual(result["followups"]["turns_by_source"], dict(live=1, ram=1, none=0))

    def test_multimodal_limits(self):
        self.long["multimodal"] = True
        for row, limit in zip(self.report["requests"], (320, 128, 24)):
            row["generated_tokens"] = limit
            if row["step"] != "long_cold":
                row["prompt_tokens"] = 131072-limit
                fresh = row["prompt_tokens"] - row["cached_tokens"]
                row.update(prefill_tokens=fresh, component_prefilled_tokens=fresh,
                           prefill_ms=fresh / 2, ttft_ms=fresh / 2 + 11)
        result = summarize(self.report)
        self.assertTrue(result["multimodal"])
        self.assertEqual(result["status"], "observed")
        for index, key in ((0,"generated_tokens"), (1,"generated_tokens"), (2,"generated_tokens"),
                           (1,"prompt_tokens"), (2,"prompt_tokens")):
            with self.subTest(index=index, key=key):
                bad = deepcopy(self.report)
                row = bad["requests"][index]
                row[key] += 1
                if key == "prompt_tokens":
                    row["prefill_tokens"] += 1
                    row["component_prefilled_tokens"] += 1
                self.assertEqual(summarize(bad)["status"], "inconsistent")

    def test_incomplete_or_contradictory_evidence(self):
        for report in (None, {}, {"long_test": {}}, dict(self.report, requests=[self.row])):
            self.assertEqual(summarize(report)["status"], "incomplete")
        for key, value in (("step","long_cold"), ("cache_restore_ms",float("nan")),
                           ("cache_restore_bytes",False), ("prefill_ms",1e-320),
                           ("component_selected_tokens",129919), ("cached_tokens",129921),
                           ("cache_reuse","PRIVATE"), ("prefill_passes_mismatch",True),
                           ("cache_miss_reason","PRIVATE")):
            with self.subTest(key=key):
                bad = deepcopy(self.report)
                bad["requests"][2][key] = value
                result = summarize(bad)
                self.assertEqual(result["status"], "inconsistent")
                self.assertIsNone(result["followups"])
                self.assertNotIn("PRIVATE", json.dumps(result, allow_nan=False))
