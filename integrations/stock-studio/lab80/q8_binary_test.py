"""python -B lab80/q8_binary_test.py engine79.zip epilogue.zip

The symbol indices, VAs, sizes and section offsets below come from readelf
-SW and --dyn-syms -W on the pinned split object, independent of the parser.
"""
from copy import deepcopy
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import warnings
from zipfile import ZipFile

import q8_binary as q
import resources as r


class Binary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base, cls.obj = q.load(lab, q.LAB, "base/prefill.obj", "split/prefill.obj")
        cls.base = q.inspect(base, "base")
        cls.split = q.inspect(cls.obj, "split")
        cls.g79 = q.inspect(q.load(engine, q.G79, "gufo.exe")[0], "base")
        cls.elf, = r.bundles(next(r.sections(cls.obj)))

    def test_base_code_and_resources(self):
        self.assertEqual(self.g79["image_sha256"],
                         "8c313c9a4581f790378ade3f8c29f42955dead9058fa9a615456ca1ff86de7dd")
        self.assertEqual(self.g79["text_sha256"], self.base["text_sha256"])
        self.assertEqual(self.g79["kernels"], self.base["kernels"])
        for k, size in (("f32_control", 60064), ("f16_control", 62396)):
            row = self.g79["kernels"][k]
            self.assertEqual(row["size"], size)
            self.assertEqual(row["resources"]["vgpr_spill_count"], 29)

    def test_split_offsets(self):
        for key, va, size, vgpr in (("f16_add", 0x275100, 15576, 235),
                                   ("f16_other", 0x278e00, 54896, 231),
                                   ("f32_add", 0x2cf500, 13184, 220),
                                   ("f32_other", 0x2d2900, 52512, 216)):
            row = self.split["kernels"][key]
            pos = va - 0x1f500 + 0x1e500
            self.assertEqual(row["sha256"], r.sha(self.elf[pos:pos + size]))
            self.assertEqual(row["resources"]["vgpr_count"], vgpr)
            self.assertEqual(row["resources"]["vgpr_spill_count"], 0)

    def test_incomplete_or_duplicate_object(self):
        with self.assertRaisesRegex(ValueError, "missing or unexpected"):
            q.inspect(self.obj, "g80")
        with patch.object(r, "bundles", return_value=(self.elf, self.elf)):
            with self.assertRaisesRegex(ValueError, "duplicate Nano"):
                q.inspect(self.obj, "split")
        text, metadata = r.kernels(self.elf)
        row = next(item for item in metadata if item[0].startswith(q.PREFIX))
        with patch.object(r, "kernels", return_value=(text, metadata + [row])):
            with self.assertRaisesRegex(ValueError, "metadata"):
                q.inspect(self.obj, "split")

    def test_invalid_symbols(self):
        first, second = 0x15058 + 2 * 24, 0x15058 + 185 * 24
        header = 0x4f1a58 + 2 * 64
        for offset, fmt, value, why in (
                (header + 40, "I", 7, "dynsym"), (header + 56, "Q", 0, "dynsym"),
                (first, "I", 0xffffffff, "ELF name"), (first + 6, "H", 6, "Q8 function"),
                (first + 8, "Q", 0, "truncated"), (first + 16, "Q", 0, "Q8 function"),
                (first + 16, "Q", 1 << 60, "truncated"),
                (second + 8, "Q", 0x275100, "overlapping"),
                (second, "I", struct.unpack_from("<I", self.elf, first)[0], "duplicate Q8")):
            with self.subTest(offset=offset, value=value):
                data = bytearray(self.elf)
                struct.pack_into("<" + fmt, data, offset, value)
                with self.assertRaisesRegex(ValueError, why):
                    q.symbols(data)
        for data in (self.elf[:63], self.elf[:-1], self.elf.replace(b".dynsym\0", b".xxxxxx\0")):
            with self.assertRaises(ValueError):
                q.symbols(data)

    def test_missing_symbol(self):
        data = bytearray(self.elf)
        struct.pack_into("<I", data, 0x15058 + 2 * 24, 0)
        with patch.object(r, "bundles", return_value=(bytes(data),)):
            with self.assertRaisesRegex(ValueError, "inconsistent"):
                q.inspect(self.obj, "split")

    def test_inputs(self):
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            q.load(lab, "0" * 64, "base/prefill.obj")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ambiguous.zip"
            with ZipFile(path, "w") as archive, warnings.catch_warnings():
                warnings.filterwarnings("ignore", message="Duplicate name:", category=UserWarning)
                for _ in range(2):
                    archive.writestr("a", b"test")
            for name in ("a", "missing"):
                with self.assertRaisesRegex(ValueError, "archive member"):
                    q.load(path, r.sha(path.read_bytes()), name)

    def test_comparison_mutations(self):
        # Composite fixture only. Production comparison requires the third real archive.
        sample = dict(kernels=deepcopy(self.base["kernels"] | self.split["kernels"]))
        def report():
            return q.report(self.g79, self.base, self.split, sample)
        self.assertTrue(report()["all_reference_matches"])
        mutated = bytearray(self.elf)
        mutated[0x275100 - 0x1000] ^= 1
        with patch.object(r, "bundles", return_value=(bytes(mutated),)):
            sample["kernels"].update(q.inspect(self.obj, "split")["kernels"])
        sample["kernels"]["f32_control"]["resources"]["vgpr_spill_count"] += 1
        data = report()
        self.assertFalse(data["all_reference_matches"])
        checks = data["g80_comparison"]
        self.assertEqual([k for k, v in checks.items() if not v["vs_lab"]["same_code"]], ["f16_add"])
        self.assertEqual(checks["f32_control"]["vs_lab"]["resource_delta"], {"vgpr_spill_count": 1})
        self.assertEqual(checks["f16_add"]["vs_g79"]["resource_delta"]["vgpr_spill_count"], -29)
        del sample["kernels"]["f32_control"]
        with self.assertRaisesRegex(ValueError, "coverage"):
            report()


if __name__ == "__main__":
    engine, lab = map(Path, sys.argv[1:])
    unittest.main(argv=[sys.argv[0]])
