"""Regression at the Studio/Gufo boundary, including the 262112-slot field request."""
import json
import threading
import memory_watch
import test_bridge
import unittest
from unittest.mock import Mock, patch

import adapter_config as cfg
import bridge
import budget67
import gufo_model as g
import policy67
import test_g66
from checks.field64 import summarize
from vision_fixture import write_projector


class Launch(unittest.TestCase):
    setUp = test_g66.Launch.setUp
    launch = test_g66.Launch.launch

    def qwen(self, profile=2, mode="dflash2"):
        p = g.PROFILES[profile]
        for name in (p.first, p.first.replace("-00001-", "-00002-"),
                     p.dflash if mode == "dflash2" else p.mtp):
            (self.root / name).write_bytes(b"GGUF")
        write_projector(self.root / g.MMPROJ, nano=False)
        self.base[1] = str(self.root / p.first)

    def verify(self, context, mode, reserve=8192, strict=False):
        args, env, cmd = self.started.pop()
        self.assertTrue(args.memory_guard)
        self.assertEqual(args.strict_vram, strict)
        self.assertEqual(env.get("OWNGUFO_STRICT_VRAM"), "1" if strict else None)
        self.assertNotIn("OWNGUFO_NANO_CACHE82", env)
        for flag, value in (("--cache-ram-bytes", "off"),
                            ("--cache-ram-reserve-bytes", str(reserve << 20)),
                            ("--speculative", mode), ("--context", str(context)),
                            ("--sessions", "1"), ("--mmproj", str(self.root/g.MMPROJ))):
            self.assertEqual(cmd.count(flag), 1, flag)
            self.assertEqual(cmd[cmd.index(flag)+1], value)
        self.assertFalse(any("cache-disk" in option or "stream-experts" in option for option in cmd))
        self.assertIn("event=qwen_budget82", self.logs.getvalue())
        self.assertIn("checkpoint_bytes=off reserve_bytes=" + str(reserve << 20), self.logs.getvalue())

    def test_field_launch(self):
        self.qwen()
        self.launch(cfg.NATIVE82, ["-c", "262112"], {"OWNGUFO_NANO_CACHE82":"2048"})
        self.verify(262112, "dflash2")
        self.assertIn("requested_mib=auto selected_mib=0", self.logs.getvalue())

    def test_studio_caps_and_reserve(self):
        self.qwen(3)
        for opt in ("--cache-ram=auto", "--cache-ram=0", "--cache-ram=6144", "-cram=1"):
            self.launch(cfg.NATIVE82, ["-c","262144",opt])
            self.verify(262144, "dflash2")
        self.launch(cfg.NATIVE82, ["-c","8192","--cache-ram-mib","2048","--cache-reserve-mib","9216"])
        self.verify(8192,"dflash2",9216)

    def test_strict_contract_and_preflight(self):
        self.qwen(2, "mtp")
        args = ["-c","131072","--strict-vram"]
        for opt in ("--cache-ram=2049", "--cache-reserve-mib=8191"):
            with self.assertRaises(ValueError):
                self.launch(cfg.NATIVE82, [*args,opt])
        with self.assertRaisesRegex(ValueError, "131072"):
            self.launch(cfg.NATIVE82, ["-c","262112","--strict-vram"])
        with patch.object(budget67, "_estimate", return_value={"gpu_est_bytes":1}), \
             patch.object(budget67, "_snapshot") as snapshot:
            snapshot.return_value = ((96<<30,0,94<<30,0),(10<<30)-1,32<<30)
            with self.assertRaisesRegex(ValueError, "ram_low"):
                self.launch(cfg.NATIVE82,args)
            self.assertFalse(self.started)
            snapshot.return_value = ((96<<30,0,94<<30,0),10<<30,32<<30)
            self.launch(cfg.NATIVE82,args)
        self.verify(131072,"mtp",strict=True)

    def test_no_model_start_in_preview_or_check(self):
        self.qwen()
        with patch.object(policy67,"native_hash",return_value="a"*64), \
             patch.object(policy67,"has_index82",return_value=True), \
             patch.object(budget67, "_snapshot", side_effect=AssertionError):
            self.launch(cfg.NATIVE82, ["--memory-plan", "-c", "262112"])
            # --memory-check implies strict. It must still reject this context.
            with self.assertRaisesRegex(ValueError, "131072"):
                self.launch(cfg.NATIVE82, ["--memory-check", "-c", "262112"])
        with patch.object(budget67, "_estimate", return_value={"gpu_est_bytes":1}), \
             patch.object(budget67, "_snapshot", return_value=((96<<30,0,94<<30,0),12<<30,32<<30)):
            self.launch(cfg.NATIVE82, ["--memory-check", "-c", "131072"])
        self.assertFalse(self.started)
        self.assertEqual(self.logs.getvalue().count("checkpoint_bytes=off"), 2)

    def test_historical_and_external_engines(self):
        self.qwen()
        for label in (cfg.NATIVE81, "external"):
            self.launch(label)
            self.assertNotIn("--cache-ram-bytes", self.started.pop()[2])
        self.assertNotIn("qwen_budget82", self.logs.getvalue())

    def test_guard_during_post(self):
        for action, started, expected in (("requested",False,503), ("job_cleanup",False,503),
                                           ("already_exited",False,502), ("requested",True,None)):
            handler = object.__new__(bridge.Handler)
            handler.command, handler.path = "POST", bridge.CHAT
            handler.headers = Mock()
            handler.headers.get.return_value = None
            handler.headers.get_all.return_value = ["Bearer key"]
            handler.connection = Mock()
            handler.server = Mock(key="key")
            handler.server.watch.stop_reason = "shared"
            handler.server.watch.stop_action = action
            def reset(*_):
                handler.started = started
                raise ConnectionResetError("PRIVATE")
            handler.forward = reset
            handler.fail = Mock()
            handler.do_GET()
            handler.server.busy.release.assert_called_once()
            if expected is None:
                handler.fail.assert_not_called()
            else:
                code, kind, message = handler.fail.call_args.args
                self.assertEqual(code, expected)
                self.assertNotIn("PRIVATE", message)
                if expected == 503:
                    self.assertEqual(kind,"memory_guard")
                    self.assertIn("4096",message)

    def test_real_http_guard_cutoff(self):
        # Real loopback, auth, translation and guard. Inject the final field
        # sample when the proxy tries to connect to the substituted child.
        args = bridge.parse(["--port","5011"])
        args.port = 0
        events = []
        child = Mock()
        child.poll.return_value = None
        with bridge.StudioServer(args, test_bridge.TOKEN) as server:
            server.watch = memory_watch._Watch(child, events.append, guard=True)
            server.live.set()
            def cutoff(*_args, **_kwargs):
                server.watch.check((13302,101151,None,None,None,4654))
                raise ConnectionResetError("PRIVATE")
            thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval":.01})
            thread.start()
            try:
                with patch.object(bridge,"connect",side_effect=cutoff), patch.object(bridge,"note"):
                    status, raw = test_bridge.fetch(server.server_port, "/completion", {"prompt":"test"})
            finally:
                server.shutdown()
                thread.join(5)
        self.assertEqual(status,503)
        self.assertEqual(json.loads(raw)["error"]["code"], "memory_guard")
        self.assertIn(b"4096", raw)
        self.assertNotIn(b"PRIVATE", raw)
        child.kill.assert_called_once()
        self.assertIn("event=memory_stop phase=chat reason=shared action=requested", events)

    def test_fast_exit(self):
        watch = Mock(stop_reason="shared", stop_action="requested")
        proc = Mock(returncode=1)
        proc.poll.return_value = 1
        with self.assertRaisesRegex(cfg.EngineMismatch,"4096"):
            bridge.wait_guarded(proc,watch)
        watch.stop_action = "already_exited"
        self.assertEqual(bridge.wait_guarded(proc,watch),1)


