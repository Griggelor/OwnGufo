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


def run71():
    lines = []
    gate = ("event=strict_vram phase={} result=allow bytes={} hip_free=80000000000 "
            "hip_dedicated_free=70000000000 local_free=68000000000 usable=67500000000 host_free=16000000000")
    for line in run_log():
        if "event=engine_capabilities" in line:
            line += " capacity_check=1 hip_runtime_verified=1"
        if "event=nano_plan" in line:
            line = line.replace("staging_bytes=1000000 total_bytes=51001000078",
                                "staging_bytes=1073741828 total_bytes=52073741906")
            lines.append(gate.format("nano_plan", 52073741906))
        if "event=nano_upload" in line:
            lines.append(gate.format("capacity_plan", 52574741824))
            lines.append("event=capacity_plan profile=nano result=allow weight_bytes=51000000000 "
                         "buffer_bytes=500000000 state_bytes=0 growth_bytes=1000000 host_bytes=0 "
                         "error_bytes=1073741824 gpu_bytes=52574741824")
        if "event=engine_contract" in line:
            lines.append("[INFO] [loader] event=load_completed kind=text elapsed_ms=9281 "
                         "monotonic_us=12345678 model=gufo-nano sessions=1 context_tokens=8192 speculative=mtp draft_limit=3 gpu_device_used_mib=61000 "
                         "gpu_device_total_mib=99000 state_reserved_mib=1600 state_mapped_mib=20 "
                         "state_pooled_mib=10 state_outstanding_mib=1580")
            lines.append("G71 event=slot_contract speculative=1")
        if "event=chat_forward" in line:
            lines.append("G71 input_tokens=42 context=8192 count_ms=1.2")
        if "event=completed" in line:
            line = ("[INFO] [http] request=secret event=completed method=POST path=/v1/chat/completions "
                    "status=200 duration_ms=391.6 outcome=completed prompt_tokens=42 prefill_tokens=42 "
                    "generated_tokens=14 finish=stop cache=miss cached_tokens=0 cache_restore_ms=0.0 "
                    "queue_depth=0 resident_at_admission=0 queue_ms=0.5 shared_prefix_wait_ms=0.0 "
                    "ttft_ms=135.2 prefill_tps=502.3 decode_tps=55.5 batch_width=1 plan=serial-c1 "
                    "draft_accepted=8 draft_proposed=20 draft_rounds=6 acceptance_pct=40.0")
        lines.append(line.replace("G70", "G71").replace("cb2674bb", "3eeeacf6"))
    return lines


def run72():
    lines = []
    for line in run71():
        if "event=capacity_plan" in line:
            line += " later_bytes=0"
        if "event=completed" in line:
            lines.append("event=nano_mtp source=top")
        lines.append(line.replace("G71", "G72").replace("3eeeacf6", "9f626137").replace(
            "temperature=1@props", "temperature=0@request enable_thinking=0 reasoning_budget_tokens=0@request"))
    return lines


def run73():
    return [s.replace("G72", "G73").replace("9f626137", "4da5cd87") for s in run72()]

def run79():
    lines = []
    for line in run73():
        if "event=engine_contract" in line:
            lines.append("G79 event=hip_module status=verified sha256=" + "a"*64)
        if "event=nano_prefill " in line:
            line += " identity_rows=0"
        lines.append(line.replace("G73", "G79"))
    return lines



