"""Strict DFlash2, runtime binding and local diagnostic privacy."""
import hashlib
import io
from contextlib import redirect_stdout
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import adapter_config as cfg
import budget67 as b
from checks.field64 import summarize
import gufo_model as g
import bridge
import win_guard
import test_g66 as previous
from vision_fixture import write_projector

G = 1 << 30
OK = ((96*G, G, 93*G, 0), 17*G, 22*G)


class Wave71(unittest.TestCase):
    setUp = previous.Launch.setUp
    launch = previous.Launch.launch

    def test_device_query_honors_pin_before_loading_hip(self):
        with patch.object(bridge, "identity", side_effect=ValueError("Unmatched G71 HIP")), \
                patch.object(bridge, "device_lines") as devices, redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(ValueError, "Unmatched G71 HIP"):
                bridge.main(["--list-devices"], self.root)
            devices.assert_not_called()
        for label in (cfg.NATIVE71, cfg.NATIVE70, "external"):
            with patch.object(bridge, "identity", return_value=(label,"a"*64)), \
                    patch.object(bridge, "device_lines", return_value=[]) as devices, redirect_stdout(io.StringIO()):
                self.assertEqual(bridge.main(["--list-devices"], self.root), 0)
                devices.assert_called_once_with(self.root, pinned71=label == cfg.NATIVE71)

    def test_inventory_removes_shared_and_takes_the_tightest_budget(self):
        # 112 GiB HIP - 96 GiB dedicated = 16 GiB shared. Each independent
        # limit must be capable of being the limiting one.
        with patch.object(b, "_gpu", return_value=(96*G, 4*G, 95*G, G)):
            self.assertEqual(b.inventory71(112*G, 100*G), (96*G, 84*G))
            self.assertEqual(b.inventory71(112*G, 110*G), (96*G, 92*G))
            self.assertEqual(b.inventory71(112*G, 8*G), (96*G, 0))
            self.assertEqual(b.inventory71(80*G, 79*G), (80*G, 79*G))
            self.assertIsNone(b.inventory71(112*G, 113*G))
        with patch.object(b, "_gpu", return_value=(96*G, 4*G, 86*G, 3*G)):
            self.assertEqual(b.inventory71(112*G, 110*G), (96*G, 83*G))
        with patch.object(b, "_gpu", return_value=(96*G, None, 86*G, 3*G)):
            self.assertEqual(b.inventory71(112*G, 110*G), (96*G, 0))
        with patch.object(b, "_gpu", return_value=None):
            self.assertIsNone(b.inventory71(112*G, 110*G))

    def test_inventory_through_hip_exports_ignores_stale_unversioned_dll(self):
        from contextlib import nullcontext, redirect_stderr
        from unittest.mock import Mock
        (self.root / "amdhip64.dll").write_bytes(b"old")
        runtime = self.root / "amdhip64_7.dll"
        runtime.write_bytes(b"tested")
        hip = Mock()
        def count(pointer):
            pointer._obj.value = 1
            return 0
        def memory(free, total):
            free._obj.value, total._obj.value = 110*G, 112*G
            return 0
        def device(name, length, i):
            name.value = b"Radeon"
            return 0
        hip.hipGetDeviceCount.side_effect = count
        hip.hipDeviceGetName.side_effect = device
        hip.hipSetDevice.return_value = 0
        hip.hipMemGetInfo.side_effect = memory
        platform = SimpleNamespace(name="nt", add_dll_directory=lambda name: nullcontext())
        with patch.object(win_guard, "os", platform), patch.object(win_guard.ctypes, "CDLL", return_value=hip) as loader, \
                patch.object(b, "_gpu", return_value=(96*G, 7*G, 93*G, 2*G)), redirect_stderr(io.StringIO()):
            lines = win_guard.device_lines(self.root, pinned71=True)
            self.assertEqual(lines, ["  ROCm0: Radeon (98304 MiB, 91136 MiB free)"])
            loader.assert_called_once_with(str(runtime.resolve()))
            runtime.unlink()
            self.assertEqual(win_guard.device_lines(self.root, pinned71=True), [])
            loader.assert_called_once()

    def test_identity_binds_exe_markers_and_runtime_independently(self):
        manifest = self.root / "native68.sha256"
        dll = self.root / "amdhip64_7.dll"
        pin = self.root / "hip71.sha256"
        with patch.object(cfg, "__file__", str(self.root / "adapter_config.py")):
            for skip in (*cfg.WAVE71, None):
                data = b" ".join(cfg.NATIVE_MARKERS + cfg.WAVE69 + cfg.WAVE70 +
                                 tuple(k for k in cfg.WAVE71 if k != skip))
                (self.root / "gufo.exe").write_bytes(data)
                sha = hashlib.sha256(data).hexdigest()
                manifest.write_text(sha)
                if skip:
                    with self.assertRaisesRegex(ValueError, "Incomplete G71"):
                        cfg.identity(self.root)
            with self.assertRaisesRegex(ValueError, "Missing G71 HIP"):
                cfg.identity(self.root)
            pin.write_text(hashlib.sha256(b"test HIP").hexdigest())
            with self.assertRaisesRegex(ValueError, "Missing G71 HIP"):
                cfg.identity(self.root)
            dll.write_bytes(b"test HIP")
            self.assertEqual(cfg.identity(self.root), (cfg.NATIVE71, sha))
            dll.write_bytes(b"test hip")
            with self.assertRaisesRegex(ValueError, "Unmatched G71 HIP"):
                cfg.identity(self.root)
            dll.write_bytes(b"test HIP")
            manifest.write_text("0"*64)
            with self.assertRaisesRegex(ValueError, "Unmatched G68"):
                cfg.identity(self.root)

    def test_explicit_dflash_budget_is_profile_mode_and_generation_bound(self):
        for index, high, sizes in (
            (2, 131072, [24719106144, 11520258240, 240356608, 902822144]),
            (3, 8192, [40530169952, 21760487616, 240356608, 902822144]),
        ):
            profile = g.PROFILES[index]
            for name in (profile.first, profile.first.replace("-00001-", "-00002-"), profile.dflash):
                (self.root / name).write_bytes(b"GGUF")
            write_projector(self.root / g.MMPROJ, nano=False)
            self.base[1] = str(self.root / profile.first)
            parts = g.resolve(self.base[1])
            flags = ["--strict-vram", "-c", str(high)]
            for label in (cfg.NATIVE69, cfg.NATIVE70, "external"):
                with self.assertRaisesRegex(ValueError, "requires G71"):
                    self.launch(label, flags)
            for ctx in (8191, high+1, 262144):
                with self.assertRaisesRegex(ValueError, "8192"):
                    self.launch(cfg.NATIVE71, ["--strict-vram", "-c", str(ctx)])
            with self.assertRaisesRegex(ValueError, "estimate unavailable"):
                self.launch(cfg.NATIVE71, flags)
            self.assertFalse(self.started)

            def estimate(files, context=high):
                with patch.object(Path, "stat", side_effect=[SimpleNamespace(st_size=n) for n in files]):
                    return b._estimate(parts, context)

            for i in range(len(sizes)):
                changed = sizes.copy()
                changed[i] += 1
                self.assertIsNone(estimate(changed)["gpu_est_bytes"])
            self.assertIsNone(estimate(sizes, high+1)["gpu_est_bytes"])
            fields = estimate(sizes)
            required = sum(sizes)+20*G
            self.assertEqual(fields["gpu_est_bytes"], required - 4*G)
            with patch.object(b, "_estimate", return_value=fields):
                with patch.object(b, "_snapshot", return_value=((required,0,required-1,0), *OK[1:])):
                    with self.assertRaisesRegex(ValueError, "dxgi_local_low"):
                        self.launch(cfg.NATIVE71, flags)
                with patch.object(b, "_snapshot", return_value=((required,0,required,0), *OK[1:])):
                    self.launch(cfg.NATIVE71, flags)
                args, env, cmd = self.started.pop()
                self.assertTrue(args.strict_vram and args.memory_guard)
                self.assertEqual(env["OWNGUFO_STRICT_VRAM"], "1")
                self.assertIn("--dflash-model", cmd)
                self.assertNotIn("--mtp-model", cmd)
                self.assertIn("--no-download", cmd)
                self.assertNotIn("--stream-experts=false", cmd)
            self.launch(cfg.NATIVE71, ["-c", str(high)])
            args, env, cmd = self.started.pop()
            self.assertFalse(args.strict_vram)
            self.assertNotIn("OWNGUFO_STRICT_VRAM", env)

    def test_zero_checkpoints_still_protect_native_host_floor(self):
        for i in (1, 2):
            snapshot = list(OK)
            snapshot[i] = 10*G - 1
            with patch.object(b, "_snapshot", return_value=snapshot):
                with self.assertRaisesRegex(ValueError, ("ram" if i == 1 else "commit") + "_low"):
                    self.launch(cfg.NATIVE71, ["--cache-ram=0"])
        self.assertFalse(self.started)
        with patch.object(b, "_snapshot", return_value=(OK[0],10*G,10*G)):
            self.launch(cfg.NATIVE71, ["--cache-ram=0"])
        _, _, cmd = self.started.pop()
        self.assertEqual(cmd[cmd.index("--cache-ram-bytes")+1], "off")
        self.assertIn("capacity_check=1 hip_runtime_verified=1", self.logs.getvalue())

    def test_diagnostics_have_no_unbounded_text(self):
        d = summarize([
            "event=slot_contract speculative=1",
            "event=capacity_plan profile=qwen result=allow weight_bytes=12 buffer_bytes=3 "
            "state_bytes=4 growth_bytes=5 host_bytes=9 error_bytes=7 gpu_bytes=31 path=PRIVATE",
            "event=model_need kind=text error_mib=1024 difference_mib=-2",
            "event=load_completed kind=text elapsed_ms=14850 speculative=dflash2 context_tokens=8192 model=PRIVATE",
            "event=strict_vram phase=pin_direct result=deny reason=host host_free=123",
            "event=capacity_plan profile=PRIVATE result=PRIVATE weight_bytes=PRIVATE state_bytes=unknown"])
        self.assertEqual(d["safety"][0]["speculative"], 1)
        self.assertEqual(d["safety"][1]["weight_bytes"], 12)
        self.assertEqual(d["safety"][1]["profile"], "qwen")
        self.assertEqual(d["safety"][2]["elapsed_ms"], 14850)
        self.assertEqual(d["safety"][3]["phase"], "pin_direct")
        self.assertEqual(d["model_needs"][0]["difference_mib"], -2)
        self.assertEqual(d["chat_run_status"], "failed")
        self.assertNotIn("PRIVATE", json.dumps(d))
        self.assertEqual(d["safety"][-1], {"event":"capacity_plan"})
