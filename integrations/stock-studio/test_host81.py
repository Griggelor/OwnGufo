"""Production field parser, offline log and independent break-even checks for G81."""
import json
import unittest
from copy import deepcopy

from checks import field64
import field70
import metrics79 as m
from test_evidence73 import run80, run81
from test_metrics79 import measured


class Evidence81(unittest.TestCase):
    def current(self, mode=1):
        report = field70.evaluate(run81(mode), measure=True)
        self.assertEqual(report["verdict"], "pass", report["reasons"])
        return report

    def test_histograms_for_both_modes(self):
        for mode in (0, 1):
            report = self.current(mode)
            row = report["requests"][0]
            host = m.summarize(report)[0]["host81"]
            self.assertEqual(host, dict(rounds=6, head_calls=15, greedy_rounds=2, greedy_calls=9,
                                        guided_calls=0, guided_rounds=0, coupled_calls=0, coupled_rounds=0,
                    skipped_syncs=2*mode, probes=3*mode, eligible_handoffs=4,
                                        eligible_pct_of_greedy_calls=44.444, mode=mode))
            self.assertEqual(host, m.handoff81(row))
            # Earlier generations never acquire a numeric G81 observation.
            old = field70.evaluate(measured(run80()), measure=True)
            self.assertEqual(old["verdict"], "pass")
            self.assertNotIn("host81", m.summarize(old)[0])
            self.assertIsNone(m.handoff81(old["requests"][0]))
            for invalid in (dict(report, verdict="fail"), dict(report, requests=[dict(row, finish="cancelled")])):
                self.assertNotIn("host81", m.summarize(invalid)[0])

    def test_corrupt_field_events(self):
        for key, replacement in (("fast81=1", ""), ("fast81=1", "fast81=0"), ("greedy81=1", "greedy81=0"),
                                 ("guided81=0", "guided81=1"), ("guided81=0", ""),
                                 ("probe81=1", "probe81=2"), ("skip81=1", "skip81=1 skip81=0"),
                                 ("possible81=2", "possible81=3"), ("possible81=2", "possible81=-1"),
                                 ("greedy81=0", "greedy81=1"), ("skip81=0", "skip81=1")):
            lines = run81()
            n = next(i for i, line in enumerate(lines) if key in line)
            lines[n] = lines[n].replace(key, replacement, 1)
            with self.subTest(key=key, change=replacement):
                self.assertNotEqual(field70.evaluate(lines, measure=True)["verdict"], "pass")
                self.assertTrue(field64.summarize(lines)["nano_native"]["issues"])

    def test_offline_log_privacy_and_typed_events(self):
        for mode in (0, 1):
            data = field64.summarize(run81(mode))
            self.assertNotIn("SECRET", json.dumps(data))
            evidence = data["nano_native"]
            self.assertEqual((evidence["fast81"], evidence["scope"], evidence["issues"]), (mode, "log", []))
            self.assertEqual(evidence["verify_costs"], self.current(mode)["verify_costs"])
            self.assertEqual(evidence["observed_host81"],dict(tree_rounds=2,greedy81=2,guided81=0,
                probe81=3*mode,skip81=2*mode,possible81=4))
        old = [line for line in measured(run80()) if "event=nano_cost79 " in line]
        new = [line for line in run81() if "event=nano_cost79 " in line]
        for mixed in (old + new, new + old):
            self.assertIn("verify_cost_marker", field64.summarize(mixed)["nano_native"]["issues"])
        for events in (old, [new[0].replace("possible81=2", "")]):
            self.assertNotIn("generation", field64.summarize(events)["nano_native"])

    def test_phase_plan_whitelist(self):
        plan = field64.summarize(["event=memory_plan draft=mtp host_promotion_subset_bytes=123 "
            "reference_host_promotion_excess_bytes=4 device_mtp_split_subset_bytes=42 "
            "device_prefill_vision_subset_bytes=5 device_workspace_subset_bytes=100 "
            "device_fake_subset_bytes=1 host_ready_disk_subset_bytes=SECRET"])["memory_plans"]
        self.assertEqual(plan, [dict(draft="mtp", host_promotion_subset_bytes=123,
            reference_host_promotion_excess_bytes=4, device_mtp_split_subset_bytes=42,
            device_prefill_vision_subset_bytes=5, device_workspace_subset_bytes=100)])

    def test_bad_aggregates_never_become_zero(self):
        row = self.current()["requests"][0]
        cell = "tree_r6_d5_m0"
        for field, value in (("skip81", True), ("fast81", 0), ("greedy81", 2),
                             ("possible81", 3), ("probe81", -1), ("rounds", 2**64),
                             ("proposed", 5.0), ("direct", 1), ("wait_us", 11)):
            corrupted = deepcopy(row)
            corrupted["verify_costs"][cell][field] = value
            self.assertIsNone(m.handoff81(corrupted))
        for bad in (None, {}, [], dict(row, draft_accepted=0), dict(row, draft_sources=None),
                    dict(row, verify_costs={cell:None}), dict(row, verify_costs={cell:{"proposed":1}})):
            self.assertIsNone(m.handoff81(bad))

    def test_guided_coupled_and_greedy_are_disjoint(self):
        for guided in (0,1):
            lines = [line.replace("greedy81=1 guided81=0 possible81=2",
                                  f"greedy81=0 guided81={guided} possible81=0") for line in run81()]
            report = field70.evaluate(lines, measure=True)
            self.assertEqual(report["verdict"], "pass")
            host = m.summarize(report)[0]["host81"]
            self.assertEqual(host["coupled_calls"],9*(1-guided))
            self.assertEqual(host["guided_calls"],9*guided)
            self.assertEqual(host["skipped_syncs"],2)
            self.assertEqual(host["greedy_calls"],0)
            self.assertIsNone(host["eligible_pct_of_greedy_calls"])

    def test_no_candidates_or_bad_timings(self):
        row = self.current()["requests"][0]
        row.update(generated_tokens=100, prefill_tokens=130000)
        http = dict(prefill_tokens=130000, generated_tokens=100, prefill_ms=40000, decode_ms=625,
                    prefill_tps=3250, decode_tps=160)
        for group in row["verify_costs"].values():
            group["possible81"] = 0
        result = m.time_budget81(row, http, 1)
        self.assertEqual(result["eligible_handoffs"], 0)
        self.assertEqual(result["targets"]["3000_130"], dict(prefill_ms_to_save=0, decode_ms_to_save=0,
            required_us_per_handoff_if_only_change=None, required_us_if_every_guided_transition_saved=None,
            exceeds_all_recorded_tree_wait=False))
        for field, val in (("decode_ms", 625.01), ("prefill_tps", 2000), ("generated_tokens", 99),
                           ("decode_tps", float("nan")), ("prefill_ms", None)):
            self.assertIsNone(m.time_budget81(row, dict(http, **{field: val}), 1))
        for mode in (True, 0, None):
            self.assertIsNone(m.time_budget81(row, http, mode))


