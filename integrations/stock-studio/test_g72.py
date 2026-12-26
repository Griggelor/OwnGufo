"""Production entry points from a clean pair of adapter/native directories."""
from contextlib import redirect_stderr, redirect_stdout
import hashlib
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import adapter_config as cfg
import bridge
import budget67
from checks.field64 import summarize
import test_g66 as previous
from test_g71 import OK


class Verified72(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        home = self.home = Path(td.name)
        self.index = home / "native72.index"
        self.pin = home / "native68.sha256"
        self.dll = home / "amdhip64_7.dll"
        self.dll.write_bytes(b"runtime")
        (home / "hip71.sha256").write_text(hashlib.sha256(b"runtime").hexdigest())
        self.binary = b"NEW|" + b"|".join(cfg.STRICT72[::-1])
        self.exe = home / "gufo.exe"
        self.exe.write_bytes(self.binary)
        self.pin.write_text(hashlib.sha256(self.binary).hexdigest())
        self.original = cfg.marker_offsets(self.binary)
        self.index.write_text(self.original)
        ctx = patch.object(cfg, "__file__", str(home / "adapter_config.py"))
        ctx.start()
        self.addCleanup(ctx.stop)

    def test_exact_package_and_stock_replacement(self):
        self.assertEqual(cfg.identity(self.home)[0], cfg.NATIVE72)
        self.index.unlink()
        self.assertEqual(cfg.identity(self.home)[0], cfg.NATIVE72)
        self.index.write_text(self.original)
        self.exe.write_bytes(b"unrelated engine")
        self.assertEqual(cfg.identity(self.home)[0], "external")
        self.exe.write_bytes(self.binary.replace(cfg.NATIVE_MARKERS[0], b"damaged"))
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            cfg.identity(self.home)

    def test_missing_or_changed_fields_fail_early(self):
        with patch.object(bridge, "device_lines") as devices, redirect_stdout(StringIO()):
            for bad in ("", "1 " * 300, self.original + " 1", "outside",
                        "000 " + self.original.partition(" ")[-1]):
                self.index.write_text(bad)
                with self.assertRaisesRegex(ValueError, "index"):
                    bridge.main(["--list-devices"], self.home)
            self.index.write_text(self.original)
            for which in (self.pin, self.exe, self.dll):
                old = which.read_bytes()
                which.write_bytes(old + b"X")
                with self.assertRaises(ValueError):
                    bridge.main(["--list-devices"], self.home)
                which.write_bytes(old)
            devices.assert_not_called()
            self.assertEqual(bridge.main(["--list-devices"], self.home), 0)
            devices.assert_called_once_with(self.home, pinned71=True)

    def test_one_missing_marker_per_generation(self):
        for marker in cfg.STRICT72:
            data = self.binary.replace(marker, b"")
            with self.subTest(marker=marker):
                with self.assertRaises(ValueError):
                    cfg.marker_offsets(data)
                self.pin.write_text(hashlib.sha256(data).hexdigest())
                self.exe.write_bytes(data)
                with self.assertRaises(ValueError):
                    cfg.identity(self.home)

    def test_new_diagnostic_fields_are_bounded(self):
        data = summarize(["event=nano_vision encoded=2 path=PRIVATE",
                          "event=nano_mtp source=top", "event=nano_lookup hit=1",
                          "event=nano_mtp source=PRIVATE", "event=nano_lookup hit=PRIVATE",
                          "event=capacity_plan profile=nano later_bytes=4194304 growth_bytes=42"])
        self.assertNotIn("PRIVATE", str(data))
        self.assertEqual(data["safety"][:3], [{"event":"nano_vision","encoded":2},
                                             {"event":"nano_mtp","source":"top"},
                                             {"event":"nano_lookup","hit":1}])
        self.assertEqual(data["safety"][-1]["later_bytes"], 4194304)


class EndToEnd72(unittest.TestCase):
    setUp = previous.Launch.setUp
    launch = previous.Launch.launch

    def test_g72_auto_residency_and_studio_translation(self):
        with patch.object(budget67, "_snapshot", return_value=OK):
            self.launch(cfg.NATIVE72, ["--alias", "example", "--reasoning", "off", "-c8192"])
            args, env, cmd = self.started.pop()
            self.assertTrue(args.memory_guard and args.strict_vram)
            self.assertEqual(args.chat_template_kwargs, {"enable_thinking":False})
            self.assertEqual(env["OWNGUFO_STRICT_VRAM"], "1")
            self.assertIn("--stream-experts=false", cmd)
            self.assertIn("--no-download", cmd)
            self.assertIn("capacity_check=1 hip_runtime_verified=1", self.logs.getvalue())
            for flags in (["--expert-mode", "auto"], ["--expert-mode", "stream"], ["--cache-ram", "6144"]):
                with self.assertRaises(ValueError):
                    self.launch(cfg.NATIVE72, flags)
            self.assertFalse(self.started)


    def test_plan_models_native_defaults_without_probing_engine_or_gpu(self):
        with patch("policy67.native_hash", return_value="a"*64), patch.object(bridge,"identity") as detect, \
                patch.object(budget67, "_snapshot") as gpu, redirect_stderr(self.logs):
            self.assertEqual(bridge.main(self.base + ["--memory-plan"], None), 0)
            self.assertIn("mode=resident strict=1 verified_switch=0 offline=1", self.logs.getvalue())
            self.assertIn("checkpoint_bytes=2147483648 reserve_bytes=8589934592", self.logs.getvalue())
            with self.assertRaisesRegex(ValueError, "2048"):
                bridge.main(self.base + ["--memory-plan", "--cache-ram", "6144"], None)
            detect.assert_not_called()
            gpu.assert_not_called()
