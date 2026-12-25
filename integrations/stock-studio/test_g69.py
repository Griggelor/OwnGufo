"""Integration with the production adapter entry point and synthetic budget snapshots."""
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import adapter_config as cfg
import budget67
import gufo_model as g
from checks.field64 import summarize
import test_g66 as previous
from vision_fixture import write_projector

G = 1 << 30
OK = ((96*G, G, 93*G, 0), 17*G, 22*G)
Q4_MTP = (24719106144, 11520258240, 2006805984, 902822144)


class Wave69(unittest.TestCase):
    setUp = previous.Launch.setUp
    launch = previous.Launch.launch

    def test_native_identification_requires_both_features_and_digest(self):
        for extra in ((), cfg.WAVE69[:1], cfg.WAVE69[1:], cfg.WAVE69):
            data = b" ".join(cfg.NATIVE_MARKERS + extra)
            (self.root / "gufo.exe").write_bytes(data)
            with patch.object(cfg, "native_hash", return_value=hashlib.sha256(data).hexdigest()):
                if len(extra) == 1:
                    with self.assertRaisesRegex(ValueError, "Incomplete"):
                        cfg.identity(self.root)
                else:
                    self.assertEqual(cfg.identity(self.root)[0], cfg.NATIVE69 if extra else cfg.NATIVE68)
            with patch.object(cfg, "native_hash", return_value="0"*64), self.assertRaisesRegex(ValueError, "Unmatched"):
                cfg.identity(self.root)

    def test_nano_defaults_and_block_missing_gpu(self):
        with patch.object(budget67, "_snapshot", return_value=OK):
            self.launch(cfg.NATIVE69, [], {"OWNGUFO_STRICT_VRAM":"0"})
        a, env, cmd = self.started.pop()
        self.assertEqual(env, {"OWNGUFO_STRICT_VRAM":"1"})
        self.assertTrue(a.strict_vram and a.memory_guard)
        self.assertIn("--no-download", cmd)
        self.assertIn("--stream-experts=false", cmd)
        self.assertIn("--mtp-model", cmd)
        self.assertIn("nano_wait_check=1 qwen_need=1 attention_update=1", self.logs.getvalue())
        self.assertIn("engine=fixed policy=engine fix=present", self.logs.getvalue())
        with patch.object(budget67, "_snapshot", return_value=((None,)*4, *OK[1:])):
            with self.assertRaisesRegex(ValueError, "dedicated_unknown"):
                self.launch(cfg.NATIVE69)
        for option in ("--expert-mode=auto", "--expert-mode=stream", "--cache-ram=2049"):
            with self.assertRaises(ValueError):
                self.launch(cfg.NATIVE69, [option])
        self.assertFalse(self.started)

    def qwen(self):
        p = g.PROFILES[2]
        for name in (p.first, p.first.replace("-00001-", "-00002-"), p.mtp):
            (self.root / name).write_bytes(b"GGUF")
        write_projector(self.root / g.MMPROJ, nano=False)
        self.base[1] = str(self.root / p.first)
        return p

    def test_qwen_explicit_only_and_no_drafter_change(self):
        profile = self.qwen()
        flags = ["--strict-vram", "-c", "131072"]
        for label in (cfg.NATIVE68, cfg.STOCK67, "external"):
            with self.assertRaisesRegex(ValueError, "G69"):
                self.launch(label, flags)
        for n in (8191,131073,262144):
            with self.assertRaisesRegex(ValueError, "131072"):
                self.launch(cfg.NATIVE69, ["--strict-vram", "-c", str(n)])
        with self.assertRaisesRegex(ValueError, "estimate unavailable"):
            self.launch(cfg.NATIVE69, flags)
        (self.root / profile.dflash).write_bytes(b"GGUF")
        with self.assertRaisesRegex(ValueError, "MTP"):
            self.launch(cfg.NATIVE69, flags)
        self.assertFalse(self.started)
        self.launch(cfg.NATIVE69)
        a, env, cmd = self.started.pop()
        self.assertTrue(a.memory_guard and not a.strict_vram)
        self.assertNotIn("OWNGUFO_STRICT_VRAM", env)
        self.assertIn("--dflash-model", cmd)
        self.assertIn("--no-download", cmd)
        self.assertNotIn("--mtp-model", cmd)

    def test_qwen_budget_boundaries_and_launch(self):
        profile = self.qwen()
        parts = g.resolve(self.base[1])
        def estimate(sizes):
            with patch.object(Path, "stat", side_effect=[SimpleNamespace(st_size=n) for n in sizes]):
                return budget67._estimate(parts, 131072)
        for i in range(4):
            sizes = list(Q4_MTP)
            sizes[i] += 1
            self.assertIsNone(estimate(sizes)["gpu_est_bytes"])
        fields = estimate(Q4_MTP)
        required = sum(Q4_MTP) + 20*G
        self.assertEqual(fields["gpu_est_bytes"], required - 4*G)
        with patch.object(budget67, "_estimate", return_value=fields):
            for delta in (-1, 0):
                with patch.object(budget67, "_snapshot", return_value=((required+delta,0,93*G,0), *OK[1:])):
                    flags = ["--strict-vram", "-c", "131072", "--mtp-model", str(self.root / profile.mtp)]
                    if delta:
                        with self.assertRaisesRegex(ValueError, "dedicated_low"):
                            self.launch(cfg.NATIVE69, flags)
                        self.assertFalse(self.started)
                    else:
                        self.launch(cfg.NATIVE69, flags)
        a, env, cmd = self.started.pop()
        self.assertEqual(env["OWNGUFO_STRICT_VRAM"], "1")
        self.assertEqual(a.ctx_size, 131072)
        self.assertIn("--mtp-model", cmd)
        self.assertFalse(any(f.startswith("--stream-experts") for f in cmd))
        self.assertNotIn("Estimated GPU context limit", self.logs.getvalue())

    def test_qwen_safety_is_not_residency(self):
        r = summarize(["event=qwen_plan result=allow gpu_bytes=21000000000 host_bytes=110 private=secret",
                       "event=strict_vram phase=qwen_plan result=deny", "event=qwen_plan result=deny reason=host"])
        self.assertEqual(r["actual_placement"], "unknown")
        self.assertEqual(r["chat_run_status"], "failed")
        self.assertEqual(r["safety"][0]["gpu_bytes"], 21000000000)
        self.assertEqual(r["safety"][2]["reason"], "host")
        self.assertNotIn("secret", json.dumps(r))