class WindowsObservation81(unittest.TestCase):
    def test_explicit_config_never_claims_actual_backend(self):
        import memory_watch as w
        for option, name in ((None, "unset"), ("1", "one"), ("0", "zero"),
                             ("false","other"), ("0 SECRET", "other"), ("", "other")):
            env = {} if option is None else {"GPU_ENABLE_PAL":option}
            self.assertEqual(w.pal_override81(env), name)

    def test_counter_ownership_and_failure(self):
        from unittest.mock import Mock
        import memory_watch as w
        obj = object.__new__(w._Host)
        def fill(process, result):
            self.assertEqual(process, 31415)
            result._obj.value = 128
            return 1
        obj.handle_count = fill
        self.assertEqual(obj.handles(31415), 128)
        obj.handle_count = Mock(return_value=0)
        self.assertIsNone(obj.handles(31415))
        obj.handle_count = None
        self.assertIsNone(obj.handles(31415))

    def test_windows_and_phase_order(self):
        import memory_watch as w
        from types import SimpleNamespace
        messages = []
        watch = w._Watch(SimpleNamespace(pid=1212), messages.append, strict=True)
        for t, n in enumerate((430, 444, 438, 462, None, 460, 420)):
            watch.record("chat" if t < 3 else "idle", (9600,9800,95,11,65500,103), t*6, n)
        watch.flush_window()
        data = field64.summarize(messages)["memory_sampled"]
        self.assertEqual(data["chat"]["handles81"], dict(samples=3,first=430,last=438,low=430,high=444))
        self.assertEqual(data["idle"]["handles81"], dict(samples=3,first=462,last=420,low=420,high=462))
        self.assertTrue(data["idle"]["handles_incomplete81"])
        self.assertEqual(data["idle"]["samples"], 4)
        self.assertNotIn("handles_incomplete81",data["chat"])
        self.assertEqual(watch.overlaps,0)
        self.assertEqual(watch.handle_window,[])

    def test_aggregate_phase_matches_offline_and_live(self):
        lines = run81()
        windows = [i for i,line in enumerate(lines) if "event=memory_window phase=idle " in line]
        self.assertGreater(len(windows), 1)
        for i in windows:
            lines[i] += " handle_samples81=3 first_handles81=111 last_handles81=113 min_handles81=111 max_handles81=130"
        for i, line in enumerate(lines):
            if "event=memory_summary " in line:
                lines[i] += " pal_override81=zero"
        report = field70.evaluate(lines, measure=True)
        self.assertEqual(report["verdict"],"pass")
        bucket = report["phases"]["idle"]
        self.assertEqual(bucket["handles81"]["samples"], 3*len(windows))
        self.assertEqual(field64.summarize(lines)["memory_sampled"]["idle"]["handles81"], bucket["handles81"])
        self.assertTrue(bucket["handles_incomplete81"])
        # Not every historical synthetic log has a final summary.
        self.assertEqual(report.get("pal_override81"), "zero" if any(
            "event=memory_summary " in line for line in lines) else None)
        for i in windows:
            lines[i] = lines[i].replace("min_handles81=111", "min_handles81=123")
        bad = field70.evaluate(lines, measure=True)
        self.assertTrue(bad["phases"]["idle"]["handles_incomplete81"])
        self.assertNotIn("handles81",bad["phases"]["idle"])
        self.assertEqual(bad["verdict"], "pass")

    def test_no_private_value_or_impossible_counts(self):
        from memory_watch import handles81
        fields = dict(handle_samples81="1", first_handles81="123",last_handles81="123",
                      min_handles81="123",max_handles81="123")
        for change in (dict(handle_samples81="0"),dict(first_handles81="SECRET"),
                       dict(last_handles81="122"),dict(handle_samples81="3"),dict(min_handles81="1"),
                       dict(max_handles81="4294967296"),dict(max_handles81="-1")):
            out = {}
            handles81(out, dict(fields, **change), 2)
            self.assertEqual(out,dict(handles_incomplete81=True))

    def test_partial_whole_windows_are_flagged(self):
        lines = run81()
        where = next(i for i,l in enumerate(lines) if "memory_window phase=idle samples=60 " in l)
        lines[where] += (" handle_samples81=60 first_handles81=50 last_handles81=51"
                         " min_handles81=48 max_handles81=55")
        for bucket in (field70.evaluate(lines, measure=True)["phases"]["idle"],
                       field64.summarize(lines)["memory_sampled"]["idle"]):
            self.assertTrue(bucket.get("handles_incomplete81"))
            self.assertEqual(bucket["handles81"]["samples"],60)

    def test_no_hidden_guard_failure(self):
        good="event=completed method=POST path=/v1/chat/completions status=200 outcome=completed finish=stop"
        for invalid in ("event=strict_vram phase=pin_host result=device status=1",
                        "event=strict_vram phase=pin_host result=device status=1 status=0",
                        "event=strict_vram result=deny result=allow",
                        "event=memory_stop phase=idle reason=shared event=memory_window samples=1 gpu_pairs=1",
                        "event=memory_window samples=1 gpu_pairs=1 event=memory_stop",
                        "event=memory_preflight result=blocked result=pass",
                        "event=capacity_plan result=deny result=allow",
                        "event=strict_vram result=device status=PRIVATE"):
            with self.subTest(line=invalid):
                r=field64.summarize([good,invalid])
                self.assertEqual(r["chat_run_status"],"failed")
                self.assertNotIn("PRIVATE",json.dumps(r))
        self.assertEqual(field64.summarize([good, "event=strict_vram result=allow",
            "event=strict_vram result=device status=0"])["chat_run_status"], "completed")
