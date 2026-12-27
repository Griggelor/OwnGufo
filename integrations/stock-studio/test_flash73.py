"""G73 Flash checks with header-only virtual GGUF files and no device probes."""
from unittest.mock import patch
import unittest

import budget67
import test_flash72 as fixtures

G = 1 << 30
M = 1 << 20


class Flash73(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.Inventory()
        self.fixture.setUp()

    def plan(self, *, kind=30, rows=300_000_000, context=131072):
        metadata, tensors = fixtures.target()
        tensors["blk.1.ple_value.weight"] = kind, 2560, 2560
        tensors["per_layer_token_embd.weight"] = 20, 160, rows
        self.fixture.install_target(metadata, tensors)
        with patch.object(budget67, "_gpu", side_effect=AssertionError):
            return self.fixture.plan(context)

    def test_saturated_shared_budget(self):
        # SharedFreeBytes caps the *additional* grant. Neither usage nor
        # cached bytes may be deducted a second time from host availability.
        base = dict(budget=96*G, usage=80*G, shared=16*G, cached=4*G, pinned=2*G, available=20*G)
        for changes, expected in (
            ({}, 10*G), (dict(usage=91*G), 5*G), (dict(available=8*G), 2560*M),
            (dict(shared=0), 14848*M), (dict(cached=14*G), 0), (dict(cached=15*G), 0),
            (dict(usage=97*G), 0), (dict(available=5632*M-1), 0), (dict(available=5632*M+1), 1),
            (dict(shared=None), None), (dict(usage=-1), None), (dict(pinned=True), None),
            (dict(cached=2**64-1), None), (dict(budget=2**64), None)):
            with self.subTest(changes=changes):
                self.assertEqual(budget67._shared_free_bytes(**dict(base, **changes)), expected)

    def test_no_flash_admission_from_scenarios(self):
        for report in (self.fixture.plan(), self.plan()):
            self.assertEqual(report["offline_only"], 1)
            self.assertEqual(report["plan_complete"], 0)
            self.assertEqual(report["flash_uses_expert_store"], 0)
            self.assertEqual(report["reference_shared_assumed_bytes"], 16*G)
            for held, left in ((0,16), (8,8), (16,0)):
                self.assertEqual(report[f"reference_stream_if_held_{held}gib_ceiling_bytes"], left*G)
            for name in ("stream_additional_bytes","stream_shared_bytes","stream_cache_held_bytes",
                         "stream_pinned_held_bytes","stream_host_available_bytes","stream_budget_bytes",
                         "stream_usage_bytes","ngram_resident","gpu_est_bytes","device_load_peak_bytes",
                         "device_weights_resident_bytes","host_prefill_peak_bytes"):
                self.assertIsNone(report[name], name)

    def test_promotion_overlap_and_alternatives(self):
        r = self.plan()
        # 160 IQ4_NL elements = 90 bytes per row, 2^20 cached rows.
        cache = 102*M
        gather_and_pinned = 4224 * 16 * (640+24+16+4) + 2*M
        self.assertEqual(r["host_ple_disk_subset_bytes"], cache + gather_and_pinned)
        self.assertEqual(r["host_ple_resident_subset_bytes"], 27_000_000_000 + gather_and_pinned)
        peak = 27_000_000_000 + cache + gather_and_pinned
        self.assertEqual(r["host_ple_promotion_subset_bytes"], peak)
        self.assertEqual(r["reference_ple_promotion_subset_excess_bytes"], peak - 24*G)
        self.assertEqual(r["host_ple_disk_with_prefetch_subset_bytes"], cache + gather_and_pinned + 4224*10240)
        # One more encoded row affects host promotion only, not device or
        # stream cache accounting. Promotion beyond uint32 is not an option.
        plus = self.plan(rows=300_000_001)
        self.assertEqual(plus["host_ple_promotion_subset_bytes"], peak + 90)
        self.assertEqual(plus["device_full_context_subset_bytes"], r["device_full_context_subset_bytes"])
        out_of_range = self.plan(rows=2**32)
        self.assertNotIn("host_ple_promotion_subset_bytes", out_of_range)
        self.assertNotIn("host_ple_resident_subset_bytes", out_of_range)

    def test_device_overlap_and_reencoding(self):
        r = self.plan()
        # BF16 matrices of 50 and 12.5 MiB plus tail round to 52 + 14 MiB.
        small = 3 * (40960+4096) + 163840 + 4096
        self.assertEqual(r["device_ple_weights_heap_if_dedicated_bytes"], 66*M + small)
        self.assertEqual(r["device_ple_history_scratch_bytes"], 360*1024)
        self.assertEqual(r["device_dflash2_feature_heap_bytes"], 252*M)
        self.assertEqual(r["device_subset_with_vision_growth_bytes"] - r["device_full_context_subset_bytes"],
                         131072 * 10252 + 64)
        self.assertEqual(r["device_full_context_subset_bytes"], 83363692800 + 4310728192)  # R2 adds the validated dense trunk.
        # A dense Q6_K value matrix is re-encoded to Q8_0 and rounds to 8 MiB.
        for kind in (8, 14):
            changed = self.plan(kind=kind)
            self.assertEqual(changed["device_full_context_subset_bytes"], r["device_full_context_subset_bytes"] - 6*M)
        invalid = self.plan(context=262145)
        self.assertNotIn("device_subset_with_vision_growth_bytes", invalid)
        self.assertNotIn("device_full_context_subset_bytes", invalid)


if __name__ == "__main__":
    unittest.main()
