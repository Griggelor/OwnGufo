"""CLI safety checks for the opt-in capacity comparison. Never load a model."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import probe70 as probe
import gufo_model
import test_g66


class LongComparison(unittest.TestCase):
    setUp = test_g66.Launch.setUp

    def test_command_selects_only_requested_capacity(self):
        for context in (8192, 131072):
            cmd = probe.command(self.root / gufo_model.MODEL, 5000, context=context)
            self.assertEqual(cmd[cmd.index("-c")+1], str(context))
            self.assertIn("--strict-vram", cmd)
            self.assertEqual(cmd[cmd.index("--parallel")+1], "1")
        for context in (0, 262144):
            with self.assertRaisesRegex(probe.Stop, "context"):
                probe.command(self.root / gufo_model.MODEL, 5000, context=context)
        with patch.object(probe, "child") as proc:
            for argv, compare in ((["-c", "8192"], True), (["-c", "131072"], False), ([], True)):
                with self.assertRaisesRegex(probe.Stop, "context"):
                    probe.run(argv, self.root, 5000, compare=compare, context=131072)
            proc.assert_not_called()

    def test_cli_rejects_long_without_comparison(self):
        for options in ([], ["--plus"], ["--flash-plan"], ["--check-install"]):
            with patch.object(sys, "argv", ["probe70.py", "--long-context", *options]), \
                    redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                probe.main()
            self.assertEqual(exc.exception.code, 2)

    def invoke(self, answer, *extra, switch=False):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "llama-server.exe").touch()
            flags = ["--switch-test"] if switch else ["--compare-6001", "--long-context"]
            argv = ["probe70.py", *flags, *extra]
            with patch.object(sys, "argv", argv), patch.object(probe, "os", SimpleNamespace(name="nt")), \
                    patch.object(probe, "ADAPTER", folder), patch.object(probe.config, "engine_home"), \
                    patch.object(probe.config, "identity", return_value=(probe.config.NATIVE73, "")), \
                    patch("builtins.input", side_effect=[answer]) as ask, redirect_stdout(io.StringIO()), \
                    patch.object(probe, "select_model", return_value=self.root / gufo_model.MODEL) as pick, \
                    patch.object(probe, "run", return_value={"verdict": "pass", "reasons": []}) as start:
                self.assertEqual(probe.main(), 0)
                reports = [f for f in folder.glob("*.json") if json.loads(f.read_text())["verdict"] == "pass"]
            return ask, pick, start, reports

    def test_no_default_start(self):
        for answer in ("", " ", "nein", "yes", "j", EOFError()):
            with self.subTest(answer=answer):
                ask, pick, start, reports = self.invoke(answer)
                ask.assert_called_once()
                pick.assert_not_called()
                start.assert_not_called()
                self.assertFalse(reports)

    def test_explicit_approval_and_install(self):
        ask, pick, start, reports = self.invoke(" Ja ")
        ask.assert_called_once()
        pick.assert_called_once_with()
        start.assert_called_once()
        cmd = start.call_args.args[0]
        self.assertEqual(cmd[cmd.index("-c")+1], "131072")
        self.assertIsInstance(start.call_args.kwargs.pop("journal"), probe.pairs72.Journal)
        self.assertEqual(start.call_args.kwargs, {"context":131072, "plus":False, "compare":True, "long_test":False, "multimodal":False, "switch_test":False})
        self.assertEqual(len(reports), 1)
        self.assertTrue(reports[0].name.startswith("Nano-G73-131k-"))
        ask, pick, start, reports = self.invoke(EOFError(), "--check-install")
        ask.assert_not_called()
        pick.assert_called_once_with(check=True)
        start.assert_not_called()
        self.assertFalse(reports)

    def test_isolated_switch_entry(self):
        ask, pick, start, reports = self.invoke("nein", switch=True)
        ask.assert_called_once()
        pick.assert_not_called()
        start.assert_not_called()
        self.assertFalse(reports)
        ask, pick, start, reports = self.invoke("ja", switch=True)
        ask.assert_called_once()
        pick.assert_called_once_with()
        start.assert_called_once()
        self.assertIsInstance(start.call_args.kwargs.pop("journal"), probe.pairs72.Journal)
        self.assertEqual(start.call_args.kwargs,
                         dict(context=131072, plus=False, compare=False, long_test=True, multimodal=False, switch_test=True))
        self.assertEqual(len(reports), 1)
        self.assertTrue(reports[0].name.startswith("Nano-G73-Wechsel-"))