class Evidence(unittest.TestCase):
    def test_require_native_counters_for_checkpoint_confirmation(self):
        budget = "G82 event=qwen_budget82 requested_mib=auto selected_mib=0 floor_mib=8192 offline=0"
        plan = "G82 event=memory_plan profile=gufo-qwen4-q4 checkpoint_bytes=off"
        cache = ("schema=component-cache-v1 event=configured capacity_bytes=0 ram_cache=off "
                 "disk_capacity_bytes=0 disk_backing_bytes=0")
        table = "event=ngram_table resident=false table_bytes=11520258048 device=PRIVATE reason=PRIVATE"
        out = summarize([budget, plan, table, cache])
        self.assertTrue(out["host82"]["qwen_cache_confirmed_off"])
        self.assertNotIn("PRIVATE", json.dumps(out))
        self.assertIn(dict(event="ngram_table", resident=False, table_bytes=11520258048), out["safety"])
        for rows in ([budget,plan], [budget,cache], [budget.replace("offline=0","offline=1"),plan,cache],
                     [budget,plan,cache.split(" disk_backing")[0]], [budget,plan,cache,cache],
                     [budget,plan,cache,"event=backing_prepared committed_bytes=512"],
                     [budget,plan,cache,"schema=component-cache-v1 event=backing_grown committed_bytes=512"],
                     [budget,plan,cache,"event=backing_grown event=ignored"],
                     [budget,plan,cache.replace("off","on")], [budget,plan,cache+" ram_cache=off"],
                     [budget,plan,cache.replace("disk_capacity_bytes=0","disk_capacity_bytes=1")]):
            self.assertFalse(summarize(rows)["host82"].get("qwen_cache_confirmed_off"))
