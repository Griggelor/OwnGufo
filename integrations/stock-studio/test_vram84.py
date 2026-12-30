"""Offline Nano pool arithmetic. All inputs are synthetic field64 counters."""
from copy import deepcopy
import unittest
from unittest.mock import patch

import budget67

M = 1 << 20


def sample():
    plan = dict(context=131072, slots=1, draft="mtp", files_bytes=54000*M,
                weights_bytes=50000*M, draft_bytes=2000*M, vision_bytes=2000*M,
                gpu_est_bytes=77746*M, gpu_reserve_bytes=4096*M,
                kv_state_est_bytes=2560*M, workspace_est_bytes=16384*M, checkpoint_bytes=2048*M)
    ready = dict(samples=2, gpu_pairs=2, min_gpu_dedicated_mib=63000, max_gpu_dedicated_mib=63000,
                 min_ram_free_mib=8192, min_commit_free_mib=8192, max_gpu_shared_mib=4095)
    safety = [
        dict(event="memory_guard", ram_floor_mib=8192, commit_floor_mib=8192, shared_stop_mib=4096),
        dict(event="memory_preflight", result="pass", dedicated_free_bytes=96000*M,
             dxgi_local_free_bytes=113000*M, gpu_required_bytes=81842*M),
        dict(event="nano_plan", result="allow", trunk_bytes=50000*M, mtp_bytes=2000*M,
             other_bytes=2000*M, staging_bytes=1024*M, total_bytes=55024*M),
        dict(event="strict_vram", phase="capacity_plan", result="allow", hip_free=115000*M,
             hip_dedicated_free=98000*M, local_free=97000*M, usable=96500*M, bytes=62024*M),
        dict(event="capacity_plan", result="allow", profile="nano", gpu_bytes=62024*M,
             weight_bytes=54000*M, buffer_bytes=4000*M, state_bytes=3000*M, growth_bytes=0,
             later_bytes=0, error_bytes=1024*M),
        dict(event="nano_upload", allocator="device", stream=0, trunk_bytes=50000*M, mtp_bytes=2000*M),
        dict(event="load_completed", speculative="mtp", context_tokens=131072, sessions=1),
    ]
    return dict(chat_run_status="completed", actual_placement="resident", memory_plans=[plan],
                safety=safety, host82=dict(budget_consistent=True, prepared_host_bytes=1800*M,
                                           selected_bytes=2048*M, backing_limit_bytes=2048*M),
                memory_sampled=dict(ready=ready, chat=dict(ready, max_gpu_dedicated_mib=71999)))


def evaluate(r):
    return budget67.vram_checkpoint84(r)


class Vram84(unittest.TestCase):
    def test_domain_and_rounding(self):
        r = sample()
        old = deepcopy(r)
        with patch.object(budget67, "_snapshot", side_effect=AssertionError):
            a = evaluate(r)
        self.assertEqual(old, r)
        self.assertFalse(a["allocation_enabled"])
        self.assertEqual(a["reserve_bytes"], 9000*M)
        self.assertEqual(a["additional_pool_bytes"], 9254*M)
        self.assertEqual(a["full_mirrors"], 4)
        self.assertEqual(a["remaining_after_one_mirror_bytes"], 7206*M)
        r["safety"][3]["hip_free"] *= 2
        r["safety"][1]["dxgi_local_free_bytes"] *= 2
        r["memory_sampled"]["chat"]["max_gpu_shared_mib"] = 0
        self.assertEqual(evaluate(r), a)
        r["safety"][3]["usable"] = 90000*M
        self.assertEqual(evaluate(r)["additional_pool_bytes"], 3254*M)
        r["safety"][1]["dxgi_local_free_bytes"] = 89999*M
        self.assertEqual(evaluate(r)["additional_pool_bytes"], 3253*M)

    def test_mirror_boundary(self):
        r = sample()
        for delta, mirrors in ((-1, 0), (0, 1), (1, 1)):
            r["safety"][1]["dedicated_free_bytes"] = 88794*M + delta
            a = evaluate(r)
            self.assertEqual(a["full_mirrors"], mirrors)
            self.assertEqual(a["remaining_after_one_mirror_bytes"], 0 if mirrors else None)
        r["safety"][1]["dedicated_free_bytes"] = 81842*M
        self.assertEqual(evaluate(r)["additional_pool_bytes"], 0)

    def test_dynamic_pressure(self):
        r = sample()
        w = r["memory_sampled"]["chat"]
        for peak, reserve, charge in ((63000, 4096, 77746), (67095, 4096, 77746),
                                      (67096, 4097, 77746), (81000, 18001, 81001)):
            w["max_gpu_dedicated_mib"] = peak
            a = evaluate(r)
            self.assertEqual(a["reserve_bytes"], reserve*M)
            self.assertEqual(a["model_charge_bytes"], charge*M)
        r["safety"][4].update(growth_bytes=20000*M, gpu_bytes=82024*M)
        r["safety"][3]["bytes"] = 82024*M
        self.assertEqual(evaluate(r)["model_charge_bytes"], 82024*M)

    def test_no_host_pool(self):
        r = sample()
        r["host82"] = dict(budget_consistent=True, selected_bytes=0, backing_limit_bytes=0)
        r["memory_plans"][0]["checkpoint_bytes"] = "off"
        self.assertIsNone(evaluate(r)["full_mirrors"])

    def test_pressure_blocks(self):
        for key, value in (("min_ram_free_mib", 8191), ("min_commit_free_mib", 8191),
                           ("max_gpu_shared_mib", 4096)):
            r = sample()
            r["memory_sampled"]["ready"][key] = value
            self.assertEqual(evaluate(r)["status"], "blocked")
        r = sample()
        r["safety"].append(dict(event="memory_stop"))
        self.assertEqual(evaluate(r)["status"], "blocked")

    def test_missing_and_conflicting(self):
        self.assertIsNone(evaluate(dict(safety=[dict(event="qwen_plan")])))
        for key, value, idx in (("gpu_bytes", 0, 4), ("later_bytes", 1, 4),
                                ("hip_dedicated_free", 90000*M, 3), ("usable", 97001*M, 3),
                                ("hip_free", True, 3), ("total_bytes", 1, 2), ("sessions", 2, 6),
                                ("dedicated_free_bytes", -1, 1), ("dxgi_local_free_bytes", 2**64, 1),
                                ("stream", 0.0, 5), ("trunk_bytes", 1, 5)):
            r = sample()
            r["safety"][idx][key] = value
            self.assertEqual(evaluate(r)["status"], "unknown", key)
        for key in ("host82", "memory_plans", "memory_sampled"):
            r = sample()
            del r[key]
            self.assertNotIn("additional_pool_bytes", evaluate(r))
        r = sample()
        r["safety"].append(r["safety"][4])
        self.assertEqual(evaluate(r)["status"], "unknown")

    def test_counter_coverage(self):
        r = sample()
        r["memory_sampled"]["load"] = dict(r["memory_sampled"]["ready"], gpu_pairs=1)
        self.assertEqual(evaluate(r)["status"], "estimate")
        r["memory_sampled"]["chat"]["gpu_pairs"] = 1
        self.assertEqual(evaluate(r)["status"], "unknown")


if __name__ == "__main__":
    unittest.main()
