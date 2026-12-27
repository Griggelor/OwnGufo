"""G80R2. Synthetic headers only. Never load a model or query a GPU."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import budget67
import gufo_model as g
import probe70
import test_flash72 as fx
from test_flash70 import shard
from vision_fixture import write_projector

MIB = 1 << 20


class Offline(unittest.TestCase):
    def setUp(self):
        self.f = fx.Inventory()
        self.f.setUp()
        self.meta, self.tensors = fx.target()
        self.f.install_target(self.meta, self.tensors)

    def mtp(self):
        p = self.f.parts
        self.f.parts = g.Components(p.model, p.draft, p.mmproj, p.profile, "mtp")
        meta, weights = fx.target(True)
        self.f.files[p.draft] = fx.directory(meta, weights)
        return meta, weights

    def test_retained_target_excludes_deferred_sources(self):
        before = self.f.plan()
        # Independent heap totals for the HC head, 36 linear and 12 attention layers.
        self.assertEqual(before["device_target_dense_heap_bytes"],
                         8433664 + 36*91280256 + 12*84683776)
        self.assertEqual(before["device_target_conversion_source_heap_bytes"], 351645696)
        self.assertEqual(before["device_full_context_subset_bytes"], 87674420992)
        self.tensors["blk.0.ssm_out.weight"] = (30, 6144, 2560)
        self.f.install_target(self.meta, self.tensors)
        after = self.f.plan()
        self.assertEqual(after["device_target_c12_heap_bytes"], 24*MIB)
        # 32 MiB retained BF16 + 24 MiB side buffer instead of 16 MiB Q8.
        for key in ("device_target_dense_heap_bytes", "device_full_context_subset_bytes"):
            self.assertEqual(after[key] - before[key], 40*MIB)

    def test_mtp_block_excludes_combined_scratch_and_conversion(self):
        meta, weights = self.mtp()
        before = self.f.plan()
        self.assertEqual(before["device_mtp_expert_heap_bytes"], (452+452+602)*MIB)
        self.assertEqual(before["device_mtp_dense_heap_bytes"], 109954048)
        self.assertEqual(before["device_mtp_conversion_source_heap_bytes"], 6386688)
        self.assertEqual(before["device_mtp_combined_temporary_heap_bytes"], 14*MIB)
        for part in ("gate", "up", "down"):
            k = "blk.48.ffn_" + part + "_exps.weight"
            weights[k] = (8, *weights[k][1:])
        self.f.files[self.f.parts.draft] = fx.directory(meta, weights)
        after = self.f.plan()
        self.assertEqual(after["device_mtp_expert_heap_bytes"], 3*852*MIB)
        for key in ("device_persistent_subset_bytes", "device_full_context_subset_bytes"):
            self.assertEqual(after[key]-before[key], 1050*MIB)
        self.assertNotIn("device_dflash2_state_shape_bytes", after)
        del weights["blk.48.nextn.eh_proj.weight"]
        self.f.files[self.f.parts.draft] = fx.directory(meta, weights)
        bad = self.f.plan()
        self.assertFalse(bad["inventory_complete"])
        self.assertTrue(all(x["status"] == "unknown" for x in budget67.flash_scenarios(bad, "mtp")))

    def test_reject_heterogeneous_gdn_stack(self):
        del self.tensors["blk.0.ssm_beta_alpha.weight"]
        self.tensors["blk.0.ssm_beta.weight"] = (8, 2560, 48)
        self.tensors["blk.0.ssm_alpha.weight"] = (30, 2560, 48)
        self.f.install_target(self.meta, self.tensors)
        bad = self.f.plan()
        self.assertFalse(bad["inventory_complete"])
        self.assertNotIn("device_full_context_subset_bytes", bad)
        self.tensors["blk.0.ssm_alpha.weight"] = (8, 2560, 48)
        self.f.install_target(self.meta, self.tensors)
        self.assertTrue(self.f.plan()["inventory_complete"])

    def test_capacity_sensitivity_and_boundaries(self):
        for mode in ("dflash2", "mtp"):
            if mode == "mtp":
                self.mtp()
            fields = self.f.plan()
            rows = budget67.flash_scenarios(fields, mode)
            self.assertEqual([x["context"] for x in rows], [8192,65536,131072,262000,262144])
            key = "device_full_context_subset_bytes"
            self.assertEqual(rows[2][key], fields[key])
            self.assertEqual(rows[2][key]-rows[0][key], 13*(2048+64)*(131072-8192))
            self.assertEqual(len({x["device_persistent_subset_bytes"] for x in rows}), 1)
            self.assertIsNone(fields["gpu_est_bytes"])
            self.assertEqual(fields["plan_complete"], 0)
            full = fields[key]
            grown = full + 131072*(2560*4+12) + 64
            for limit, status in ((full-1, "over_reference"), (full, "over_with_vision_growth"),
                                  (grown-1, "over_with_vision_growth"), (grown, "partial_only")):
                adjusted = dict(fields, reference_device_after_reserve_bytes=limit)
                row = budget67.flash_scenarios(adjusted, mode)[2]
                self.assertEqual(row["status"], status)
                self.assertEqual(row["reference_vision_subset_excess_bytes"], grown-limit)
            short = budget67.flash_scenarios(dict(fields, target_context_length=131072), mode)
            self.assertEqual(short[3]["status"], "outside_metadata")
            self.assertNotIn(key, short[3])
            for mismatch in ("invalid", "mtp" if mode == "dflash2" else "dflash2"):
                with self.assertRaises(ValueError):
                    budget67.flash_scenarios(fields, mismatch)
            with self.assertRaises(ValueError):
                budget67.flash_scenarios(dict(fields, plan_complete=1), mode)

    def test_component_discovery_and_mutation(self):
        # Use real paths, resolver and stat checks with logical payloads for both inventories.
        fields = {"dflash2": self.f.plan()}
        self.mtp()
        fields["mtp"] = self.f.plan()
        p = g.PROFILES[1]
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(probe70, "child", side_effect=AssertionError), \
                patch.object(budget67, "_snapshot", side_effect=AssertionError), \
                patch.object(budget67, "offline_fields") as inspect:
            root = Path(tmp)
            for i in range(4):
                (root / p.first.replace("00001", f"{i+1:05d}")).write_bytes(shard(i)[0])
            first = root / p.first
            draft, mtp = root / p.dflash, root / p.mtp
            draft.write_bytes(b"GGUF")
            write_projector(root / g.MMPROJ, nano=False)
            inspect.side_effect = lambda parts, n: fields[parts.mode].copy()
            self.assertEqual(probe70.flash_plan(first)["optional_mtp"], "absent")
            mtp.write_bytes(b"GGUF")
            data = probe70.flash_plan(first)
            self.assertEqual(data["optional_mtp"], "included")
            self.assertFalse(data["launch_allowed"])
            self.assertTrue(data["flash_hold"])
            self.assertNotIn(p.first, json.dumps(data))
            for mode in ("dflash2", "mtp"):
                self.assertEqual(data["context_scenarios"][mode], budget67.flash_scenarios(fields[mode], mode))
            extra = root / "MTP" / p.mtp
            extra.parent.mkdir()
            extra.write_bytes(b"GGUF")
            self.assertEqual(probe70.flash_plan(first)["optional_mtp"], "unverified")
            extra.unlink()
            mtp.write_bytes(b"bad")
            self.assertEqual(probe70.flash_plan(first)["optional_mtp"], "unverified")
            mtp.write_bytes(b"GGUF")

            def change(parts, n):
                parts.draft.write_bytes(b"GGUFchanged")
                return fields[parts.mode].copy()
            inspect.side_effect = change
            with self.assertRaisesRegex(probe70.Stop, "flash_files_changed"):
                probe70.flash_plan(first)
            draft.unlink()
            inspect.side_effect = lambda parts, n: fields[parts.mode].copy()
            report = probe70.flash_plan(first)
            self.assertEqual(report["optional_mtp"], "primary")
            self.assertEqual(list(report["context_scenarios"]), ["mtp"])
            self.assertFalse(report["launch_allowed"])
