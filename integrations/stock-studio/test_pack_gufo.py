"""CPU-only safety tests for the pinned Windows ZIP packager."""

import hashlib
from pathlib import Path
import tempfile
import unittest
import zipfile

import pack_gufo


class PackGufoTests(unittest.TestCase):
    def make_zip(self, path: Path, entries: dict[str, bytes]) -> str:
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
            for name, payload in entries.items():
                zf.writestr(name, payload)
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def test_extracts_whole_archive_and_keeps_gufo_at_root(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "input.zip"
            digest = self.make_zip(archive, {
                "bundle/gufo.exe": b"exe",
                "bundle/hipblas.dll": b"runtime",
                "bundle/kernels/gfx1151.bin": b"kernel",
                "bundle/THIRD_PARTY_NOTICES.md": b"notices",
            })
            home = root / "GUFO_HOME"
            self.assertEqual(digest, pack_gufo.package_gufo(home, archive=archive, expected_sha256=digest))
            self.assertEqual(b"exe", (home / "gufo.exe").read_bytes())
            self.assertEqual(b"runtime", (home / "hipblas.dll").read_bytes())
            self.assertEqual(b"kernel", (home / "kernels/gfx1151.bin").read_bytes())
            self.assertTrue((home / "THIRD_PARTY_NOTICES.md").is_file())

    def test_rejects_bad_digest_without_creating_destination(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "input.zip"
            self.make_zip(archive, {"gufo.exe": b"exe"})
            home = root / "GUFO_HOME"
            with self.assertRaisesRegex(pack_gufo.PackagingError, "SHA-256 mismatch"):
                pack_gufo.package_gufo(home, archive=archive, expected_sha256="0" * 64)
            self.assertFalse(home.exists())

    def test_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "input.zip"
            digest = self.make_zip(archive, {"gufo.exe": b"exe", "../escaped.txt": b"bad"})
            home = root / "GUFO_HOME"
            with self.assertRaisesRegex(pack_gufo.PackagingError, "unsafe archive path"):
                pack_gufo.package_gufo(home, archive=archive, expected_sha256=digest)
            self.assertFalse((root / "escaped.txt").exists())
            self.assertFalse(home.exists())

    def test_refuses_to_replace_nonempty_gufo_home(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "input.zip"
            digest = self.make_zip(archive, {"gufo.exe": b"exe"})
            home = root / "GUFO_HOME"
            home.mkdir()
            sentinel = home / "keep.txt"
            sentinel.write_text("keep", encoding="utf-8")
            with self.assertRaisesRegex(pack_gufo.PackagingError, "not empty"):
                pack_gufo.package_gufo(home, archive=archive, expected_sha256=digest)
            self.assertEqual("keep", sentinel.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
