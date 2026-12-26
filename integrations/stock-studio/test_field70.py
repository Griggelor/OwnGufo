"""Replay the actual G69 watcher, with synthetic counters and virtual time."""
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import field70
import memory_watch


def run_log():
    lines = [
        "G70 event=engine_capabilities strict_allocator=1 nano_wait_check=1 qwen_need=1 joint_nano_plan=1",
        "G70 event=memory_guard ram_floor_mib=8192 commit_floor_mib=8192 shared_stop_mib=4096",
        "G70 event=placement_request mode=resident strict=1 verified_switch=1 offline=0",
        "G70 event=memory_plan profile=gufo-nano context=8192 slots=1 draft=mtp",
        "G70 event=memory_preflight result=pass reason=within_estimate",
        "G70 event=queue_policy engine=fixed policy=engine fix=present",
        "G70 event=adapter_capabilities count=stock native_g64=0 memory_watch=1",
        "G70 engine=OwnGufo-G70-cb2674bb sha256=0123456789abcdef profile=gufo-nano native scheduler/KV/template, draft=mtp, vision=on, context=8192",
    ]
    watch = memory_watch._Watch(SimpleNamespace(pid=112), lines.append, strict=True)

    def sample(phase, t, shared=100):
        with patch.object(memory_watch.time, "time_ns", return_value=t * 1000000):
            watch.record(phase, (9500, 10000, 50, 20, 65000, shared), (t-10)/1000)

    sample("load", 100000)
    lines += ["event=nano_plan result=allow trunk_bytes=50000000000 mtp_bytes=1000000000 other_bytes=78 "
              "staging_bytes=1000000 total_bytes=51001000078",
              "event=nano_upload allocator=device stream=0 trunk_bytes=50000000000 mtp_bytes=1000000000",
              "G70 event=engine_contract version=unknown slots=1 context=8192 vision=1 release_match=unknown"]
    sample("ready", 100250)
    lines += ["G70 event=adapter_input unix_ms=100500 route=v1_chat_completions bytes=123",
              "G70 event=chat_options temperature=1@props",
              "G70 event=chat_forward unix_ms=100505"]
    sample("chat", 100510)
    sample("chat", 100760)
    lines += ["[INFO] request=secret event=completed method=POST path=/v1/chat/completions "
              "status=200 outcome=completed generated_tokens=14 draft_rounds=6 draft_proposed=20 finish=stop",
              "G70 event=chat_end unix_ms=101000", "event=field_idle begin=1 unix_ms=101001"]
    for i in range(260):
        sample("idle", 101010 + 250*i, 480 if i == 30 else 100)
    lines.append("event=field_idle end=1 unix_ms=166001")
    return lines


