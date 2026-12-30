"""Replays of rejected Studio requests and real staging without a GPU."""
import json
import os
import sys
import tempfile
from types import SimpleNamespace
from io import StringIO
import unittest
from unittest.mock import patch

import adapter_config as cfg
import budget67
import prefill82 as lab
import test_hip79
import test_qwen82r1


class Studio(unittest.TestCase):
    setUp = test_qwen82r1.Launch.setUp
    qwen = test_qwen82r1.Launch.qwen
    launch = test_qwen82r1.Launch.launch
    verify = test_qwen82r1.Launch.verify

    def test_bad_kv_never_echoes_values_or_starts(self):
        self.qwen()
        with self.assertRaises(ValueError) as failure:
            self.launch(cfg.NATIVE84, ["-ctk", "private", "--cache-type-v=q8_0"])
        error = str(failure.exception)
        for word in ("--cache-type-k", "--cache-type-v", "Studio", "KV", "auto", "f16"):
            self.assertIn(word, error)
        self.assertNotIn("private", error)
        self.assertFalse(self.started)

    def test_context_diagnosis_before_preflight(self):
        self.qwen()
        for value, source, actual in [(None, "default", 262144), (0, "auto", 262144),
                                       (262112, "explicit", 262112), (8191, "explicit", 8191),
                                       (131073, "explicit", 131073)]:
            flags = [] if value is None else ["-c", str(value)]
            with self.subTest(value=value), patch.object(budget67, "_snapshot", side_effect=AssertionError), \
                    self.assertRaises(ValueError) as failure:
                self.launch(cfg.NATIVE84, ["--strict-vram", *flags])
            for text in ("Qwen4 Q4", "dflash2", f"context={actual}", f"source={source}",
                         "8192..131072", "--ctx-size 131072"):
                self.assertIn(text, str(failure.exception))
        self.assertFalse(self.started)

    def test_bounds_and_q8(self):
        for profile in (2, 3):
            self.qwen(profile)
            for value in (8192, 131072):
                flags = ["--strict-vram", "-c", str(value), "-ctk", "auto", "-ctv", "f16"]
                if profile == 3 and value != 8192:
                    with self.assertRaisesRegex(ValueError, "Qwen4 Q8.*--ctx-size 8192"):
                        self.launch(cfg.NATIVE84, flags)
                    self.assertFalse(self.started)
                    continue
                with patch.object(budget67, "_estimate", return_value={"gpu_est_bytes":1}), \
                        patch.object(budget67, "_snapshot", return_value=((96<<30,0,94<<30,0),12<<30,32<<30)):
                    self.launch(cfg.NATIVE84, flags)
                self.verify(value, "dflash2", strict=True)


class Staging(unittest.TestCase):
    manifest = test_hip79.Package.manifest

    def setUp(self):
        test_hip79.Package.setUp(self)
        self.folder = self.root.parent / "isolated"
        self.folder.mkdir()
        self.program = "lab92/qwen92.exe"
        self.libs = ("rocm_kpack.dll", "amd_comgr.dll", "msvcp140.dll", "vcruntime140.dll",
                     "vcruntime140_1.dll")
        for name in (self.program, *("gufo/"+lib for lib in self.libs)):
            item = self.root / name
            item.parent.mkdir(exist_ok=True)
            item.write_bytes(name.encode())
            self.info["sha256"][name] = test_hip79.digest(name.encode())
        digest = self.info["sha256"][self.program]
        self.enterContext(patch.object(lab.labcheck92, "EXE_SHA", digest))
        self.info.update(lab92_source=lab.labcheck92.SOURCE, qwen92_exe_sha256=digest)
        self.manifest()

    def test_complete_verified_copy(self):
        result = lab.stage(self.root, self.folder, "qwen")
        self.assertEqual(result["exe"], self.info["qwen92_exe_sha256"])
        self.assertEqual({p.name for p in self.folder.iterdir()},
                         {"qwen92.exe", "amdhip64_7.dll", *self.libs})
        for name in self.libs:
            self.assertEqual((self.folder/name).read_bytes(), ("gufo/"+name).encode())
            self.assertFalse((self.root/"gufo"/name).samefile(self.folder/name))

    def failure(self, reason):
        system = SimpleNamespace(name="nt", environ={"SYSTEMROOT": str(self.root)}, pathsep=os.pathsep)
        with patch.object(lab, "ROOT", self.root), patch.object(lab, "os", system), \
                patch.object(sys, "argv", ["prefill82.py", "--lab92"]), \
                patch("builtins.input", return_value="ja"), patch.object(lab, "execute") as execute:
            self.assertEqual(lab.main(), 2)
        execute.assert_not_called()
        report, = self.adapter.glob("OwnGufo-*-Qwen92-*.json")
        data = json.loads(report.read_bytes())
        self.assertEqual(data["reason"], reason)
        self.assertEqual(data["verdict"], "fail")
        self.assertNotIn("inputs", data)
        self.assertNotIn("private", str(data))
        self.assertNotIn(str(self.root), str(data))

    def test_missing_manifest(self):
        (self.root/"manifest.json").unlink()
        self.failure("manifest_missing")

    def test_missing_operator(self):
        (self.root/self.program).unlink()
        self.failure("program_missing")

    def test_missing_library_binding(self):
        del self.info["sha256"]["gufo/vcruntime140_1.dll"]
        self.manifest()
        self.failure("vcruntime140_1_unlisted")

    def test_corrupt_library(self):
        (self.root/"gufo/amd_comgr.dll").write_bytes(b"private")
        self.failure("amd_comgr_binding")

    def test_alias_collision(self):
        self.info["sha256"]["gufo/MSVCP140.dll"] = "0"*64
        self.manifest()
        self.failure("manifest_package_path")

    def test_temp_failure(self):
        with patch.object(tempfile, "TemporaryDirectory", side_effect=PermissionError("private")):
            self.failure("temp_create_denied")

    def test_mixed_case_not_in_pinned_package(self):
        name = "gufo/msvcp140.dll"
        self.info["sha256"]["gufo/MSVCP140.dll"] = self.info["sha256"].pop(name)
        self.manifest()
        self.failure("msvcp140_unlisted")

    def test_identity_not_manifest_syntax(self):
        (self.adapter/"runtime/native84.index").unlink()
        self.failure("manifest_engine_identity")

    def test_malformed_manifest(self):
        (self.root/"manifest.json").write_bytes(b"private")
        self.failure("manifest_invalid")

    def test_wrong_version(self):
        self.info["lab92_source"] = "0"*40
        self.manifest()
        self.failure("program_version")

    def test_copy_denied(self):
        with patch.object(lab.shutil, "copyfileobj", side_effect=PermissionError("private")):
            self.failure("program_copy_denied")

    def test_tampered_program(self):
        (self.root/self.program).write_bytes(b"private")
        self.failure("program_binding")

    def test_write_failure_is_bounded_and_does_not_start(self):
        system = SimpleNamespace(name="nt")
        with patch.object(lab, "ROOT", self.root), patch.object(lab, "os", system), \
                patch.object(sys, "argv", ["prefill82.py", "--lab92"]), \
                patch("builtins.input", return_value="ja"), patch.object(lab, "stage") as stage, \
                patch.object(lab.pairs72, "replace_report", side_effect=PermissionError("private")), \
                patch.object(sys, "stdout", new_callable=StringIO) as output:
            self.assertEqual(lab.main(), 2)
        stage.assert_not_called()
        self.assertIn("report_write_denied", output.getvalue())
        self.assertNotIn("private", output.getvalue())