class Field71(unittest.TestCase):
    def test_optional_cache_refusal_is_distinct_from_failed_model_load(self):
        limits = ["event=backing_limited reason=commit_reserve segment_bytes=123 path=PRIVATE",
                  "event=backing_limited reason=PRIVATE"]
        report = field70.evaluate(run71() + limits)
        self.assertEqual(report["verdict"], "pass")
        self.assertEqual(report["cache_limits"], {"commit_reserve": 1})
        self.assertNotIn("PRIVATE", json.dumps(report))
        denied = field70.evaluate(run71() + ["event=strict_vram phase=pin_direct result=deny reason=host"])
        self.assertEqual(denied["verdict"], "fail")
        self.assertEqual(denied["stop_details"]["phase"], "pin_direct")

    @classmethod
    def setUpClass(cls):
        cls.lines = run71()

    def test_compare_run_needs_an_uncached_native_result(self):
        count = "event=completed method=POST path=/v1/chat/completions/input_tokens status=200 outcome=completed"
        lines = []
        for line in self.lines:
            if "event=memory_plan" in line:
                line += " checkpoint_bytes=off"
            if "event=load_completed" in line:
                line += " disk_cache=off"
            if "event=adapter_input" in line:
                lines += ["G71 event=adapter_input unix_ms=100260 route=v1_chat_completions_input_tokens", count]
            if "event=chat_options" in line:
                line = "G71 event=chat_options temperature=0@request enable_thinking=0 reasoning_budget_tokens=0@request"
            if "input_tokens=42" in line:
                lines.append(count)
            lines.append(line.replace("tokens=42", "tokens=6001").replace("generated_tokens=14 ", "generated_tokens=140 "))
        self.assertEqual(field70.evaluate(lines, calibration=1)["verdict"], "pass")
        self.assertNotEqual(field70.evaluate(lines)["verdict"], "pass")
        for before, after in (("cache=miss", "cache=memory"), ("cache=miss", "cache=disk"),
                              ("cache=miss", ""), ("cached_tokens=0", "cached_tokens=1"),
                              ("input_tokens=6001", "input_tokens=6000"), ("prefill_tokens=6001", "prefill_tokens=6000"),
                              ("prompt_tokens=6001", "prompt_tokens=6002"), ("generated_tokens=140", "generated_tokens=64"),
                              ("disk_cache=off", "disk_cache=enabled"), ("checkpoint_bytes=off", "checkpoint_bytes=auto"),
                              ("temperature=0@request", "temperature=1@props"), ("enable_thinking=0", "enable_thinking=1"),
                              ("reasoning_budget_tokens=0@request", "reasoning_budget_tokens=1@request"),
                              ("hip_runtime_verified=1", ""), ("capacity_check=1", "capacity_check=0"),
                              ("ttft_ms=135.2", ""), ("decode_tps=55.5", "decode_tps=0"), (count, "")):
            with self.subTest(before=before):
                altered = [line.replace(before, after) for line in lines]
                self.assertNotEqual(lines, altered)
                self.assertNotEqual(field70.evaluate(altered, calibration=1)["verdict"], "pass")
        long_run = [s.replace("context=8192", "context=131072").replace("context_tokens=8192", "context_tokens=131072")
                    for s in lines]
        self.assertEqual(field70.evaluate(long_run, context=131072, calibration=1)["verdict"], "pass")
        self.assertNotEqual(field70.evaluate(long_run, calibration=1)["verdict"], "pass")
        self.assertNotEqual(field70.evaluate(lines, context=131072, calibration=1)["verdict"], "pass")
        for marker in ("memory_plan", "engine=OwnGufo", "load_completed", "engine_contract", "input_tokens=6001"):
            for wrong in ("8192", "unknown"):
                broken = [s.replace("131072", wrong) if marker in s else s for s in long_run]
                self.assertNotEqual(broken, long_run)
                self.assertNotEqual(field70.evaluate(broken, context=131072, calibration=1)["verdict"], "pass")
        for counter in ("cached_tokens=0", "prompt_tokens=6001", "prefill_tokens=6001", "input_tokens=6001"):
            broken = [s.replace(counter, "") for s in long_run]
            self.assertNotEqual(field70.evaluate(broken, context=131072, calibration=1)["verdict"], "pass")
        self.assertNotEqual(field70.evaluate(lines, calibration=2)["verdict"], "pass")
        late = lines.copy()
        late.append(late.pop(next(i for i,s in enumerate(late) if "route=v1_chat_completions_input" in s)))
        self.assertIn("calibration_order", field70.evaluate(late, calibration=1)["reasons"])

    def test_upstream_metrics_and_privacy(self):
        r = field70.evaluate(self.lines)
        self.assertEqual(r["verdict"], "pass", r)
        self.assertEqual(r["capacity_plan"]["gpu_bytes"], 52_574_741_824)
        self.assertEqual(r["capacity_gate"]["usable"], 67_500_000_000)
        self.assertEqual(r["upload_gate"]["host_free"], 16_000_000_000)
        self.assertEqual(r["load"]["elapsed_ms"], 9281)
        self.assertEqual(r["load"]["speculative"], "mtp")
        self.assertEqual(r["load"]["state_outstanding_mib"], 1580)
        self.assertNotIn("model_need", r)  # ReadProcessGttBytes returns 0 on Windows.
        row, = r["requests"]
        self.assertEqual((row["prefill_tokens"],row["input_tokens"],row["draft_accepted"]), (42,42,8))
        self.assertEqual((row["ttft_ms"],row["count_ms"],row["duration_ms"]), (135.2,1.2,391.6))
        for private in ("secret", "pid", "sha256", "unix_ms", "monotonic_us"):
            self.assertNotIn(private, json.dumps(r, allow_nan=False))

    def test_capacity_and_load_fail_closed(self):
        for before, after in (("3eeeacf6","cb2674bb"), ("profile=nano","profile=other"),
                              ("capacity_plan","absent"), ("load_completed","absent"),
                              ("weight_bytes=51000000000","weight_bytes=50999999999"),
                              ("buffer_bytes=500000000","buffer_bytes=0"),
                              ("phase=capacity_plan", "phase=other"),
                              ("allow bytes=52574741824", "allow bytes=52574741823"),
                              ("usable=67500000000", "usable=56869709119"),
                              ("host_free=16000000000", "host_free=8589934591"),
                              ("error_bytes=1073741824","error_bytes=0"),
                              ("gpu_bytes=52574741824","gpu_bytes=52574741823"),
                              ("host_bytes=0","host_bytes=-1"), ("host_bytes=0","host_bytes=18446744073709551615"),
                              ("1073741828", "1073741824"), ("draft_rounds=6", "draft_rounds=21"), ("state_bytes=0","state_bytes=unknown"),
                              ("speculative=mtp","speculative=off"), ("slot_contract","absent"), ("draft_limit=3","draft_limit=0"), ("draft_accepted=8","draft_accepted=21"),
                              ("draft_proposed=20","draft_proposed=0"), ("draft_rounds=6","draft_rounds=0"),
                              ("draft_accepted=8", ""), ("finish=stop","finish=cancelled")):
            with self.subTest(before=before):
                lines = [line.replace(before,after) for line in self.lines]
                self.assertNotEqual(lines, self.lines)
                self.assertNotEqual(field70.evaluate(lines)["verdict"], "pass")
        i = next(i for i,s in enumerate(self.lines) if "event=capacity_plan " in s)
        for j in (i-1,i+1):
            lines = list(self.lines)
            lines.insert(j, lines.pop(i))
            self.assertEqual(field70.evaluate(lines)["verdict"], "fail")
        for marker in ("capacity_plan", "load_completed"):
            extra = next(s for s in self.lines if "event="+marker in s)
            self.assertEqual(field70.evaluate(self.lines+[extra])["verdict"], "fail")

    def test_strict_gate_boundaries_and_host_refusal(self):
        for available, result in ((56_869_709_120, "pass"), (56_869_709_119, "fail")):
            lines = [line.replace("usable=67500000000", "usable="+str(available)) for line in self.lines]
            self.assertEqual(field70.evaluate(lines)["verdict"], result)
        stop = field70.evaluate(["event=strict_vram phase=pin_host result=deny reason=host "
                                 "bytes=9000000 host_free=8589934592"])
        self.assertEqual(stop["stop_details"]["phase"], "pin_host")
        self.assertEqual(stop["stop_details"]["reason"], "host")

    def test_capacity_denial_reason_is_bounded(self):
        for reason in ("device", "invalid_plan", "secret"):
            r = field70.evaluate(["event=capacity_plan profile=nano result=deny reason="+reason])
            self.assertEqual(r["verdict"], "fail")
            self.assertEqual(r["stop_details"].get("reason"), None if reason == "secret" else reason)

    def test_optional_linux_measurement(self):
        marker = ("event=model_need kind=text announced_mib=51000 held_mib=50700 difference_mib=-300 "
                  "weights_mib=49000 managed_mib=0 buffers_mib=1500 state_mib=500 host_mib=300 "
                  "growth_mib=800 flexible_mib=150 error_mib=1024 note=secret")
        report = field70.evaluate(self.lines+[marker])
        self.assertEqual(report["model_need"]["difference_mib"], -300)
        self.assertNotIn("secret", json.dumps(report))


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


