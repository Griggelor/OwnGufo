"""Cross-check G72 evidence against injected losses and contradictory channels."""
import json
import unittest
from unittest.mock import patch

import field70
import probe70
from test_field70 import run72


class Field72(unittest.TestCase):
    def setUp(self):
        self.lines = run72()

    def alter(self, before, after):
        log = "\n".join(self.lines)
        self.assertIn(before, log)
        return field70.evaluate(log.replace(before, after, 1).splitlines())

    def test_incomplete_or_contradictory_evidence(self):
        self.assertEqual(field70.evaluate(self.lines)["verdict"], "pass")
        for before in ("context_tokens=8192", "sessions=1", "draft_limit=3", "model=gufo-nano",
                       "input_tokens=42", "count_ms=1.2", "prefill_tokens=42", "prompt_tokens=42",
                       "ttft_ms=135.2", "cached_tokens=0", "cache=miss", "duration_ms=391.6",
                       "acceptance_pct=40.0", "decode_tps=55.5", "prefill_tps=502.3", "cache_restore_ms=0.0"):
            with self.subTest(missing=before):
                self.assertNotEqual(self.alter(before, "")["verdict"], "pass")
        for before, after in (("ttft_ms=135.2", "ttft_ms=420"), ("prefill_tokens=42", "prefill_tokens=41"),
                              ("input_tokens=42", "input_tokens=43"), ("input_tokens=42", "input_tokens=42 input_tokens=42"),
                              ("cache_restore_ms=0.0", "cache_restore_ms=5"), ("cache=miss", "cache=memory"),
                              ("generated_tokens=14", "generated_tokens=8192"), ("draft_accepted=8", "draft_accepted=19"),
                              ("temperature=0@request", "temperature=1@props")):
            with self.subTest(after=after):
                self.assertEqual(self.alter(before, after)["verdict"], "fail")

    def test_later_bytes_are_included_exactly_once(self):
        self.assertEqual(self.alter("later_bytes=0", "")["verdict"], "fail")
        for value in ("unknown", "1", "18446744073709551616"):
            self.assertIn("capacity_plan", self.alter("later_bytes=0", "later_bytes="+value)["reasons"])
        lines = [s.replace("later_bytes=0", "later_bytes=1").replace("52574741824", "52574741825")
                 for s in self.lines]
        report = field70.evaluate(lines)
        self.assertEqual(report["verdict"], "pass")
        self.assertEqual(report["capacity_plan"]["later_bytes"], 1)

    def test_branch_evidence_is_tied_to_real_work(self):
        marker = "event=nano_mtp source=top"
        for other in ("event=nano_lookup hit=1", "event=nano_mtp source=PRIVATE",
                      marker+"\n"+marker, marker+"\nevent=nano_vision encoded=1"):
            report = self.alter(marker, other)
            self.assertNotEqual(report["verdict"], "pass")
            self.assertNotIn("PRIVATE", json.dumps(report))
        report = self.alter(marker, marker+"\nevent=nano_lookup hit=1\nevent=nano_mtp source=lanes")
        self.assertEqual(report["verdict"], "pass")
        self.assertEqual(report["mtp_sources"], ["top", "lanes"])
        lines = [marker] + [s for s in self.lines if s != marker]
        self.assertIn("draft_order", field70.evaluate(lines)["reasons"])

    def usage(self):
        return dict(prompt_tokens=42, completion_tokens=14, total_tokens=56,
                    draft_tokens=20, draft_tokens_accepted=8, cached_tokens=0,
                    prompt_tokens_details=dict(cached_tokens=0), prompt_tokens_per_second=42000/83.612,
                    completion_tokens_per_second=14/0.25225,
                    gufo=dict(prefill_tokens=42, prefill_chunks=1, draft_rounds=6, cache_hit=False,
                              cache_disk_hit=False, cache_restore_ms=0, cache_restore_bytes=0,
                              cache_snapshot_bytes=0, cache_disk_queued_bytes=0,
                              prefill_ms=83.612, decode_ms=252.25, ttft_ms=135.2))

    def observe(self, usage, extra=""):
        lines = [line + extra if "event=completed " in line else line for line in self.lines]
        state = {}
        with patch.object(probe70.time, "perf_counter_ns", side_effect=[0,400_000_000]), \
                patch.object(probe70, "request", return_value={"usage": usage}):
            probe70.chat(None, None, None, state, "copy", b"")
        return probe70.evidence(lines, state)

    def test_redundant_http_metrics(self):
        self.assertEqual(self.observe(self.usage())["verdict"], "pass")
        for key, wrong in (("total_tokens", 99), ("total_tokens", 56.0),
                           ("prompt_tokens_details", {"cached_tokens": 42}),
                           ("prompt_tokens_details", {"cached_tokens": False}),
                           ("prompt_tokens_details", []), ("prompt_tokens_per_second", 502.3),
                           ("completion_tokens_per_second", 42), ("completion_tokens_per_second", float("nan"))):
            for missing in (False, True):
                with self.subTest(key=key, wrong=wrong, missing=missing):
                    usage = self.usage()
                    if missing:
                        del usage[key]
                    else:
                        usage[key] = wrong
                    self.assertIn("usage_mismatch", self.observe(usage)["reasons"])

    def test_native_cache_bytes_are_authoritative(self):
        for key in ("cache_snapshot_bytes", "cache_disk_queued_bytes"):
            for logged, http, expected in ((None, 0, "pass"), (8192, 8192, "pass"), (8192, 0, "fail"),
                                           (None, 8192, "fail"), ("invalid", 0, "fail")):
                with self.subTest(key=key, logged=logged, http=http):
                    usage = self.usage()
                    usage["gufo"][key] = http
                    result = self.observe(usage, "" if logged is None else f" {key}={logged}")
                    self.assertEqual(result["verdict"], expected)
                    if logged != "invalid":
                        self.assertEqual(result["requests"][0][key], logged or 0)

    def test_http_and_native_must_agree_without_overwriting_native_values(self):
        for key, value in (("ttft_ms", 135.2499), ("ttft_ms", 135.251), ("prefill_ms", 80),
                           ("decode_ms", 250), ("draft_rounds", 5), ("cache_hit", True)):
            with self.subTest(key=key):
                usage = self.usage()
                usage["gufo"][key] = value
                report = self.observe(usage)
                self.assertEqual(report["verdict"], "pass" if value == 135.2499 else "fail", report)
                self.assertEqual(report["requests"][0]["ttft_ms"], 135.2)
                self.assertEqual(report["requests"][0]["cache"], "miss")


    def test_short_windows_request_with_coarse_monotonic_clock(self):
        state = {}
        with patch.object(probe70, "request", return_value={"usage":self.usage()}), \
                patch.object(probe70.time, "monotonic", return_value=12345), \
                patch.object(probe70.time, "perf_counter_ns", side_effect=[9876543210,9876944210]):
            probe70.chat(None,None,None,state,"copy",b"")
        self.assertEqual(state["observations"][0]["client_ms"],.401)

    def test_prefill_component_cache_and_scheduling(self):
        usage = self.usage()
        usage["gufo"].update(component_cache=dict(
            schema="component-cache-v1", reuse="none", selected_tokens=0, captures=2,
            captured_capacity_bytes=8192, global_ledger_bytes=12000, global_peak_ram_bytes=131072,
            remapped_bytes=0, deepest_ram_tokens=24, captured_checkpoint_ids=["PRIVATE"]),
            max_prefill_chunk_tokens=42, active_decode_prefill_chunks=0, max_prefill_layer_groups=2,
            prefill_yield_rounds=0, cache_common_prefix_tokens=24, cache_checkpoint_tokens=16,
            cache_miss_reason="no_compatible_boundary", queue_depth_at_submit=0,
            physical_execution_width=1, queue_ms=.5, shared_prefix_wait_ms=0)
        log = (" cache_schema=component-cache-v1 cache_reuse=none cache_captures=2"
               " cache_captured_capacity_bytes=8192 cache_global_ledger_bytes=12000"
               " cache_miss_reason=no_compatible_boundary common_prefix_tokens=24 nearest_checkpoint_tokens=16")
        result = self.observe(usage,log)
        self.assertEqual(result["verdict"], "pass",result)
        row = result["requests"][0]
        self.assertEqual(row["max_prefill_chunk_tokens"],42)
        self.assertEqual(row["cache_reuse"],"none")
        self.assertEqual(row["component_global_peak_ram_bytes"],131072)
        self.assertEqual(row["common_prefix_tokens"],24)
        self.assertNotIn("PRIVATE", json.dumps(result))
        for old,new in (("captures=2","captures=3"), ("reuse=none","reuse=live"), ("tokens=24","tokens=25"),
                        ("no_compatible_boundary","PRIVATE"),("tokens=16","tokens=17")):
            result = self.observe(usage,log.replace(old,new))
            self.assertEqual(result["verdict"],"fail")
            self.assertNotIn("PRIVATE", json.dumps(result))
        self.assertEqual(self.observe(usage)["verdict"],"fail")
        self.assertEqual(self.observe(self.usage(),log)["verdict"],"fail")
        for key,bad in (("queue_depth_at_submit",1),("physical_execution_width",2),("queue_ms",.6)):
            usage["gufo"][key] = bad
            self.assertEqual(self.observe(usage,log)["verdict"],"fail")
            usage["gufo"].pop(key)
