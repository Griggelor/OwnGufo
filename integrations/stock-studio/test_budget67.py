"""Synthetic file sizes and Windows snapshots, no GPU context or child."""
import ctypes as c
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import budget67 as b
from gufo_model import Components, PROFILES

MIB = 1048576


class Budget(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="private_test")
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.args = SimpleNamespace(cache_ram_mib=2048, cache_reserve_mib=8192,
                                    ctx_size=262144, strict_vram=True, memory_plan=False)
        self.nano = self.files(0)
        self.notes = []

    def files(self, index):
        profile = PROFILES[index]
        paths = [self.root / profile.first.replace("-00001-", f"-{i:05d}-")
                 for i in range(1, 5 if index == 1 else 3)]
        draft, vision = self.root / "private_draft", self.root / "private_vision"
        for i, path in enumerate([*paths, draft, vision], 1):
            path.write_bytes(b"GGUF" * i)
        return Components(paths[0], draft, vision, profile, "mtp" if not index else "dflash2")

    def test_counter_identity_and_invalid_samples(self):
        calls = []
        def bind(dll, name, *types):
            def invoke(*args):
                calls.append(name)
                if name == "PdhOpenQueryW":
                    args[2]._obj.value = 11
                if name == "PdhAddEnglishCounterW":
                    self.assertEqual(args[1], r"\GPU Adapter Memory(luid_0x00000000_0x0000f123_phys_0)\Dedicated Usage")
                    args[3]._obj.value = 22
                if name == "PdhGetFormattedCounterValue":
                    args[3]._obj.status, args[3]._obj.large = status, value
                    return error
                return 0
            return invoke
        with patch.object(c, "WinDLL", create=True), patch.object(b, "_bind", side_effect=bind):
            for error, status, value, expected in ((0, 0, 2**35, 2**35), (0, 1, 0, 0),
                                                   (0, 2, 1, None), (0, 0, -1, None),
                                                   (1, 0, 42, None)):
                calls.clear()
                self.assertEqual(b._usage(0, 0xf123), expected)
                self.assertEqual(calls[-1], "PdhCloseQuery")

    def test_file_size_increase_above_floor(self):
        # Exercise the branch above the FIELD65 floor without large file writes.
        sizes = [40000, 30000, 2048, 1024]
        with patch.object(Path, "stat", side_effect=[SimpleNamespace(st_size=n*MIB) for n in sizes]):
            data = b._estimate(self.nano, 262144)
        self.assertEqual(data["gpu_est_bytes"], (73072+4096+16384)*MIB)

    def test_components_and_context(self):
        def fields():
            line = b.plan67(self.args, self.nano)
            self.assertNotIn("private", line)
            return dict(row.split("=") for row in line.split())
        data = fields()
        self.assertEqual(data["weights_bytes"], "12")
        self.assertEqual(data["draft_bytes"], "12")
        self.assertEqual(data["vision_bytes"], "16")
        self.assertEqual(data["files_bytes"], "40")
        self.assertEqual(data["checkpoint_bytes"], str(2**31))
        self.args.ctx_size = 32768
        self.assertLess(int(fields()["kv_state_est_bytes"]), int(data["kv_state_est_bytes"]))
        self.nano.draft.unlink()
        with self.assertRaisesRegex(ValueError, "Cannot size"):
            fields()

    def test_flash_and_uncalibrated_qwen(self):
        self.args.allow_flash_next = True
        with patch.object(b, "_snapshot") as probe:
            for index in (1, 2, 3):
                parts = self.files(index)
                line = b.plan67(self.args, parts)
                self.assertIn("gpu_est_bytes=unknown", line)
                if index == 1:
                    self.assertIn("flash_hold=1", line)
                    self.assertIn("weights_bytes=40 ", line)
                    self.assertIn("target_kv_index_gib=", line)
                with self.assertRaisesRegex(ValueError, "unavailable"):
                    b.require67(self.args, parts, self.notes.append)
            probe.assert_not_called()

    def check(self, snapshot, failure=None):
        with patch.object(b, "_snapshot", return_value=snapshot):
            if failure:
                with self.assertRaisesRegex(ValueError, failure):
                    b.require67(self.args, self.nano, self.notes.append)
                self.assertIn("result=blocked", self.notes[-1])
            else:
                b.require67(self.args, self.nano, self.notes.append)
                self.assertIn("result=pass", self.notes[-1])

    def test_field_and_thresholds(self):
        self.check(((98304*MIB, 6656*MIB, 113465*MIB, 0), 17572*MIB, 20480*MIB))
        gpu = (77746+4096)*MIB
        host = 10240*MIB
        for delta in (-1, 0, 1):
            for i, key in enumerate(("dedicated", "dxgi_local", "ram", "commit")):
                values = [gpu, gpu, host, host]
                values[i] += delta
                d, local, ram, commit = values
                self.check(((d+10, 10, local+7, 7), ram, commit), key+"_low" if delta < 0 else None)
        self.args.cache_reserve_mib = 1
        self.check(((gpu, 0, gpu, 0), host-1, host), "ram_low")
        self.args.cache_reserve_mib = 8193
        self.check(((gpu, 0, gpu, 0), host, host), "ram_low")

    def test_context_limit_is_advisory_and_inverts_the_same_floor(self):
        sizes = [40000, 30000, 2048, 1024]
        want = 131072
        limit = (73072 + 16384 + 1024 + 4096)*MIB + 12288*want
        with patch.object(Path, "stat", side_effect=[SimpleNamespace(st_size=n*MIB) for n in sizes]*2):
            self.check(((limit,0,limit,0), 18000*MIB, 18000*MIB), "131072 positions")
            self.assertEqual(self.args.ctx_size, 262144)
            self.args.ctx_size = want
            self.check(((limit,0,limit,0), 18000*MIB, 18000*MIB))
            self.assertIn("gpu_est_context_limit=131072", self.notes[-1])

    def test_flash_shape_scenarios_do_not_change_admission(self):
        from test_flash70 import shard
        flash = self.files(1)
        for i, path in enumerate(b._splits(flash)):
            path.write_bytes(shard(i, kind=6)[0])
        base = b.offline_fields(flash, 131072)
        self.assertEqual(base["device_target_kv_shape_bytes"], 3072*MIB)
        self.assertEqual(base["device_target_pool_shape_bytes"], 96*MIB + 3072)
        self.assertEqual(base["device_spec_kv_pool_shape_bytes"], 264*MIB + 256)
        self.assertEqual(base["device_gdn_shape_bytes"], 117669888)
        self.assertEqual(base["device_ple_history_shape_bytes"], 360*1024)
        self.assertEqual(base["host_upload_slots_bytes"], 256*MIB + 65536)
        self.assertEqual(base["host_upload_pack_if_all_bytes"], 256*MIB)
        self.assertEqual(base["device_runtime_allowance_bytes"], 430*MIB)
        self.assertEqual(base["device_ple_copy_bytes"], 640*1024)
        self.assertEqual(base["host_ple_pinned_narrow_bytes"], 42240*1024)
        self.assertEqual(base["host_ple_pinned_wide_bytes"], 140*MIB)
        self.assertEqual(base["host_ple_prefetch_wide_bytes"], 140*MIB)
        self.assertEqual(base["device_scratch_narrow_floor_bytes"], 1160986624)
        self.assertEqual(base["device_scratch_wide_floor_bytes"], 3939926016)
        for n in (4223, 4224, 4225, 14335, 14336, 14337):
            plan = b.offline_fields(flash, n)
            self.assertEqual(plan["prefill_narrow_rows"], min(n, 4224))
            self.assertEqual(plan["prefill_wide_rows"], min(n, 14336))
            self.assertEqual(plan["device_ple_copy_bytes"], 655360)
            self.assertEqual(plan["device_target_pool_shape_bytes"],
                             3072 * (1 + n//4))
        mtp = Components(flash.model, flash.draft, flash.mmproj, flash.profile, "mtp")
        self.assertEqual(base.pop("device_dflash2_state_shape_bytes"), 64557056)
        self.assertEqual(b.offline_fields(mtp, 131072), base)
        self.assertIsNone(base["gpu_est_bytes"])
        self.assertNotIn("device_target_kv_shape_bytes", b.offline_fields(self.nano, 131072))
        with patch.object(b, "_snapshot", side_effect=AssertionError):
            for parts in (mtp, flash):
                with self.assertRaisesRegex(ValueError, "unavailable"):
                    b.require67(self.args, parts, self.notes.append)

    def test_flash_changed_after_size_snapshot(self):
        from test_flash70 import shard
        flash = self.files(1)
        def changed(paths, *, inventory):
            for i, path in enumerate(paths):
                path.write_bytes(shard(i, kind=6)[0])
            return reader(paths, inventory=inventory)
        reader = b.offline_flash
        with patch.object(b, "offline_flash", changed):
            result = b.offline_fields(flash, 131072)
        self.assertNotIn("weights_excluding_ngram_bytes", result)
        self.assertIsNone(result["ngram_encoded_bytes"])
        self.assertIsNone(result["target_tensor_bytes"])
        self.assertEqual(result["offline_only"], 1)

    def test_flash_sensitivity_is_never_an_admission(self):
        flash = self.files(1)
        sizes = [10946618,49720539552,32803030176,28800138432,362124704,907542944]
        with patch.object(Path, "stat", side_effect=[SimpleNamespace(st_size=n) for n in sizes]*2):
            current = b._estimate(flash,262000)
            reduced = b._estimate(flash,131072)
        self.assertEqual(current["field64_kv_adjusted_bytes"], 94581*MIB)
        self.assertEqual(current["field64_target_kv_delta_bytes"], 0)
        self.assertEqual(reduced["field64_target_kv_delta_bytes"], (262000-131072)*25344)
        self.assertEqual(reduced["offline_only"],1)
        self.assertIsNone(reduced["gpu_est_bytes"])

    def test_unknowns(self):
        n = 100000*MIB
        for i in range(6):
            row = [n, 0, n, 0, n, n]
            row[i] = None
            self.check((row[:4], *row[4:]), "_unknown")

    def test_no_live_probe(self):
        with patch.object(b, "_snapshot") as probe:
            self.args.memory_plan = True
            b.plan67(self.args, self.nano)
            b.require67(self.args, self.nano, self.notes.append)
            self.args.memory_plan = self.args.strict_vram = False
            b.require67(self.args, self.nano, self.notes.append)
            probe.assert_not_called()

    def test_com_dispatch_and_release(self):
        # Emulate COM outputs; check vendor selection, LUID order and cleanup.
        releases = []
        def create(iid, out):
            out._obj.value = 11
            return 0
        def call(obj, slot, types=(), *args):
            if slot == 2:
                releases.append(obj.value)
            elif slot == 12:
                if args[0] == 1:
                    return 0x887A0002
                args[1]._obj.value = 22
            elif slot == 10:
                desc = args[0]._obj
                desc.vendor, desc.dedicated, desc.high, desc.low = 0x1002, 999, 44, 55
            elif slot == 0:
                args[1]._obj.value = 33
            elif slot == 14:
                args[2]._obj.budget = 888
            else:
                self.fail(slot)
            return 0
        with patch.object(c, "WinDLL", create=True), patch.object(b, "_bind", return_value=create), \
                patch.object(b, "_invoke", side_effect=call), patch.object(b, "_usage", return_value=77) as pdh:
            self.assertEqual(b._gpu(), (999, 77, 888, 0))
            pdh.assert_called_once_with(44, 55)
            self.assertEqual(releases, [33, 22, 11])


if __name__ == "__main__":
    unittest.main()
