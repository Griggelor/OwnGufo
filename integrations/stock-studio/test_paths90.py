"""Path qualification contract. Windows process and GPU counters are simulated."""
from contextlib import nullcontext
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import labcheck90 as check
import prefill82 as lab


READY = b"PATHS90 READY\r\n"
GPU = (b"GATHER checked=1 wall_us=123\r\nSTAGE checked=1 wall_us=456\r\n"
       b"REGISTER bytes=2097152 result=held\r\nEND paths90 gfx1151 wave=32\r\n")


class Paths(unittest.TestCase):
    def test_artifact(self):
        pin = json.loads(Path(__file__).with_name("engine67.json").read_bytes())
        self.assertEqual((check.SOURCE, check.EXE_SHA), (pin["lab90_source"], pin["paths90_exe_sha256"]))

    def test_strict_transcript(self):
        self.assertEqual(check.parse(GPU.replace(b"\r", b"")), check.parse(GPU))
        for bad in (None, b"", READY, GPU[:-2], GPU * 2, b"\xff" + GPU, GPU + b"\n", b"a"*257,
                    *[GPU.replace(a, b, 1) for a, b in (
                        (b"checked=1", b"checked=0"), (b"STAGE", b"GATHER"), (b"123", b"01"),
                        (b"456", b"0"), (b"456", b"179999878"), (b"123", b"1e5"),
                        (b"2097152", b"2097151"), (b"held", b"held result=same"),
                        (b"held", b"denied"), (b"gfx1151", b"gfx1150"), (b"wave=32", b"wave=64"))]):
            with self.subTest(data=bad), self.assertRaises(ValueError):
                check.parse(bad)

    def test_install_host_only(self):
        folder = Path.cwd()
        result = Mock(returncode=0, stdout=READY, stderr=b"")
        with patch.dict(os.environ, SYSTEMROOT=str(folder)), \
                patch.object(lab, "capacity", side_effect=AssertionError), \
                patch.object(lab.subprocess, "run", return_value=result) as run:
            self.assertEqual(lab.execute(folder, True, "paths"), {})
            self.assertEqual(run.call_args.args[0], [folder/"paths90.exe", "--check-install"])
            for result.stdout, result.stderr, result.returncode in (
                    (GPU, b"", 0), (READY, b"warning", 0), (READY, b"", 1), (READY*2, b"", 0)):
                with self.assertRaises(ValueError):
                    lab.execute(folder, True, "paths")

    def test_unambiguous_mode(self):
        for args in (["--lab9"], ["--lab90", "--lab88"], ["--lab83", "mtp", "--lab90"]):
            with patch.object(sys, "argv", ["prefill82.py", *args]), patch.object(sys, "stderr"), \
                    self.assertRaises(SystemExit) as exc:
                lab.main()
            self.assertEqual(exc.exception.code, 2)

    def test_cancel_before_staging(self):
        with patch.object(sys, "argv", ["prefill82.py", "--lab90"]), \
                patch("builtins.input", side_effect=["", "nein", "y", EOFError]), patch.object(lab, "stage") as stage:
            for _ in range(4):
                self.assertEqual(lab.main(), 0)
            stage.assert_not_called()

    def exercise(self, data=GPU, *, code=0, seen=True, ram=8192, commit=8192, dedicated=2,
                 shared=4095, unhealthy=False, number=90):
        trial, label = {90: ("paths","Paths90"), 92: ("qwen","Qwen92"), 96: ("head","Head96")}[number]
        proc = Mock(returncode=code)
        proc.communicate.return_value = (data, None)
        watch = Mock(seen_gpu=seen, extrema=[ram, commit, None, None, dedicated, shared])
        watch.unhealthy.side_effect = [False, unhealthy]
        gib = 1 << 30
        snapshot = ((5*gib, 0, 5*gib, 0), 9*gib, 9*gib)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"Adapter").mkdir()
            system = SimpleNamespace(name="nt", environ={"SYSTEMROOT": tmp}, pathsep=os.pathsep)
            with patch.object(lab, "ROOT", root), patch.object(lab, "os", system), \
                    patch.object(sys, "argv", ["prefill82.py", f"--lab{number}"]), patch("builtins.input", return_value="ja"), \
                    patch.object(lab, "stage", return_value={}) as stage, \
                    patch.object(lab.budget67, "_snapshot", return_value=snapshot) as budget, \
                    patch.object(lab.win_guard, "child", return_value=nullcontext(proc)) as child, \
                    patch.object(lab.memory_watch, "monitor", return_value=nullcontext(watch)) as monitor:
                status = lab.main()
            folder = stage.call_args.args[1]
            stage.assert_called_once_with(root, folder, trial)
            self.assertFalse(folder.exists())
            budget.assert_called_once()
            self.assertEqual(child.call_args.args[0], [folder/(label.lower()+".exe"), "--run" if number == 96 else "--run-gfx1151"])
            self.assertTrue(monitor.call_args.kwargs["strict"])
            proc.stdout.close.assert_called_once()
            proc.stdin.close.assert_called_once()
            path, = (root/"Adapter").glob(f"{'Nano' if number == 96 else 'OwnGufo'}-G87-{label}-*.json")
            report = json.loads(path.read_bytes())
            self.assertEqual((report["lab"], report["trial"]), (number, trial))
            return status, report

    def test_registration_is_independent(self):
        for result in ("same", "held", "denied_register", "denied_address"):
            with self.subTest(result=result):
                status, report = self.exercise(GPU.replace(b"held", result.encode()))
                ok = not result.startswith("denied")
                self.assertEqual((status, report["verdict"]), (0, "pass") if ok else (3, "denied"))
                op = report["operator"]
                self.assertTrue(op["gpu_pair_observed"] and op["gather_checked"] and op["stage_checked"])
                self.assertEqual((op["gather_wall_us"], op["stage_wall_us"]), (123, 456))
                self.assertEqual((op["registration"], op["requested_bytes"]), (result, 2097152))
                self.assertIs(op["roundtrip_verified"], ok)
                self.assertEqual(op["max_shared_mib"], 4095)

    def test_fail_closed(self):
        for changes, reason in ((dict(code=82), "paths_unregister"), (dict(code=1), "operator"),
                                (dict(data=GPU+b"private"), "paths_transcript"), (dict(seen=False), "memory_unknown"),
                                (dict(ram=None), "memory_unknown"), (dict(dedicated=0), "memory_unknown"),
                                (dict(shared=False), "memory_unknown"), (dict(commit=8191), "memory_stop"),
                                (dict(shared=4096), "memory_stop"), (dict(unhealthy=True), "memory_stop")):
            with self.subTest(**changes):
                status, report = self.exercise(**changes)
                self.assertEqual((status, report["verdict"], report["reason"]), (2, "fail", reason))
                self.assertNotIn("operator", report)
                self.assertNotIn("private", json.dumps(report))