class SampledPeaks(unittest.TestCase):
    def test_short_shared_spike_and_late_loss_survive_log_filter(self):
        from memory_watch import _Watch
        lines = []
        w = _Watch(SimpleNamespace(pid=4321), lines.append, guard=True)
        for t, shared in enumerate((3510, 3980, 3520, None)):
            w.record("chat", (10240, 10000, 50, 20, 73110, shared), t)
        w.record("idle", (9200, 8700, 10, 5, 72000, 3451), 4)
        w.flush_window()
        w.flush_window()
        w.emit("idle", w.extrema, summary=True)
        report = summarize(lines)
        self.assertEqual(report["memory_logged"]["chat"]["max_gpu_shared_mib"], 3510)
        chat = report["memory_sampled"]["chat"]
        self.assertEqual(chat["max_gpu_shared_mib"], 3980)
        self.assertEqual((chat["samples"], chat["gpu_pairs"]), (4,3))
        self.assertEqual(report["memory_sampled"]["idle"]["samples"], 1)
        self.assertEqual(report["memory_summary"][0]["max_gpu_shared_mib"], 3980)
        self.assertNotIn("4321", json.dumps(report))

    def test_repeated_phases_and_missing_values(self):
        lines = ["event=memory_window phase=chat samples=5 gpu_pairs=4 min_ram_free_mib=9100 max_gpu_shared_mib=10",
                 "event=memory_window phase=chat samples=3 gpu_pairs=3 min_ram_free_mib=9900 max_gpu_shared_mib=440",
                 "event=memory_window phase=secret samples=6 gpu_pairs=5",
                 "event=memory_window phase=ready samples=1 gpu_pairs=3",
                 "event=memory_window phase=idle samples=5 gpu_pairs=0 max_gpu_shared_mib=unknown",
                 "event=memory_summary phase=idle samples=13 max_gpu_shared_mib=440 path=private"]
        r = summarize(lines)
        self.assertEqual(r["memory_sampled"], {
            "chat": dict(samples=8, gpu_pairs=7, min_ram_free_mib=9100, max_gpu_shared_mib=440),
            "idle": dict(samples=5, gpu_pairs=0)})
        self.assertNotRegex(json.dumps(r), "secret|private")
