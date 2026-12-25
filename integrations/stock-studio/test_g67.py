"""Verify the final process arguments at the real bridge entry point and the fail-closed paths."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch, Mock

from adapter_config import STOCK67, NATIVE68
from checks.field64 import summarize
from memory_watch import _Watch
import test_g66 as previous

class Integration(unittest.TestCase):
    setUp = previous.Launch.setUp
    launch = previous.Launch.launch

    def test_pinned_stock_defaults_and_aliases(self):
        for options, wanted in (([], "false"), (["--expert-mode", "auto"], None),
                                (["--expert-mode=stream"], "true")):
            self.launch(STOCK67, options, {"OWNGUFO_STRICT_VRAM":"1"})
            a, env, cmd = self.started[-1]
            self.assertNotIn("OWNGUFO_STRICT_VRAM", env)
            self.assertTrue(a.memory_guard)
            self.assertFalse(a.strict_vram)
            self.assertIn("--no-download", cmd)
            self.assertIn(str(2<<30), cmd)
            self.assertIn(str(8<<30), cmd)
            self.assertEqual([x for x in cmd if x.startswith("--stream-experts")],
                             [] if wanted is None else ["--stream-experts=" + wanted])
        self.launch(STOCK67, ["--cache-ram","6144"])
        self.assertIn(str(6<<30), self.started[-1][2])

    def test_no_downgrade(self):
        for label in (STOCK67, "external", "Gufo-v0.44.0"):
            with self.assertRaisesRegex(ValueError, "G68"):
                self.launch(label, ["--strict-vram"])
        with self.assertRaisesRegex(ValueError, "no verified"):
            self.launch("external", ["--expert-mode=resident"])
        with patch("policy67.native_hash", return_value="a"*64), self.assertRaisesRegex(ValueError, "changed"):
            self.launch(STOCK67, [])
        self.assertFalse(self.started)

    def test_strict_default_and_failures(self):
        with patch("budget67._snapshot", return_value=((96<<30,1<<30,93<<30,0),17<<30,22<<30)):
            self.launch(NATIVE68, [], {"OWNGUFO_STRICT_VRAM":"0"})
            a, env, cmd = self.started[-1]
            self.assertEqual(env["OWNGUFO_STRICT_VRAM"], "1")
            self.assertTrue(a.strict_vram)
            self.assertIn("--stream-experts=false", cmd)
            self.assertIn("result=pass", self.logs.getvalue())
            self.launch(NATIVE68, ["--memory-check"])
            for bad in ("--cache-ram=2049","--cache-reserve-mib=8191","--expert-mode=stream","--expert-mode=auto"):
                with self.assertRaises(ValueError):
                    self.launch(NATIVE68, [bad])
        with patch("budget67._snapshot", return_value=((96<<30,None,93<<30,0),17<<30,22<<30)):
            with self.assertRaisesRegex(ValueError, "dedicated_unknown"):
                self.launch(NATIVE68, [])
        self.assertEqual(len(self.started), 1)

    def test_real_child_stopped_in_idle(self):
        with subprocess.Popen([sys.executable, "-c", "import time; time.sleep(20)"]) as p:
            try:
                w = _Watch(p, lambda _:None, strict=True)
                w.phase("idle")
                w.check((8192,8192,None,None,73000,4095))
                self.assertTrue(w.verified.is_set())
                self.assertIsNone(p.poll())
                w.check((8192,8192,None,None,73000,4096))
                self.assertNotEqual(p.wait(timeout=4),0)
                self.assertTrue(w.failed.is_set())
            finally:
                if p.poll() is None: p.kill()

    def test_live_counter_boundaries(self):
        for sample in ((8191,9000,0,0,1,1),(9000,8191,0,0,1,1),(None,9000,0,0,1,1)):
            proc = Mock()
            proc.poll.return_value = None
            w = _Watch(proc, lambda _: None, strict=True)
            w.check(sample)
            w.check(sample)
            proc.kill.assert_called_once()
        p = Mock()
        p.poll.return_value = None
        w = _Watch(p, lambda _:None, strict=True)
        w.check((9000,9000,None,None,1,0))
        for _ in range(3): w.check((9000,9000,None,None,None,None))
        p.kill.assert_not_called()
        w.check((9000,9000,None,None,None,None))
        p.kill.assert_called_once()

    def test_first_kill_failure_exits_job(self):
        import bridge
        p = Mock()
        p.poll.return_value = None
        p.kill.side_effect = PermissionError
        log = []
        w = _Watch(p, log.append, strict=True)
        w.check((9200,9300,None,None,7777,0))
        w.check((9200,9300,None,None,None,None))
        self.assertFalse(w.verified.is_set())
        w.check((1,2,None,None,None,None))
        self.assertIn("action=job_cleanup", log[-1])
        with self.assertRaises(bridge.EngineMismatch):
            bridge.wait_guarded(p, w)
        with patch.object(bridge, "device_lines") as devices, self.assertRaises(ValueError):
            bridge.main(["--memory-check", "--list-devices"], self.root)
        devices.assert_not_called()

    def test_request_is_not_upload(self):
        events = ["event=placement_request mode=resident strict=1", "event=side_stream concurrent=false: reason=private",
                  "event=strict_vram phase=weight_plan result=allow", "event=memory_stop reason=shared phase=idle",
                  "event=backing_host_pages segment_bytes=123"]
        r = summarize(events)
        self.assertEqual(r["actual_placement"], "unknown")
        self.assertIs(r["safety"][1]["concurrent"],False)
        self.assertNotIn("private", json.dumps(r))
        events += ["event=nano_upload allocator=device stream=0 trunk_bytes=500 mtp_bytes=23"]
        self.assertEqual(summarize(events)["actual_placement"], "resident")
        self.assertEqual(summarize(events + ["streaming routed experts"])["actual_placement"], "unknown")

class FailClosed(unittest.TestCase):
    def test_incomplete_or_wrong_native_binding(self):
        from adapter_config import identity
        from hashlib import sha256
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as td:
            root = Path(td)
            binary = b"abcOWNGUFO_STRICT_VRAM event=nano_upload event=strict_vram"
            (root/"gufo.exe").write_bytes(binary)
            for pin in (None, "0"*64, sha256(binary).hexdigest()):
                with patch("adapter_config.native_hash", return_value=pin):
                    if pin == sha256(binary).hexdigest():
                        self.assertEqual(identity(root)[0], NATIVE68)
                    else:
                        with self.assertRaisesRegex(ValueError, "Unmatched"):
                            identity(root)

    def test_full_idle_trace_and_expired_admission(self):
        p = Mock()
        p.poll.return_value = None
        lines = []
        w = _Watch(p, lines.append, strict=True)
        for phase in ["load","ready"]+["chat","idle"]*4+["prepare","idle"]:
            w.phase(phase)
            w.check((11999,12000,None,None,73000,2513))
            self.assertTrue(w.admits())
        w.last_check -= 2
        self.assertFalse(w.admits())
        for ram in (4091,3504):
            w.check((ram,12288,None,None,96500,15100))
            self.assertFalse(w.admits())
        p.kill.assert_called_once()
        self.assertIn("phase=idle reason=ram", lines[0])

@unittest.skipUnless(os.name == "nt", "windows dxgi and pdh")
class WindowsPreflight(unittest.TestCase):
    def test_native_snapshot_without_a_model_or_hip(self):
        import budget67
        # A Windows runner may only expose a software adapter.
        gpu, ram, commit = budget67._snapshot()
        self.assertEqual(len(gpu),4)
        self.assertGreater(ram,0)
        self.assertGreaterEqual(commit,0)
        if gpu[0] is not None:
            self.assertGreater(gpu[0],0)
            self.assertGreater(gpu[2],0)
        self.assertIsNone(budget67._usage(0xffffffff,0xffffffff))
