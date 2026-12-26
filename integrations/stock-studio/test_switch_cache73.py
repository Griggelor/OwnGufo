"""Independent A/B/A fixture with one short, unrelated middle conversation."""
from copy import deepcopy
import json
import unittest

from cache73 import summarize_switch


def fixture(source="ram", selected=129920, middle=12, b_prompt=80):
    rows, turns = [], []
    for step, prompt, reuse, cached in (("long_cold",130000,"none",0),
                                       ("long_followup",b_prompt,"live" if middle else "none",middle),
                                       ("long_return",130064,source,selected)):
        fresh = prompt - cached
        restored = 65536 if reuse == "ram" else 0
        row = dict(step=step, prompt_tokens=prompt, generated_tokens=23, prefill_tokens=fresh,
                   cache_reuse=reuse, cached_tokens=cached, cache="memory" if cached else "miss",
                   cache_captures=1, cache_restore_bytes=restored, cache_restore_ms=2 if restored else 0,
                   prefill_ms=fresh / 2, ttft_ms=fresh / 2 + 5, component_selected_tokens=cached,
                   component_restored_bytes=restored, component_prefilled_tokens=fresh)
        if not cached:
            row.update(cache_miss_reason="no_checkpoint", common_prefix_tokens=0, nearest_checkpoint_tokens=0)
        rows.append(row)
        turns.append(dict(step=step, reuse=reuse, captures=1, original_prefix_not_reused=(
            None if step == "long_followup" else max(0,130000-cached))))
    return dict(generation=73, requests=rows, long_test=dict(fixture=3, switch_test=True, target=130000,
                turns=turns, empty_fixture_tokens=118, counts=[118,130000], reuse_verified=selected>118,
                answers_verified=3))


class SwitchCache(unittest.TestCase):
    def test_return_is_only_followup(self):
        report = fixture()
        report["requests"][1].update(content="PRIVATE", checkpoint_ids=["PRIVATE"])
        before = deepcopy(report)
        result = summarize_switch(report)
        self.assertEqual(report, before)
        self.assertNotIn("PRIVATE", json.dumps(result, allow_nan=False))
        self.assertEqual(result["status"], "observed")
        self.assertTrue(result["ram_register_reused"])
        self.assertEqual(result["eviction_evidence"], "not_measured")
        _, middle, back = result["turns"]
        self.assertEqual((middle["cached_tokens"], middle["prefill_tokens"]), (12,68))
        self.assertNotIn("prefix_reused_tokens", middle)
        self.assertEqual(back["empty_fixture_overlap_max_tokens"], 118)
        self.assertEqual(back["prefix_reused_beyond_empty_tokens"], 129802)
        self.assertEqual(back["cache_restore_bytes"], 65536)
        self.assertEqual(back["restore_to_prefill_ratio"], .02778)
        self.assertEqual(result["followups"], dict(turns_by_source=dict(live=0,ram=1,none=0),
                         prefix_positions=130000, prefix_reused_tokens=129920,
                         prefix_prefilled_tokens=80, prefix_reused_pct=99.93846, prefill_tokens=144))
        self.assertEqual(summarize_switch(fixture(middle=0,b_prompt=8192))["followups"], result["followups"])

    def test_empty_threshold_and_source_are_independent(self):
        for cached in (1,117,118,119,130000,130016):
            for source in ("live","ram"):
                with self.subTest(source=source,cached=cached):
                    result = summarize_switch(fixture(source,cached))
                    self.assertEqual(result["status"], "observed")
                    self.assertIs(result["ram_register_reused"], source == "ram" and cached > 118)
                    self.assertEqual(result["turns"][2]["exceeds_empty_fixture"], cached > 118)
                    self.assertLessEqual(result["followups"]["prefix_reused_pct"], 100)

    def test_miss_is_observed_even_with_a_checkpoint_candidate(self):
        report = fixture("none",0)
        report["requests"][2].update(cache_miss_reason="no_compatible_boundary",
                                     common_prefix_tokens=130000,nearest_checkpoint_tokens=129920)
        result = summarize_switch(report)
        self.assertEqual(result["status"], "observed")
        self.assertIs(result["ram_register_reused"], False)
        self.assertEqual(result["turns"][2]["common_beyond_candidate_tokens"], 80)
        self.assertEqual(result["followups"]["prefix_prefilled_tokens"], 130000)
        self.assertEqual(result["followups"]["prefill_tokens"], 130064)
        self.assertEqual(result["eviction_evidence"], "not_measured")

    def test_incomplete_cost_does_not_invent_zero(self):
        report = fixture()
        del report["requests"][2]["cache_restore_ms"]
        result = summarize_switch(report)
        self.assertEqual(result["status"], "incomplete")
        self.assertTrue(result["ram_register_reused"])
        self.assertNotIn("restore_to_prefill_ratio", result["turns"][2])
        self.assertEqual(result["turns"][2]["missing"], ["cache_restore_ms"])
        for key in ("empty_fixture_tokens","reuse_verified","turns","answers_verified"):
            broken = fixture()
            del broken["long_test"][key]
            result = summarize_switch(broken)
            self.assertEqual(result["status"], "incomplete")
            self.assertIsNone(result["ram_register_reused"])

    def test_contradictions_never_attest_ram(self):
        cases = [fixture(middle=80), fixture(b_prompt=8193), fixture(middle=0,b_prompt=0)]
        for section,key,bad in (("test","switch_test",False), ("test","fixture",1),
                                ("test","reuse_verified",False), ("test","empty_fixture_tokens",True),
                                ("test","empty_fixture_tokens",128), ("middle","original_prefix_not_reused",0),
                                ("back","step","long_cold"), ("back","cache_reuse","PRIVATE"),
                                ("back","component_selected_tokens",129919), ("back","generated_tokens",65),
                                ("back","cache_restore_bytes",-1), ("back","prefill_ms",float("inf"))):
            report = fixture()
            test = report["long_test"]
            {"test":test, "middle":test["turns"][1], "back":report["requests"][2]}[section][key] = bad
            cases.append(report)
        for i, report in enumerate(cases):
            with self.subTest(case=i):
                result = summarize_switch(report)
                self.assertEqual(result["status"], "inconsistent")
                self.assertIsNone(result["ram_register_reused"])
                self.assertIsNone(result["followups"])
                self.assertNotIn("PRIVATE", json.dumps(result, allow_nan=False))