class Field70(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lines = run_log()

    def change(self, before, after):
        log = "\n".join(self.lines)
        self.assertIn(before, log)
        return field70.evaluate(log.replace(before, after, 1).splitlines())

    def test_real_watcher_and_privacy(self):
        result = field70.evaluate(iter(self.lines))
        self.assertEqual(result["verdict"], "pass", result)
        self.assertEqual((result["chat_samples"], result["idle_samples"]), (2, 240))
        self.assertEqual(result["max_gpu_shared_mib"], 480)
        self.assertEqual(result["max_idle_gap_ms"], 15000)
        for private in ("secret", "pid", "sha256", "unix_ms"):
            self.assertNotIn(private, json.dumps(result, allow_nan=False))

    def test_legacy_and_required_evidence(self):
        legacy = [line.replace("G70", "G69").replace("cb2674bb", "fbb2a8cb").replace(" joint_nano_plan=1", "")
                  for line in self.lines if "event=nano_plan" not in line]
        self.assertEqual(field70.evaluate(legacy)["verdict"], "pass")
        for marker in ("nano_plan", "nano_upload", "memory_guard", "memory_preflight", "engine=OwnGufo",
                       "chat_forward", "chat_options", "event=completed", "event=chat_end", "memory_window phase=chat",
                       "phase=idle samples=", "field_idle end", "field_idle begin"):
            with self.subTest(marker=marker):
                self.assertTrue(any(marker in line for line in self.lines))
                result = field70.evaluate(line for line in self.lines if marker not in line)
                self.assertNotEqual(result["verdict"], "pass")

    def test_failures(self):
        for before, after in [
            ("joint_nano_plan=1", "joint_nano_plan=0"), ("total_bytes=51001000078", "total_bytes=0"),
            ("staging_bytes=1000000", "staging_bytes=0"),
            ("result=allow", "result=deny"), ("result=pass", "result=blocked"),
            ("policy=engine", "policy=inherited"), ("mtp_bytes=1000000000", "mtp_bytes=0"),
            ("stream=0 trunk_bytes=50000000000", "stream=0 trunk_bytes=1"), ("allocator=device", "allocator=managed"),
            ("stream=0", "stream=1"), ("strict=1", "strict=0"), ("slots=1", "slots=2"),
            ("outcome=completed", "outcome=stream_error"), ("finish=stop", "finish=cancelled"),
            ("status=200", "status=500 status=200"), ("pid=112", "pid=113"),
            ("max_gpu_shared_mib=480", "max_gpu_shared_mib=4096"),
            ("min_ram_free_mib=9500", "min_ram_free_mib=8191"),
        ]:
            with self.subTest(after=after):
                self.assertEqual(self.change(before, after)["verdict"], "fail")
        for extra in (self.lines, ["event=gpu_wait_gave_up: secret"], ["event=memory_stop"],
                      ["G70 Windows memory guard unavailable or tripped. Closing child job."],
                      ["event=strict_vram result=failed"], ["event=expert_placement mode=stream"],
                      ["event=chat_options"], ["event=adapter_input unix_ms=166200 route=v1_chat_completions"]):
            self.assertEqual(field70.evaluate(self.lines + extra)["verdict"], "fail")

    def test_polling_and_adapter_failures(self):
        for path in ("/ready", "/health"):
            poll = f"[ERROR] [http] event=completed method=GET path={path} status=503 outcome=completed"
            self.assertEqual(field70.evaluate(self.lines[:9] + [poll] + self.lines[9:])["verdict"], "pass")
            self.assertEqual(field70.evaluate(self.lines + [poll])["verdict"], "fail")
        for event in ("adapter_incomplete", "adapter_drain_timeout"):
            self.assertEqual(field70.evaluate(self.lines + ["event=" + event])["verdict"], "fail")

    def test_lost_or_duplicated_windows(self):
        for i, line in enumerate(self.lines):
            if "event=memory_window" in line:
                with self.subTest(i=i):
                    for copies in (0, 2):
                        lines = self.lines[:i] + [line] * copies + self.lines[i+1:]
                        self.assertNotEqual(field70.evaluate(lines)["verdict"], "pass")

    def test_runtime_timing_and_counter_loss(self):
        # The HTTP thread can log a completion after the forwarding thread closed.
        lines = list(self.lines)
        index = next(i for i, line in enumerate(lines) if "event=completed" in line)
        lines.insert(index + 1, lines.pop(index))
        self.assertEqual(field70.evaluate(lines)["verdict"], "pass")
        for before, after in (("gpu_dedicated_mib=65000", "gpu_dedicated_mib=unknown"),
                              ("gpu_shared_mib=100", "gpu_shared_mib=unknown")):
            broken = [line.replace(before, after) if "phase=chat" in line else line for line in lines]
            self.assertEqual(field70.evaluate(broken)["verdict"], "incomplete")
        for cut in range(len(lines)):
            self.assertNotEqual(field70.evaluate(lines[:cut])["verdict"], "pass")

    def test_short_residency_dip_below_weight_floor(self):
        floor = 51_000_000_000 // (1 << 20)
        marker = "min_gpu_dedicated_mib=65000"
        def dip(low):
            lines = [line.replace(marker, f"min_gpu_dedicated_mib={low}")
                     if "phase=idle" in line else line for line in self.lines]
            return field70.evaluate(lines)
        self.assertEqual(dip(floor)["verdict"], "pass")
        r = dip(floor-1)
        self.assertEqual(r["verdict"], "incomplete")
        self.assertIn("below_weight_footprint", r["reasons"])
        self.assertEqual(r["phases"]["idle"]["min_gpu_dedicated_mib"], floor-1)
        self.assertEqual(r["phases"]["idle"]["max_gpu_shared_mib"], 480)
        self.assertEqual(dip(65001)["verdict"], "fail")
        self.assertEqual(dip("unknown")["verdict"], "incomplete")

    def test_window_keeps_dips_below_log_threshold_and_resets(self):
        log = []
        w = memory_watch._Watch(SimpleNamespace(pid=112), log.append, strict=True)
        for t, value in enumerate((65000, 64800, 65000, 65100)):
            w.record("chat" if t < 3 else "idle", (9200, 10000, 50, 20, value, 100), t)
        w.flush_window()
        windows = [l for l in log if "event=memory_window" in l]
        self.assertEqual(len(windows), 2)
        self.assertIn("min_gpu_dedicated_mib=64800", windows[0])
        self.assertIn("min_gpu_dedicated_mib=65100", windows[1])

    def test_blocked_plan_and_runtime_reason_are_actionable(self):
        stop = field70.evaluate(["event=strict_vram phase=nano_plan result=deny bytes=100 "
                                 "usable=99 local_free=123 host_free=55 reason=secret id=1234"])
        self.assertEqual(stop["stop_details"], dict(event="strict_vram", phase="nano_plan", result="deny",
                                                    bytes=100, usable=99, local_free=123, host_free=55))
        guard = field70.evaluate(self.lines + ["event=memory_stop phase=idle reason=shared"])
        self.assertEqual(guard["stop_details"]["reason"], "shared")
        self.assertEqual(guard["verdict"], "fail")
        denied = self.change("result=allow", "result=deny")
        self.assertEqual(denied["planned_mtp_bytes"], 1_000_000_000)

    def test_missing_evidence(self):
        for before, after in [
            ("draft_proposed=20", "draft_proposed=0"), ("draft_rounds=6", ""),
            ("finish=stop", "finish=length"), ("outcome=completed", ""),
            ("gpu_pairs=60", "gpu_pairs=59"), ("166001", "161000"),
            ("116010", "118011"), ("146010", "143900"),
        ]:
            with self.subTest(after=after):
                self.assertEqual(self.change(before, after)["verdict"], "incomplete")
        self.assertEqual(self.change("116010", "118010")["verdict"], "pass")
        self.assertEqual(field70.evaluate([])["verdict"], "incomplete")
        self.assertEqual(field70.evaluate(self.lines, context=16384)["verdict"], "fail")
        self.assertEqual(field70.evaluate(self.lines, idle_seconds=66)["verdict"], "incomplete")


if __name__ == "__main__":
    unittest.main()
