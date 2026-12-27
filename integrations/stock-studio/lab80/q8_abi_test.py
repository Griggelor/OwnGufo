"""python -B lab80/q8_abi_test.py engine79.zip engine80.zip

Mutations operate on the real decompressed G80 code object, never on disk.
"""
import json
from pathlib import Path
import struct
import sys
import unittest

import msgpack

import q8_abi as abi
import q8_binary as binary
import resources as r

G80 = "b7dc4cf94e9b48441c0f787065bb6eaf9fad1c27a8fa1e7cba4bec9c3fbd6eb4"


class Abi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        image, = binary.load(engine80, G80, "gufo.exe")
        cls.elf, = (e for s in r.sections(image) for e in r.bundles(s) if binary.PREFIX.encode() in e)

    def test_packed(self):
        snapshot = json.loads(Path(__file__).with_name("q8-abi.json").read_text(encoding="utf-8"))
        self.assertEqual(abi.GEMM_BYTES, 208)
        for version, path, digest, case, count in (("g79", engine79, binary.G79, "base", 2),
                                                   ("g80", engine80, G80, "g80", 6)):
            result = abi.inspect(path, digest, case)
            self.assertEqual(len(result["kernels"]), count)
            self.assertEqual(result, snapshot[version])
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            abi.inspect(engine80, binary.G79, "g80")
        with self.assertRaisesRegex(ValueError, "full-tile"):
            abi.check_elf(self.elf, "base")

    def test_metadata(self):
        # Pinned G80: fixed note location, equal-width MessagePack substitutions.
        start, end = 588, 588 + 86764
        raw = self.elf[start:end]
        for field, value, reason in ((".size", 216, "by_value"), (".offset", 8, "by_value"),
                                     (".offset", False, "by_value"), (".value_kind", "by_other", "by_value"),
                                     (".kernarg_segment_align", 4, "alignment"),
                                     (".kernarg_segment_size", 216, "alignment"),
                                     (".symbol", None, "binding")):
            with self.subTest(field=field, value=value):
                note = msgpack.unpackb(raw)
                row = next(k for k in note["amdhsa.kernels"]
                           if binary.names("g80").get(k[".name"]) == "f16_add")
                if field == ".symbol":
                    row[field] = row[field][:-3] + ".xx"
                elif field.startswith(".kernarg"):
                    row[field] = value
                else:
                    row[".args"][0][field] = value
                replacement = msgpack.packb(note)
                self.assertEqual(len(raw), len(replacement))
                mutated = self.elf[:start] + replacement + self.elf[end:]
                with self.assertRaisesRegex(ValueError, "f16_add: .*" + reason):
                    abi.check_elf(mutated, "g80")

    def test_descriptor(self):
        # All six actual .kd offsets. Entry +16 is relative to the descriptor VA.
        for pos in (119744, 119808, 119872, 120384, 120448, 120512):
            with self.subTest(pos=pos):
                self.assertEqual(struct.unpack_from("<I", self.elf, pos + 8)[0], 208)
                for offset, reason in ((0, "resource"), (4, "resource"), (8, "size"), (16, "entry")):
                    changed = bytearray(self.elf)
                    changed[pos + offset] ^= 8
                    with self.assertRaisesRegex(ValueError, "descriptor " + reason):
                        abi.check_elf(bytes(changed), "g80")


if __name__ == "__main__":
    engine79, engine80 = map(Path, sys.argv[1:3])
    del sys.argv[1:3]
    unittest.main()
