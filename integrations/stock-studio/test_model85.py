from contextlib import redirect_stdout
import hashlib
import io
import sys
from types import SimpleNamespace
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

import budget67
import gufo_model as g
import model85
import qwen80
from vision_fixture import write_projector


def pin(data):
    return len(data), hashlib.sha256(data).hexdigest()


class Integrity(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())) / "Privat Ü"
        self.home.mkdir()

    def test_pins_match_admission(self):
        for (profile, mode), (_, sizes) in budget67.QWEN.items():
            first, new = model85.FIRST[profile]
            self.assertEqual(new[0], budget67.QWEN35_FIRST[profile])
            self.assertNotEqual(first[1], new[1])
            self.assertEqual(sizes, [first[0], model85.SECOND[profile][0],
                                     model85.EXTRA[mode][0], model85.EXTRA["mmproj"][0]])

    def test_profile_and_corruption(self):
        for profile in g.PROFILES[2:]:
            first = self.home / profile.first
            second = self.home / profile.first.replace("00001-", "00002-")
            draft, proj = self.home / profile.dflash, self.home / g.MMPROJ
            for i, contents in enumerate((b"GGUFold", b"GGUFnew3.5")):
                first.write_bytes(contents)
                second.write_bytes(b"GGUFtwo")
                draft.write_bytes(b"GGUFdraft")
                write_projector(proj, nano=False)
                keys = [pin(b"GGUFold"), pin(b"GGUFnew3.5")]
                with patch.dict(model85.FIRST, {profile.name: keys}), \
                     patch.dict(model85.SECOND, {profile.name: pin(second.read_bytes())}), \
                     patch.dict(model85.EXTRA, dict(dflash2=pin(draft.read_bytes()), mmproj=pin(proj.read_bytes()))), \
                     patch.object(sys, "argv", ["model85", str(first)]), redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(model85.main(), 0)
                    self.assertIn(model85.REVISIONS[i], out.getvalue())
                    actual = model85.os.fstat
                    def different_device(fd):
                        s = actual(fd)
                        return SimpleNamespace(st_dev=s.st_dev+1, st_ino=s.st_ino, st_size=s.st_size,
                                               st_mtime_ns=s.st_mtime_ns, st_ctime_ns=s.st_ctime_ns)
                    with patch.object(model85, "os", SimpleNamespace(fstat=different_device)):
                        self.assertEqual(model85.main(), 0)
                    def changed(fd):
                        s = different_device(fd)
                        s.st_mtime_ns += len(calls)
                        calls.append(1)
                        return s
                    calls = []
                    with patch.object(model85, "os", SimpleNamespace(fstat=changed)):
                        self.assertEqual(model85.main(), 2)
                        self.assertEqual(len(calls), 2)
                    for file in (first, second, draft, proj):
                        original = file.read_bytes()
                        file.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
                        self.assertEqual(model85.main(), 2)
                        file.write_bytes(original)
                    self.assertNotIn("Privat", out.getvalue())

    def test_cancel_and_wrong_split(self):
        with patch.object(sys, "argv", ["model85"]), patch("builtins.input", return_value="nein"), \
                patch.object(model85, "resolve") as load, redirect_stdout(io.StringIO()):
            self.assertEqual(model85.main(), 0)
            load.assert_not_called()
        for name in (g.PROFILES[3].first.replace("00001-", "00002-"), "Qwen4-35B-A3B-Q8_0.gguf"):
            path = self.home / name
            path.touch()
            with self.assertRaisesRegex(ValueError, "UD-Q8_K_XL"):
                g.first_split(path)

    def test_identity_mix(self):
        report = dict(profile="gufo-qwen4-q8", draft="dflash2", engine="a"*64)
        line = "G87 engine=OwnGufo-G87-4da5cd87 sha256="+"a"*16+" profile=gufo-qwen4-q8 draft=dflash2, context=8192"
        qwen80.Evidence(report).observe(line)
        for bad in (line.replace("q8", "q4"), line.replace("dflash2", "mtp"), line+" profile=gufo-qwen4-q8"):
            with self.assertRaisesRegex(qwen80.Stop, "qwen_identity"):
                qwen80.Evidence(report).observe(bad)
