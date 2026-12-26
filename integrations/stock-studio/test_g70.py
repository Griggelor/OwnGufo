from contextlib import redirect_stderr, redirect_stdout
import json
import hashlib
import unittest
from unittest.mock import patch

import adapter_config as cfg
import bridge
import budget67
import probe70
import gufo_model as g
from checks.field64 import summarize
from test_flash70 import shard
import test_g66 as previous
from test_g69 import OK
from vision_fixture import write_projector


class Wave70(unittest.TestCase):
    setUp = previous.Launch.setUp
    launch = previous.Launch.launch

    def test_hash_and_complete_marker_set(self):
        for extra in (cfg.WAVE70, cfg.WAVE69 + cfg.WAVE70[:1], cfg.WAVE69 + cfg.WAVE70[1:],
                      cfg.WAVE69 + cfg.WAVE70):
            data = b" ".join(cfg.NATIVE_MARKERS + extra)
            (self.root / "gufo.exe").write_bytes(data)
            with patch.object(cfg, "native_hash", return_value=hashlib.sha256(data).hexdigest()):
                if len(extra) != 4:
                    with self.assertRaisesRegex(ValueError, "Incomplete"):
                        cfg.identity(self.root)
                else:
                    self.assertEqual(cfg.identity(self.root)[0], cfg.NATIVE70)
            with patch.object(cfg, "native_hash", return_value="0"*64), self.assertRaisesRegex(ValueError, "Unmatched"):
                cfg.identity(self.root)

    def test_default_and_explicit(self):
        with patch.object(budget67, "_snapshot", return_value=OK):
            self.launch(cfg.NATIVE70, ["-c", "8192", "--parallel", "1", "--strict-vram", "--reasoning", "off"])
            self.launch(cfg.NATIVE70)
            self.launch(cfg.NATIVE69)
        for args, env, cmd in self.started:
            self.assertTrue(args.memory_guard and args.strict_vram)
            self.assertEqual(env, {"OWNGUFO_STRICT_VRAM":"1"})
            self.assertIn("--stream-experts=false", cmd)
            self.assertIn("--mtp-model", cmd)
        self.assertEqual(self.logs.getvalue().count("joint_nano_plan=1"), 2)
        self.assertEqual(self.logs.getvalue().count("joint_nano_plan=0"), 1)

    def test_flash_metadata_is_offline_only(self):
        profile = g.PROFILES[1]
        paths = []
        for i in range(4):
            path = self.root / profile.first.replace("00001", f"{i+1:05d}")
            path.write_bytes(shard(i)[0])
            paths.append(path)
        (self.root / profile.dflash).write_bytes(b"GGUF")
        write_projector(self.root / g.MMPROJ, nano=False)
        args = ["-m", str(paths[0]), "-c", "131072", "--port", "5042"]
        with patch.object(bridge, "child") as proc, patch.object(budget67, "_snapshot") as live, \
             redirect_stderr(self.logs):
            for direct in (True, False):
                self.assertEqual(bridge.main(args + ["--memory-plan"], None, direct), 0)
                for extra in ([], ["--allow-flash-next"], ["--memory-check"]):
                    with self.assertRaisesRegex(ValueError, "paused"):
                        bridge.main(args + extra, None, direct)
            data = probe70.flash_plan(paths[0])
            self.assertEqual(data["ngram_encoded_bytes"], 1620)
            self.assertTrue(data["flash_hold"])
            paths[2].write_bytes(shard(2, kind=6)[0])
            with patch.object(probe70, "ADAPTER", self.root), redirect_stdout(self.logs), \
                 patch("sys.argv", ["probe70.py", "--flash-plan", "--model", str(paths[0])]):
                self.assertEqual(probe70.main(), 0)
            report, = self.root.glob("Flash-*.json")
            payload = report.read_text(encoding="utf-8")
            self.assertNotIn(profile.first, payload)
            result = json.loads(payload)
            self.assertEqual(result["verdict"], "offline")
            self.assertTrue(result["flash_hold"])
            self.assertEqual(result["ngram_encoded_bytes"], 1980)
            self.assertEqual(result["ngram_host_cache_payload_bytes"], 115343360)
            self.assertEqual(result["ngram_host_promotion_payload_bytes"], 115345340)
            self.assertEqual(result["device_dflash2_state_shape_bytes"], 64557056)
            self.assertEqual(result["plan_complete"], 0)
            for key in ("host_load_peak_bytes", "device_load_peak_bytes",
                        "host_prefill_peak_bytes", "device_prefill_peak_bytes",
                        "gpu_est_bytes", "ngram_resident", "native_count_error_bytes"):
                self.assertIsNone(result[key])
            self.assertEqual(bridge.main(args + ["--memory-plan"], None), 0)
            paths[2].write_bytes(shard(2, kind=6)[0][:-1])
            self.assertEqual(probe70.flash_plan(paths[0])["verdict"], "unknown")
            self.assertEqual(bridge.main(args + ["--memory-plan"], None), 0)
            proc.assert_not_called()
            live.assert_not_called()
        info = summarize(self.logs.getvalue().splitlines())["memory_plans"]
        self.assertEqual(len(info), 4)
        for plan in info[:2]:
            self.assertEqual(plan["ngram_encoded_bytes"], 1620)
            self.assertEqual(plan["weights_excluding_ngram_bytes"] + plan["ngram_encoded_bytes"], plan["weights_bytes"])
            self.assertEqual(plan["ngram_host_if_resident_bytes"], 1620)
            self.assertEqual(plan["flash_hold"], 1)
            self.assertEqual(plan["draft"], "dflash2")
        self.assertEqual(info[2]["ngram_ggml_type"], 6)
        self.assertEqual(info[2]["ngram_encoded_bytes"], 1980)
        self.assertEqual(info[2]["device_dflash2_state_shape_bytes"], 64557056)
        self.assertEqual(info[2]["device_target_kv_shape_bytes"], 3221225472)
        self.assertEqual(info[2]["plan_complete"], 0)
        self.assertEqual(info[2]["flash_hold"], 1)
        self.assertNotIn("ngram_encoded_bytes", info[3])
        self.assertNotIn("weights_excluding_ngram_bytes", info[3])
