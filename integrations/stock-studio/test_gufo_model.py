import tempfile
import unittest
from pathlib import Path

import gufo_model as g
from vision_fixture import write_projector


class ModelTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.weights = self.root / "UD-Q4_K_XL"
        self.weights.mkdir()
        for path in (self.weights / g.MODEL, self.weights / g.SECOND,
                     self.root / g.MTP, self.root / g.MMPROJ):
            path.write_bytes(b"GGUF")
        write_projector(self.root / g.MMPROJ)

    def test_resolve_directory_and_command(self):
        parts = g.resolve(str(self.root))
        self.assertEqual(parts.model, self.weights / g.MODEL)
        self.assertEqual(parts.draft, self.root / g.MTP)
        self.assertEqual(parts.mmproj, self.root / g.MMPROJ)
        argv = g.command("C:/Program Files/Gufo/gufo.exe", parts, 9010, "nano", 262144)
        self.assertEqual(argv, ["C:/Program Files/Gufo/gufo.exe", "serve", "--host", "127.0.0.1", "--port", "9010", "llm", "--model", str(parts.model), "--served-model-name", "nano", "--sessions", "1", "--context", "262144", "--speculative", "mtp", "--mtp-model", str(parts.draft), "--mmproj", str(parts.mmproj)])

    def test_switch_like_alias_stays_one_value(self):
        parts = g.resolve(self.root)
        for alias in ("--help", "--port", "-a", "--speculative=off"):
            cmd = g.command("gufo.exe", parts, 9010, alias, 8192)
            self.assertIn("--served-model-name=" + alias, cmd)
            self.assertEqual(cmd.count("--port"), 1)
            self.assertEqual(cmd.count("--speculative"), 1)

    def test_missing_split_and_wrong_model(self):
        (self.weights / g.SECOND).unlink()
        with self.assertRaisesRegex(ValueError, "Second"):
            g.resolve(str(self.weights / g.MODEL))
        with self.assertRaisesRegex(ValueError, "first"):
            g.resolve(str(self.root / g.MTP))

    def test_missing_sidecar_and_explicit_override(self):
        (self.root / g.MTP).unlink()
        with self.assertRaisesRegex(ValueError, "Missing MTP"):
            g.resolve(str(self.weights / g.MODEL))
        custom = self.root / "custom.gguf"
        custom.write_bytes(b"GGUF")
        self.assertEqual(g.resolve(str(self.weights), mtp_model=str(custom)).draft, custom)
        with self.assertRaisesRegex(ValueError, "existing GGUF"):
            g.resolve(str(self.weights), mtp_model=str(custom), mmproj=str(self.root / "missing.gguf"))

    def test_ambiguous_sidecar_needs_override(self):
        sibling = self.root / "vision"
        sibling.mkdir()
        (sibling / g.MMPROJ).write_bytes(b"GGUF")
        with self.assertRaisesRegex(ValueError, "Ambiguous vision"):
            g.resolve(str(self.weights))
        self.assertEqual(g.resolve(str(self.weights), mmproj=str(self.root / g.MMPROJ)).mmproj, self.root / g.MMPROJ)

    def test_isolation_and_header(self):
        other = self.root / "unrelated-model"
        other.mkdir()
        (self.root / g.MMPROJ).rename(other / g.MMPROJ)
        with self.assertRaisesRegex(ValueError, "Missing vision"):
            g.resolve(str(self.weights))
        (self.root / g.MMPROJ).write_bytes(b"broken")
        with self.assertRaisesRegex(ValueError, "header"):
            g.resolve(str(self.weights))

    def test_studio_f16_replaced_by_one_local_bf16(self):
        f16 = self.root / "mmproj-F16.gguf"
        write_projector(f16, dtype=1)
        parts = g.resolve(self.weights, mmproj=f16, studio=True)
        self.assertTrue(parts.projector_replaced)
        self.assertEqual(parts.mmproj, self.root / g.MMPROJ)
        self.assertNotIn(str(f16), g.command("gufo.exe", parts, 9010, "nano", 262144))
        with self.assertRaisesRegex(ValueError, "F16 vision"):
            g.resolve(self.weights, mmproj=f16)
        custom = self.root / "custom.gguf"
        f16.rename(custom)
        with self.assertRaisesRegex(ValueError, "F16 vision"):
            g.resolve(self.weights, mmproj=custom, studio=True)
        write_projector(custom)
        self.assertEqual(g.resolve(self.weights, mmproj=custom, studio=True).mmproj, custom)

    def test_no_guessing_or_renaming(self):
        f16 = self.root / "mmproj-F16.gguf"
        write_projector(f16, dtype=1)
        bf16 = self.root / g.MMPROJ
        bf16.unlink()
        with self.assertRaisesRegex(ValueError, "mmproj-BF16"):
            g.resolve(self.weights, mmproj=f16, studio=True)
        write_projector(bf16, dtype=1)
        with self.assertRaisesRegex(ValueError, "F16 vision"):
            g.resolve(self.weights, mmproj=f16, studio=True)
        write_projector(bf16, nano=False)
        with self.assertRaisesRegex(ValueError, "header"):
            g.resolve(self.weights)
        write_projector(bf16, shape=(2048, 1024))
        with self.assertRaisesRegex(ValueError, "shape"):
            g.resolve(self.weights)
        write_projector(bf16)
        (self.root / "vision").mkdir()
        write_projector(self.root / "vision" / g.MMPROJ)
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            g.resolve(self.weights, mmproj=f16, studio=True)

    def test_truncated_or_oversized_headers(self):
        p = self.root / g.MMPROJ
        for data in [b"GGUF", b"GGUF" + bytes([3, 0, 0, 0]) + b"\xff" * 24]:
            p.write_bytes(data)
            with self.assertRaisesRegex(ValueError, "header"):
                g.resolve(self.weights)
        write_projector(p)
        with p.open("r+b") as f:
            f.truncate(1024)
        with self.assertRaisesRegex(ValueError, "header"):
            g.resolve(self.weights)

    def test_invalid_command_inputs(self):
        parts = g.resolve(str(self.weights))
        for port, alias, context in [(0, "nano", 1), (65536, "nano", 1), (True, "nano", 1), (1, "", 1), (1, "nano", 0), (1, "nano", True)]:
            with self.subTest(port=port, alias=alias, context=context), self.assertRaises(ValueError):
                g.command("gufo.exe", parts, port, alias, context)

    def test_qwen_profiles(self):
        for profile in g.PROFILES[1:]:
            with self.subTest(model=profile.name):
                repo = self.root / profile.name
                weights = repo / profile.quant
                weights.mkdir(parents=True)
                count = 4 if profile.name == "gufo-flash-next" else 2
                for i in range(1, count+1):
                    (weights / profile.first.replace("00001", f"{i:05d}")).write_bytes(b"GGUF")
                write_projector(repo / g.MMPROJ, nano=False)
                (repo / profile.dflash).write_bytes(b"GGUF")
                if profile.mtp:
                    (repo / "MTP").mkdir()
                    mtp = repo / "MTP" / profile.mtp
                    mtp.write_bytes(b"GGUF")
                    self.assertEqual(g.resolve(repo, mtp_model=mtp).mode, "mtp")
                else:
                    with self.assertRaisesRegex(ValueError, "not supported"):
                        g.resolve(repo, mtp_model=self.root / g.MTP)
                parts = g.resolve(repo)
                self.assertEqual(parts.mode, "dflash2")
                self.assertEqual(parts.draft, repo / profile.dflash)
                self.assertIn("--dflash-model", g.command("gufo.exe", parts, 9010, "q", 16384))
                (weights / profile.first.replace("00001", f"{count:05d}")).unlink()
                with self.assertRaisesRegex(ValueError, "existing GGUF"):
                    g.resolve(repo)


if __name__ == "__main__":
    unittest.main()
