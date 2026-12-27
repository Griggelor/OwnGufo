"""Flash Next GGUF. Virtual directories reject every attempted payload read."""
import unittest

import budget67
import gufo_model
import test_flash72 as fx

MIB = 1 << 20


class Phases(unittest.TestCase):
    def setUp(self):
        self.f = fx.Inventory()
        self.f.setUp()
        self.meta, self.tensors = fx.target()
        self.f.install_target(self.meta, self.tensors)

    def mtp(self):
        p = self.f.parts
        self.f.parts = gufo_model.Components(p.model, p.draft, p.mmproj, p.profile, "mtp")
        meta, weights = fx.target(True)
        self.f.files[p.draft] = fx.directory(meta, weights)
        return meta, weights

    def test_conversion_before_executor_and_vision(self):
        d = self.f.plan()
        self.assertEqual(d["device_conversion_subset_bytes"],
                         (1506*48 + 646)*MIB + 4310728192 + 351645696
                         + d["device_ple_weights_heap_if_dedicated_bytes"])
        self.assertNotIn("device_mtp_split_subset_bytes", d)
        meta, weights = self.mtp()
        m = self.f.plan()
        self.assertEqual(m["device_conversion_subset_bytes"] - d["device_conversion_subset_bytes"],
                         1506*MIB + 109954048 + 6386688)
        # Both separate halves plus the source, without the following HC head.
        self.assertEqual(m["device_mtp_split_subset_bytes"] - m["device_conversion_subset_bytes"],
                         14*MIB - 8433664)
        weights["blk.48.nextn.hc_head_up.weight"] = (0,320,10240)
        self.f.files[self.f.parts.draft] = fx.directory(meta, weights)
        changed = self.f.plan()
        self.assertEqual(changed["device_mtp_split_subset_bytes"], m["device_mtp_split_subset_bytes"])
        self.assertGreater(changed["device_conversion_subset_bytes"], m["device_conversion_subset_bytes"])

    def test_workspace_and_vision(self):
        f = self.f.plan()
        self.assertEqual(f["device_dflash2_workspace_request_bytes"], 87029760)
        self.assertEqual(f["device_workspace_subset_bytes"], 1376441344 + 87029760)
        self.assertEqual(f["device_vision_upload_subset_bytes"],
                         f["device_ready_subset_bytes"] + 4608*4608*2)
        self.assertEqual(f["device_prefill_subset_bytes"],
                         f["device_ready_subset_bytes"] + f["device_capacity_state_subset_bytes"])
        # Sparse mask uses native context even with a smaller session.
        self.assertEqual(self.f.plan(8192)["device_workspace_subset_bytes"], f["device_workspace_subset_bytes"])
        self.meta["qwen4exp.context_length"] = 262145
        self.f.install_target(self.meta, self.tensors)
        self.assertEqual(self.f.plan()["device_workspace_subset_bytes"], f["device_workspace_subset_bytes"])
        # Only once attention exceeds linear scratch does the shared stage grow.
        self.meta["qwen4exp.context_length"] = 2097152
        self.f.install_target(self.meta, self.tensors)
        f = self.f.plan()
        self.meta["qwen4exp.context_length"] += 1
        self.f.install_target(self.meta, self.tensors)
        self.assertEqual(self.f.plan()["device_workspace_subset_bytes"] - f["device_workspace_subset_bytes"], 4224*4)

    def test_host_phase_separation_and_alternative_paths(self):
        d = self.f.plan()
        self.assertEqual(d["host_vision_upload_subset_bytes"] - d["host_ready_disk_subset_bytes"],
                         16*MIB + 769*1152*4)
        self.assertEqual(d["host_promotion_subset_bytes"] - d["host_ready_disk_subset_bytes"], 27000000000)
        for placement in ("disk", "resident"):
            self.assertEqual(d[f"host_prefill_{placement}_subset_bytes"] - d[f"host_ready_{placement}_subset_bytes"],
                             4224*(10240+4) + 4096)
        self.assertEqual(d["reference_host_promotion_excess_bytes"],
                         d["host_promotion_subset_bytes"] - (24 << 30))
        self.assertIsNone(d["host_idle_peak_bytes"])
        self.assertIsNone(d["device_load_peak_bytes"])
        self.assertFalse(d["plan_complete"])
        self.tensors["per_layer_token_embd.weight"] = (20,160,1 << 32)
        self.f.install_target(self.meta, self.tensors)
        bad = self.f.plan()
        self.assertIn("host_ready_disk_subset_bytes", bad)
        self.assertNotIn("host_promotion_subset_bytes", bad)
        self.assertNotIn("host_prefill_resident_subset_bytes", bad)

    def test_repack_lifetimes_and_draft_head(self):
        base = self.f.plan()["host_weight_upload_subset_bytes"]
        self.tensors["output.weight"] = (14,2560,248320)
        self.f.install_target(self.meta, self.tensors)
        self.assertEqual(self.f.plan()["host_weight_upload_subset_bytes"], base)
        metadata, draft = self.mtp()
        self.assertEqual(self.f.plan()["host_weight_upload_subset_bytes"], base + 248320*2720)
        self.tensors["token_embd.weight"] = (20,2560,248320)
        self.f.install_target(self.meta, self.tensors)
        self.assertEqual(self.f.plan()["host_weight_upload_subset_bytes"], base + 248320*2720)
        draft["blk.48.ffn_gate_exps.weight"] = (30,2560,640,512)
        self.f.files[self.f.parts.draft] = fx.directory(metadata, draft)
        self.assertEqual(self.f.plan()["host_weight_upload_subset_bytes"], base + 850*MIB)

    def test_reference_edges_and_missing_components(self):
        for mode in ("dflash2", "mtp"):
            if mode == "mtp":
                self.mtp()
            f = self.f.plan()
            if mode == "mtp":
                self.assertNotIn("device_dflash2_workspace_request_bytes", f)
            full, image = f["device_prefill_subset_bytes"], f["device_prefill_vision_subset_bytes"]
            for cap, expected in ((full-1, "over_reference"), (full, "over_with_vision_growth"),
                                  (image-1, "over_with_vision_growth"), (image, "partial_only")):
                adjusted = dict(f, reference_device_after_reserve_bytes=cap)
                self.assertEqual(budget67.flash_scenarios(adjusted, mode)[2]["phase_status"], expected)
            for phase in ("device_prefill", "device_conversion", "host_promotion"):
                limit = "reference_" + phase.split("_")[0] + "_after_reserve_bytes"
                for delta in (-1, 0, 1):
                    changed = dict(f, **{limit:f[phase+"_subset_bytes"] + delta})
                    result = budget67.flash_scenarios(changed, mode)[2]
                    self.assertEqual(result["reference_"+phase+"_excess_bytes"], max(0, -delta))
            self.assertNotIn("device_workspace_subset_bytes", self.f.plan(262145))
        self.f.files[self.f.parts.mmproj] = (b"GGUF", 4)
        self.assertNotIn("device_prefill_subset_bytes", self.f.plan())
