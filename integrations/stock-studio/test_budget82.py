"""Replay the G81 admission counters at the actual Studio command boundary."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from adapter_config import NATIVE81, NATIVE82, NATIVE83, NATIVE84
import budget67 as b
import test_g66

M = 1 << 20
GPU = (96 << 30, 0, 94 << 30, 0)
DATA = Path(__file__).with_name("lab87") / "field82.json"


class Policy(unittest.TestCase):
    engine = NATIVE82

    def setUp(self):
        suite = test_g66.Launch()
        suite.setUp()
        self.addCleanup(suite.doCleanups)
        self.case = suite

    def launch(self, ram, commit=64 << 30, *, label=None, options=(), expected=None, gpu=GPU):
        if label is None:
            label = self.engine
        before = len(self.case.started)
        with patch.object(b, "_snapshot", return_value=(gpu, ram, commit)) as snapshot:
            if expected:
                with self.assertRaisesRegex(ValueError, expected):
                    self.case.launch(label, options)
                self.assertEqual(len(self.case.started), before)
                return
            self.assertEqual(self.case.launch(label, options, env={"owngufo_nano_cache82":"999",
                             "OWNGUFO_NANO_CACHE82":"3456"}), 0)
            snapshot.assert_called_once()
        args, env, cmd = self.case.started[-1]
        self.assertEqual(env["OWNGUFO_STRICT_VRAM"], "1")
        self.assertNotIn("owngufo_nano_cache82", env)
        if label in (NATIVE82, NATIVE83, NATIVE84):
            self.assertEqual(env["OWNGUFO_NANO_CACHE82"], str(args.cache_ram_mib))
        else:
            self.assertNotIn("OWNGUFO_NANO_CACHE82", env)
        self.assertEqual(cmd.count("--cache-ram-bytes"), 1)
        self.assertEqual(cmd[cmd.index("--cache-ram-bytes")+1],
                         str(args.cache_ram_mib*M) if args.cache_ram_mib else "off")
        self.assertIn("--stream-experts=false", cmd)
        self.assertEqual(cmd[cmd.index("--speculative")+1], "mtp")
        self.assertFalse(any("cache-disk" in option for option in cmd))
        return args.cache_ram_mib, cmd

    def test_field_starts_at_same_context(self):
        rows = json.loads(DATA.read_text())["attempts"]
        observed = []
        for row in rows:
            if "preflight_ram_bytes" not in row:
                continue
            ram, commit = row["preflight_ram_bytes"], row["preflight_commit_bytes"]
            cap, cmd = self.launch(ram, commit, options=["-c", "262000"])
            self.assertEqual(cmd[cmd.index("--context")+1], "262000")
            self.assertIn("--mmproj", cmd)
            self.assertGreaterEqual(ram, 9728*M)
            observed.append(cap)
        self.assertEqual(observed, [1024, 0, 0, 0, 0])
        last = rows[-1]
        self.launch(last["preflight_ram_bytes"], label=NATIVE81, expected="ram_low")
        native = rows[-2]
        self.assertLess(native["host_free_bytes"], native["host_plan_bytes"] + 8192*M)
        self.assertGreaterEqual(native["host_free_bytes"], native["host_plan_bytes"] + (8192-1024)*M)
        for row in rows[:2]:
            self.assertLess(row["min_ram_free_mib"], 8192)
            self.assertGreater(row["backing_bytes"], 1024*M)

    def test_tier_boundaries_commit_and_override(self):
        for before, after, threshold in ((0, 512, 12288), (512, 1024, 12800), (1024, 2048, 13824)):
            for change, expected in ((-1, before), (0, after), (1, after)):
                for ram, commit in ((threshold*M+change, 32 << 30), (32 << 30, threshold*M+change)):
                    self.assertEqual(self.launch(ram, commit)[0], expected)
        for requested in (0, 256, 511, 512, 750, 1024, 2048):
            for free, cap in ((10800, 0), (12400, 512), (13500, 1024), (15000, 2048)):
                selected, _ = self.launch(free*M, options=["--cache-ram", str(requested)])
                self.assertEqual(selected, min(requested, cap))
        self.assertIn("event=nano_budget82 requested_mib=2048 selected_mib=0", self.case.logs.getvalue())
        self.assertIn("checkpoint_bytes=off", self.case.logs.getvalue())

    def test_sub_checkpoint_cap_does_not_request_an_impossible_pool(self):
        for requested in (1, 4, 5, 43, 44, 45, 80):
            selected, _ = self.launch(16 << 30, options=["--cache-ram-mib", str(requested)])
            self.assertEqual(selected, 0 if requested < 44 else requested)
        self.assertEqual(self.case.logs.getvalue().count("reason=too_small"), 4)

    def test_strict_at_each_gate(self):
        floor = 9728*M
        self.launch(floor-1, expected="ram_low")
        self.assertIn("event=memory_plan", self.case.logs.getvalue())
        self.assertIn("checkpoint_bytes=off", self.case.logs.getvalue())
        self.launch(floor, floor-1, expected="commit_low")
        self.launch(None, expected="ram_unknown")
        self.launch(16 << 30, None, expected="commit_unknown")
        self.launch(16 << 30, gpu=(96 << 30, 0, 70 << 30, 0), expected="dxgi_local_low")
        self.assertEqual(self.launch(floor, floor)[0], 0)
        opts = ["--cache-reserve-mib", "9216", "--cache-ram-mib", "2048"]
        self.launch(floor, options=opts, expected="ram_low")
        self.assertEqual(self.launch(floor+1024*M, options=opts)[0], 0)
        self.assertEqual(self.launch(12900*M, options=opts)[0], 0)
        self.assertEqual(self.launch(10240*M, label=NATIVE81)[0], 2048)

    def test_text_fallback_does_not_weaken_memory_policy(self):
        opts = ["--no-mmproj-auto"]
        self.launch(9728*M-1, options=opts, expected="ram_low")
        cap, cmd = self.launch(10600*M, options=opts)
        self.assertEqual(cap, 0)
        self.assertNotIn("--mmproj", cmd)
        self.assertIn("projector=off", self.case.logs.getvalue())

    def test_previews_and_checks_have_no_child(self):
        with patch.object(b, "_snapshot") as snapshot:
            self.assertEqual(self.case.launch(self.engine, ["--memory-plan"]), 0)
            snapshot.assert_not_called()
            snapshot.return_value = (GPU, 10500*M, 64 << 30)
            self.assertEqual(self.case.launch(self.engine, ["--memory-check"]), 0)
            snapshot.assert_called_once()
        self.assertFalse(self.case.started)
        self.assertIn("checkpoint_bytes=off", self.case.logs.getvalue())

    def test_diagnostics_preserve_first_cause_without_input_values(self):
        from checks.field64 import summarize
        denied = "event=capacity_plan profile=nano result=deny reason=host"
        exited = "G82 event=memory_stop phase=load reason=gpu_unknown action=already_exited"
        for rows, expected in (([denied, exited], dict(stop="native_host", counter_after_exit=True)),
                               ([exited], dict(counter_after_exit=True)),
                               (["G82 event=memory_stop phase=chat reason=ram action=requested"],
                                dict(stop="guard_ram")),
                               ([denied, denied, exited], dict(evidence="ambiguous"))):
            diag = summarize([row+" private=PRIVATE" for row in rows])
            self.assertEqual(diag["host82"], expected)
            self.assertNotIn("PRIVATE", str(diag))
            self.assertEqual(diag["chat_run_status"], "failed")

    def test_memory_message_does_not_conflate_gpu_telemetry_and_ram(self):
        import bridge
        import memory_watch
        from unittest.mock import Mock
        for reason, expected in (("ram", "RAM dropped below 8192"), ("commit", "commit dropped below 8192"),
                                 ("shared", "4096 MiB"), ("gpu_unknown", "unavailable or tripped")):
            proc = Mock()
            proc.poll.return_value = None
            watch = memory_watch._Watch(proc, lambda line: None, strict=True)
            watch.halt(reason)
            with self.assertRaisesRegex(bridge.EngineMismatch, expected):
                bridge.wait_guarded(proc, watch)
            self.assertEqual(proc.kill.call_count, 1)


class Policy83(Policy):
    engine = NATIVE83


class Policy84(Policy):
    engine = NATIVE84
