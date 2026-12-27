"""Contract of Gufo 3eeeacf6, with a stub only at the HTTP/child boundaries."""
from contextlib import redirect_stderr
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import adapter_config as cfg
import bridge as b
import budget67
import gufo_model as g
import test_g66 as previous
import test_g69 as wave69
from test_g69 import OK


class Contract71(unittest.TestCase):
    setUp = previous.Launch.setUp
    launch = previous.Launch.launch

    def test_cli_and_joint_plan(self):
        with patch.object(budget67, "_snapshot", return_value=OK):
            self.launch(cfg.NATIVE71, ["--alias", "Ü test", "-c8192", "--reasoning", "off"])
        args, env, cmd = self.started[0]
        self.assertTrue(args.memory_guard and args.strict_vram)
        self.assertEqual(env, {"OWNGUFO_STRICT_VRAM": "1"})
        self.assertEqual(cmd, [str(self.root / "gufo.exe"), "serve", "--no-download",
            "--host", "127.0.0.1", "--port", "55444", "llm", "--model", str(self.root / g.MODEL),
            "--served-model-name", "Ü test", "--sessions", "1", "--context", "8192",
            "--speculative", "mtp", "--mtp-model", str(self.root / g.MTP), "--mmproj",
            str(self.root / g.MMPROJ), "--stream-experts=false", "--cache-ram-bytes", "2147483648",
            "--cache-ram-reserve-bytes", "8589934592"])
        self.assertIn("joint_nano_plan=1", self.logs.getvalue())

    def test_direct_and_qwen_draft_selection(self):
        for choices, expected in ((["--reasoning-effort", "none"], ["--think", "off"]),
                                  (["--reasoning", "on", "--reasoning-effort", "high"],
                                   ["--think", "on", "--reasoning-effort", "high"])):
            with patch.object(budget67, "_snapshot", return_value=OK), redirect_stderr(self.logs), \
                    patch.object(b, "identity", return_value=(cfg.NATIVE71, "0"*64)), \
                    patch.object(b, "child") as proc, patch.object(b, "monitor") as monitor, \
                    patch.object(b, "wait_guarded", return_value=0):
                monitor.return_value.__enter__.return_value.failed.is_set.return_value = False
                self.assertEqual(b.main(self.base + choices + ["--reasoning-budget", "-1",
                                  "--cache-ram", "0"], self.root, direct=True), 0)
                cmd = proc.call_args.args[0]
                self.assertEqual(cmd[cmd.index("--think"):], expected + ["--reasoning-budget", "-1"])
                self.assertEqual(cmd[cmd.index("--cache-ram-bytes") + 1], "off")
                self.assertEqual(cmd.count("--no-download"), 1)
        profile = wave69.Wave69.qwen(self)
        self.launch(cfg.NATIVE71, ["--reasoning-budget", "0"])
        (self.root / profile.dflash).write_bytes(b"GGUF")
        self.launch(cfg.NATIVE71, ["--reasoning", "off"])
        for (_, _, cmd), draft in zip(self.started, ["mtp", "dflash2"], strict=True):
            self.assertEqual(cmd[cmd.index("--speculative") + 1], draft)
            self.assertIn("--mtp-model" if draft == "mtp" else "--dflash-model", cmd)
            self.assertNotIn("--think", cmd)
            self.assertNotIn("--reasoning-budget", cmd)
            self.assertNotIn("--stream-experts=false", cmd)

    def test_direct_stop_during_monitor_close(self):
        with patch.object(budget67, "_snapshot", return_value=OK), redirect_stderr(self.logs), \
                patch.object(b, "identity", return_value=(cfg.NATIVE71, "0"*64)), \
                patch.object(b, "child"), patch.object(b, "monitor") as monitor, \
                patch.object(b, "wait_guarded", return_value=0):
            failed = monitor.return_value.__enter__.return_value.failed
            failed.is_set.return_value = False

            def close(*args):
                failed.is_set.return_value = True
                return False

            monitor.return_value.__exit__.side_effect = close
            self.assertEqual(b.main(self.base, self.root, direct=True), 1)

    def test_readiness(self):
        args = SimpleNamespace(engine_label="OwnGufo-G71-3eeeacf6", alias="nano", ctx_size=8192)
        service = SimpleNamespace(args=args)
        model = dict(id="nano", context_length=8192, architecture={"input_modalities": ["text", "image"]})
        props = dict(total_slots=1, model_alias="nano", modalities={"vision": True},
                     default_generation_settings={"n_ctx": 8192})
        slot = dict(id=0, model="nano", speculative=True, n_ctx=8192)
        def probe(slots, alias="nano"):
            responses = [(200, {"status": "ready", "model": alias}), (200, {"data": [model]}),
                         (200, props), (200, slots)]
            with patch.object(b, "request_json", side_effect=responses):
                return b.ready(service)
        self.assertTrue(probe([slot]))
        for bad in ([None], [{"architecture": {"input_modalities": None}}], {}):
            with patch.object(b, "request_json", side_effect=[
                    (200, {"status": "ready", "model": "nano"}), (200, {"data": bad})]), \
                    self.assertRaises(b.EngineMismatch):
                b.ready(service)
        with patch.object(b, "request_json", side_effect=[
                (200, {"status": "ready", "model": "nano"}), (200, {"data": [model]}),
                (200, dict(props, model_alias="other"))]), self.assertRaises(b.EngineMismatch):
            b.ready(service)
        with patch.object(b, "request_json", return_value=(503, {"status": "loading"})):
            self.assertFalse(b.ready(service))
        for delta in (dict(speculative=False), dict(speculative=1), dict(model="other"),
                      dict(n_ctx=4096), dict(id=1)):
            with self.subTest(delta=delta), self.assertRaises(b.EngineMismatch):
                probe([dict(slot, **delta)])
        for rows in ([], [slot, slot], [None], {}):
            with self.subTest(rows=rows), self.assertRaises(b.EngineMismatch):
                probe(rows)
        with self.assertRaises(b.EngineMismatch):
            probe([slot], "other")

    def test_launch_thinking_mode(self):
        for mode, expected in (("chat", False), ("thinking", True), ("auto", None),
                               ("on", True), ("off", False), ("none", False)):
            args = b.parse(["--port", "9010", "--chat-template-kwargs", json.dumps({"thinking_mode": mode})])
            self.assertEqual(args.chat_template_kwargs, {} if expected is None else {"enable_thinking": expected})
        for conflict in ('{"thinking_mode":"chat","enable_thinking":true}',
                         '{"thinking_mode":"wrong"}', '{"thinking_mode":null}'):
            with self.assertRaises(ValueError):
                b.parse(["--port", "9010", "--chat-template-kwargs", conflict])

    def test_reasoning_request_fields(self):
        defaults = dict(reasoning_effort="max", preserve_thinking=True)
        for route in (b.CHAT, b.COUNT, "/apply-template"):
            for key, value in (("enable_thinking", False), ("thinking_mode", "chat")):
                req = {key: value, "preserve_thinking": False}
                out = json.loads(b.translate(route, b.encode(req), defaults))
                self.assertEqual(out, {"chat_template_kwargs": req})
            bad = [{"reasoning_budget_tokens": 0, "thinking_budget_tokens": 7},
                   {"enable_thinking": True, "chat_template_kwargs": {"enable_thinking": False}},
                   {"thinking_mode": "bad"}, {"enable_thinking": 1}]
            for body in bad:
                with self.subTest(body=body, route=route), self.assertRaises(ValueError):
                    b.translate(route, b.encode(body), defaults)
