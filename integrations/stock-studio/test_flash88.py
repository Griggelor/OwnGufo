"""R03. Header-only Flash rollback scenarios, with synthetic GGUF directories."""
import unittest

import budget67
import gufo_model
import test_flash72 as fixtures


# G88 Executor::RollbackBytes, EnsureRollback and hip::DeviceHeapBytes
# independently exercised by lab98/prefill/host.py. One allocation per row.
COSTS = {1: (118038528, 119537664), 3: (130010112, 132120576), 7: (153953280, 157286400)}


class Rollback(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.Inventory()
        self.fixture.setUp()
        self.meta, self.tensors = fixtures.target()
        self.fixture.install_target(self.meta, self.tensors)

    def reports(self):
        yield "dflash2", self.fixture.plan()
        p = self.fixture.parts
        self.fixture.parts = gufo_model.Components(p.model, p.draft, p.mmproj, p.profile, "mtp")
        self.fixture.files[p.draft] = fixtures.directory(*fixtures.target(True))
        yield "mtp", self.fixture.plan()

    def test_separate_requests_and_per_row_rounding(self):
        for mode, fields in self.reports():
            self.assertEqual((fields["offline_only"], fields["plan_complete"]), (1, 0))
            self.assertIsNone(fields["gpu_est_bytes"])
            self.assertIsNone(fields["device_prefill_peak_bytes"])
            self.assertEqual(fields["device_target_kv_shape_bytes"], 3221225472)
            self.assertEqual(fields.get("device_dflash2_state_shape_bytes"),
                             64557056 if mode == "dflash2" else None)
            for row in [fields, *budget67.flash_scenarios(fields, mode)]:
                base = row["device_ready_subset_bytes"] + row["device_capacity_state_subset_bytes"]
                self.assertEqual(row["device_prefill_subset_bytes"], base)
                for depth, (request, heap) in COSTS.items():
                    self.assertEqual(row[f"device_rollback_{depth}_request_bytes"], request)
                    self.assertEqual(row[f"device_rollback_{depth}_heap_if_dedicated_bytes"], heap)
                    for suffix, growth in (("", 0), ("_vision", row["device_vision_growth_shape_bytes"])):
                        key = f"device_if_rollback_{depth}{suffix}"
                        self.assertEqual(row[key + "_subset_bytes"], base + growth + heap)
                self.assertFalse(any("rollback_0" in k or "rollback_8" in k for k in row))

    def test_thresholds_leave_phase_status_unchanged(self):
        for mode, fields in self.reports():
            for depth, (_, heap) in COSTS.items():
                for suffix in ("", "_vision"):
                    key = f"device_if_rollback_{depth}{suffix}"
                    cap = fields[f"device_prefill{suffix}_subset_bytes"] + heap
                    for delta in (-1, 0, 1):
                        adjusted = dict(fields, reference_device_after_reserve_bytes=cap + delta)
                        row = budget67.flash_scenarios(adjusted, mode)[2]
                        self.assertEqual(row["reference_" + key + "_excess_bytes"], max(0, -delta))
                        self.assertEqual(row["phase_status"],
                                         "partial_only" if suffix else "over_with_vision_growth")
            for bad in (dict(offline_only=0), dict(plan_complete=1)):
                with self.assertRaises(ValueError):
                    budget67.flash_scenarios(dict(fields, **bad), mode)

    def test_guard_draft_geometry_range_and_coverage(self):
        for context in (1, 2, 3, 4, 7, 8, 262145):
            fields = self.fixture.plan(context)
            for depth in COSTS:
                self.assertEqual(f"device_rollback_{depth}_request_bytes" in fields,
                                 depth < context <= 262144)
        for key in ("ssm.conv_kernel", "ssm.time_step_rank", "ssm.state_size", "ssm.group_count",
                    "hyper_connection.count", "full_attention_interval", "ple.conv_kernel",
                    "ple.layers", "ple.ngram_size", "embedding_length"):
            meta = self.meta.copy()
            del meta["qwen4exp." + key]
            self.fixture.install_target(meta, self.tensors)
            self.assertNoRollback(self.fixture.plan())
        self.fixture.install_target(self.meta, self.tensors)
        self.fixture.files[self.fixture.parts.draft] = (b"GGUF", 4)
        self.assertNoRollback(self.fixture.plan())

    def assertNoRollback(self, fields):
        self.assertEqual(fields["inventory_complete"], 0)
        for row in [fields, *budget67.flash_scenarios(fields, "dflash2")]:
            self.assertFalse(any("rollback" in key for key in row))


if __name__ == "__main__":
    unittest.main()
