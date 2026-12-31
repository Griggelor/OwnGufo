"""G88 Studio launch boundary. Replace file lengths, OS counters and child only."""
from pathlib import Path
import os
import unittest
from unittest.mock import patch

import adapter_config as cfg
import budget67
import gufo_model as g
import test_qwen82r1

G = 1 << 30
FILES = {2: (24719106144, 11520258240, 240356608, 902822144),
         3: (40530169952, 21760487616, 240356608, 902822144)}


class StrictDflash(unittest.TestCase):
    setUp = test_qwen82r1.Launch.setUp
    qwen = test_qwen82r1.Launch.qwen
    launch = test_qwen82r1.Launch.launch
    verify = test_qwen82r1.Launch.verify

    def files(self, index):
        self.qwen(index)
        p = g.PROFILES[index]
        names = [p.first, p.first.replace("-00001-", "-00002-"), p.dflash, g.MMPROJ]
        sizes = dict(zip(names, FILES[index]))
        original = Path.stat

        def stat(path, **kwargs):
            result = original(path, **kwargs)
            if path.name in sizes:
                result = os.stat_result((*result[:6], sizes[path.name], *result[7:]))
            return result
        return patch.object(Path, "stat", stat), sizes

    def test_context_unchanged_to_child(self):
        for index in FILES:
            mock, _ = self.files(index)
            with mock, patch.object(budget67, "_snapshot", return_value=((96*G,0,94*G,0),12*G,32*G)):
                for value in (8192,8193,131072,131073,262112,262144,0,None):
                    with self.subTest(index=index, context=value):
                        flags = [] if value is None else ["-c", str(value)]
                        self.launch(cfg.NATIVE88, ["--strict-vram","-ctk","auto","-ctv","f16", *flags])
                        cmd = self.started[-1][2]
                        self.assertIn("--no-download", cmd)
                        self.assertIn("--dflash-model", cmd)
                        self.assertNotIn("--mtp-model", cmd)
                        self.verify(value or 262144, "dflash2", strict=True)

    def test_preflight_each_counter_and_each_file(self):
        for index in FILES:
            mock, sizes = self.files(index)
            need = sum(FILES[index]) + 20*G
            flags = ["--memory-check", "-c", "262112"]
            with mock, patch.object(budget67, "_snapshot") as snapshot:
                snapshot.return_value = ((need,0,need,0),10*G,10*G)
                self.assertEqual(self.launch(cfg.NATIVE88, flags), 0)
                for k, reason in enumerate(("dedicated", "dxgi_local", "ram", "commit")):
                    for low in (None, (need if k < 2 else 10*G)-1):
                        amounts = [need,need,10*G,10*G]
                        amounts[k] = low
                        a,b,c,d = amounts
                        snapshot.return_value = ((a,0,b,0),c,d)
                        with self.assertRaisesRegex(ValueError, reason + ("_unknown" if low is None else "_low")):
                            self.launch(cfg.NATIVE88, ["--strict-vram","-c","262112"])
                snapshot.reset_mock()
                for name in sizes:
                    with patch.dict(sizes, {name:sizes[name]+1}), self.assertRaisesRegex(ValueError, "estimate unavailable"):
                        self.launch(cfg.NATIVE88, flags)
                snapshot.assert_not_called()
            self.assertFalse(self.started)

    def test_dynamic35_split_1_requires_g85_and_matching_siblings(self):
        for index, length in ((2,25096552544),(3,41651081312)):
            mock, sizes = self.files(index)
            first = g.PROFILES[index].first
            sizes[first] = length
            need = sum(sizes.values()) + 20*G
            flags = ["--strict-vram","-c","262112"]
            with mock, patch.object(budget67, "_snapshot") as snapshot:
                with self.assertRaisesRegex(ValueError, "estimate unavailable"):
                    self.launch(cfg.NATIVE84, ["--memory-check","-c","8192"])
                for name in sizes:
                    with patch.dict(sizes, {name:sizes[name]-1}), self.assertRaisesRegex(ValueError, "estimate unavailable"):
                        self.launch(cfg.NATIVE88, flags)
                snapshot.assert_not_called()
                snapshot.return_value = ((need,0,need-1,0),10*G,10*G)
                with self.assertRaisesRegex(ValueError, "dxgi_local_low"):
                    self.launch(cfg.NATIVE88, flags)
                snapshot.return_value = ((need,0,need,0),10*G,10*G)
                self.launch(cfg.NATIVE88, flags)
                self.verify(262112, "dflash2", strict=True)
                self.assertFalse(self.started)

    def test_preview_and_no_bypass(self):
        for index in FILES:
            mock, _ = self.files(index)
            with mock, patch.object(budget67, "_snapshot", side_effect=AssertionError):
                self.launch(None, ["--memory-plan", "--strict-vram", "-c", "262112"])
                for n in (8191,262145):
                    with self.assertRaisesRegex(ValueError, "8192..262144|0 to 262144"):
                        self.launch(cfg.NATIVE88, ["--strict-vram", "-c", str(n)])
                for label in (cfg.NATIVE84,"external"):
                    with self.assertRaises(ValueError):
                        self.launch(label, ["--memory-check","-c","262112"])
                fields = budget67.offline_fields(g.resolve(self.base[1]),262144)
                self.assertEqual(fields["qwen_kv_pool_shape_bytes"], 11*(528*1024*1024 + 256))
                self.assertEqual(fields["qwen_vision_shape_bytes"], 2051*1024*1024 + 64)
        self.qwen(2, "mtp")
        with self.assertRaisesRegex(ValueError, "131072"):
            self.launch(cfg.NATIVE88, ["--strict-vram", "-c","131073","--mtp-model",str(self.root/g.PROFILES[2].mtp)])
        self.assertFalse(self.started)