def run80():
    return [s.replace("G79", "G80") for s in run79()]


def run81():
    return [s.replace("G80", "G81") for s in run80()]


def with_budget82(lines, requested=2048, selected=2048, actual=None):
    """Emit the complete startup contract with independent cache configuration."""
    cap = selected << 20
    admission = max(1 << 30, cap)
    if actual is None:
        actual = cap
    reason = "too_small" if 0 < requested < 44 else "pressure" if selected < requested else "requested"
    result = []
    for line in lines:
        line = line.replace("G81", "G82")
        if "event=memory_plan " in line:
            plan = line + " checkpoint_bytes=" + (str(cap) if cap else "off")
            result.append(f"G82 event=nano_budget82 requested_mib={requested} selected_mib={selected} "
                          f"floor_mib=8192 startup_mib=512 working_mib=3072 reason={reason}")
            continue
        if "event=memory_preflight " in line:
            result.append(line)
            line = plan
        if "event=strict_vram phase=capacity_plan" in line:
            result.append(f"event=nano_host82 checkpoint_bytes={cap} admission_bytes={admission} "
                          f"host_bytes={admission}")
        if "event=load_completed " in line:
            if cap:
                result.append(f"event=nano_cache82 budget_bytes={actual} margin_mib=512")
            mode = "on" if cap else "off"
            result.append("[INFO] [cache] schema=component-cache-v1 event=configured sessions=1 snapshot_entries=128 "
                          f"capacity_bytes={actual} staging_capacity_bytes=0 disk_capacity_bytes=0 "
                          f"ram_cache={mode} disk_backing_bytes=0")
        result.append(line)
    return result


def run82(**options):
    return with_budget82(run81(), **options)


def run83(*args, **kwargs):
    return [s.replace("G82", "G83") for s in run82(*args, **kwargs)]


def run84(*args, **kwargs):
    return [s.replace("G83", "G84").replace(" stage=checked", " reads84=0 selective84=0 retained84=0 stage=checked")
            for s in run83(*args, **kwargs)]


def run85(*args, **kwargs):
    return [s.replace("G84", "G85") for s in run84(*args, **kwargs)]


def run86(*args, **kwargs):
    return [s.replace("G85", "G86") for s in run85(*args, **kwargs)]


def run87(*args, **kwargs):
    return [s.replace("G86", "G87") for s in run86(*args, **kwargs)]


def run88(*args, **kwargs):
    return [s.replace("G87", "G88") for s in run87(*args, **kwargs)]
