"""Model-free G73 identity, archive assembly, marker and pin validation."""
from contextlib import redirect_stdout
import hashlib
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import adapter_config as cfg
import assemble67 as package
from pack_gufo import PackagingError


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Native73(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = self.home = Path(tmp.name)
        self.exe = home / "gufo.exe"
        self.pin = home / "native68.sha256"
        self.index = home / "native73.index"
        self.dll = home / "amdhip64_7.dll"
        self.dll.write_bytes(b"runtime")
        (home / "hip71.sha256").write_text(sha(b"runtime"), encoding="ascii")
        self.binary = b"engine|" + b"|".join(reversed(cfg.STRICT73))
        self.install(self.binary)
        self.index.write_text(cfg.marker_offsets(self.binary, 73), encoding="ascii")
        self.enterContext(patch.object(cfg, "__file__", str(home / "adapter_config.py")))

    def install(self, data):
        self.exe.write_bytes(data)
        self.pin.write_text(sha(data), encoding="ascii")

    def test_identity_index_and_scan(self):
        self.assertIn(cfg.NATIVE73, cfg.CAPACITY)
        self.assertIn(cfg.NATIVE73, cfg.PINNED)
        for indexed in (True, False):
            if not indexed:
                self.index.unlink()
            self.assertEqual(cfg.identity(self.home), ("OwnGufo-G73-4da5cd87", sha(self.binary)))
            for path in (self.exe, self.pin, self.dll, self.home / "hip71.sha256"):
                with self.subTest(path=path.name, indexed=indexed):
                    data = path.read_bytes()
                    path.write_bytes(data + b"x")
                    with self.assertRaises(ValueError):
                        cfg.identity(self.home)
                    path.write_bytes(data)

    def test_index_downgrade_and_bad_offsets(self):
        old = cfg.marker_offsets(self.binary, 72)
        for bad in (old, "1 " * 300, "0", "outside", self.index.read_text() + " 1"):
            self.index.write_text(bad, encoding="ascii")
            with self.assertRaisesRegex(ValueError, "G73 engine index"):
                cfg.identity(self.home)
        self.index.unlink()
        (self.home / "native72.index").write_text(old, encoding="ascii")
        with self.assertRaisesRegex(ValueError, "conflicts"):
            cfg.identity(self.home)

    def test_every_marker_required_even_with_matching_hash(self):
        self.index.unlink()
        for key in cfg.STRICT73:
            with self.subTest(key=key):
                self.install(self.binary.replace(key, b""))
                with self.assertRaisesRegex(ValueError, "Incomplete"):
                    cfg.identity(self.home)


class Assembly73(unittest.TestCase):
    generation = 73
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = "a" * 40
        self.overlay = "b" * 40
        self.engine = self.root / "engine.zip"
        self.adapter = self.root / "adapter.zip"
        self.full = self.root / "full.zip"
        self.dist = self.root / "dist"
        src = Path(package.__file__).parent
        stage = self.root / "stage"
        rt = stage / "Adapter/runtime"
        rt.mkdir(parents=True)
        for item in package.MODULES:
            (rt / item).write_bytes((src / item).read_bytes())
        for item in (*package.LAUNCHERS, "README.md", "host.cpp"):
            (rt.parent / item).write_bytes((src / item).read_bytes())
        (rt.parent / "diagnose.py").write_bytes((src / "checks/field64.py").read_bytes())
        for item in package.HOSTS:
            (rt.parent / item).write_bytes(b"host")
        info = dict(adapter="G80", engine=None, runtime_sha256=package.PY_SHA,
                    sha256=package.hashes(stage), source=self.source)
        with ZipFile(self.adapter, "x") as z:
            z.writestr("manifest.json", json.dumps(info))
            for name in info["sha256"]:
                z.write(stage / name, name)
        files = {path: b"x" for path in ("gufo.lib", "tests/test", "hipblaslt/a", "rocblas/a",
                                        "npu/a", "hipblas.dll", "rocm_kpack.dll")}
        for name in ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md"):
            files["share/licenses/gufo/" + name] = b"license"
        files["gufo.exe"] = b"|".join(getattr(cfg, f"STRICT{self.generation}"))
        files["amdhip64_7.dll"] = b"runtime"
        files["runtime-libraries.txt"] = b"hipblas.dll"
        with ZipFile(self.engine, "x") as z:
            for name, data in files.items():
                z.writestr(name, data)
            z.writestr("bundle-manifest.txt", "".join(f"{len(v)}\t{k}\n" for k,v in files.items()))
        self.pin = dict(sha256=package.digest(self.engine), hip_sha256=sha(b"runtime"),
                        source=self.overlay, generation=self.generation, native=True)
        if self.generation >= 79:
            self.control = self.engine.with_name("reference.zip")
            with ZipFile(self.control, "x") as z:
                z.writestr("amdhip64_7.dll", b"reference")
            self.pin.update(exe_sha256=sha(files["gufo.exe"]), reference_sha256=sha(b"reference"), reference_zip_sha256=package.digest(self.control))

    def assemble(self, archive_sha=None):
        original = Path.read_bytes
        def read(path):
            if path.name == "engine67.json":
                return json.dumps(self.pin).encode()
            return original(path)
        with patch.object(Path, "read_bytes", read), redirect_stdout(StringIO()):
            package.assemble(self.adapter, self.engine, self.dist, self.full, self.source,
                             archive_sha or package.digest(self.engine), f"{self.generation}:" + self.overlay)

    def test_unpack_and_recognize_assembled_zip(self):
        self.assemble()
        root = self.root / "unpacked"
        with ZipFile(self.full) as z:
            z.extractall(root)
        info = json.loads((root / "manifest.json").read_bytes())
        self.assertEqual(info["sha256"], package.hashes(root))
        self.assertEqual(info["native_generation"], self.generation)
        self.assertTrue(info["engine"].endswith("4da5cd873eee8af0baa9ff267770fa9ea1119518"))
        rt = root / "Adapter/runtime"
        self.assertTrue((rt / f"native{self.generation}.index").is_file())
        with patch.object(cfg, "__file__", str(rt / "adapter_config.py")):
            self.assertEqual(cfg.identity(root / "gufo"), (getattr(cfg, f"NATIVE{self.generation}"), info["engine_exe_sha256"]))

    def test_independent_comparison(self):
        from checks.archive73 import audit
        self.assemble()
        with redirect_stdout(StringIO()):
            audit(self.full, self.engine, self.source, self.pin)
        path = self.root / "stale.zip"
        with ZipFile(self.full) as z, ZipFile(path, "x") as new:
            manifest = json.loads(z.read("manifest.json"))
            for item in z.namelist():
                if item == "manifest.json":
                    continue
                raw = z.read(item)
                if item == "gufo/hipblas.dll":
                    raw += b"drift"
                    manifest["sha256"][item] = sha(raw)
                new.writestr(item, raw)
            new.writestr("manifest.json", json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "native drift"):
            audit(path, self.engine, self.source, self.pin)

    def test_wrong_archive_hash(self):
        with self.assertRaisesRegex(PackagingError, "SHA-256 mismatch"):
            self.assemble("0" * 64)
        self.assertFalse(self.full.exists())

    def test_wrong_pin(self):
        for key, value in (("native", False), ("generation", 72), ("source", "f" * 40),
                           ("sha256", "0" * 64), ("hip_sha256", "0" * 64)):
            self.dist = self.root / ("bad-" + key)
            with self.subTest(key=key), patch.dict(self.pin, {key: value}):
                with self.assertRaisesRegex(ValueError, f"Unverified G{self.generation}"):
                    self.assemble()
                self.assertFalse(self.full.exists())

    def test_new_markers_cannot_enter_legacy_package(self):
        with self.assertRaisesRegex(ValueError, "Wrong generation"):
            package.stage_engine(self.engine, self.dist, self.pin["sha256"], 72)


class Assembly79(Assembly73):
    generation = 79

    def test_foreign_exe_pin(self):
        self.pin["exe_sha256"] = sha(b"different engine")
        with self.assertRaisesRegex(ValueError, f"Unverified G{self.generation} executable"):
            self.assemble()
        self.assertFalse(self.full.exists())

    def test_control_dll_cannot_be_substituted(self):
        self.pin["reference_sha256"] = sha(b"runtime")
        with self.assertRaisesRegex(ValueError, "Unexpected HIP control"):
            self.assemble()
        self.assertFalse(self.full.exists())

    def test_control_zip_bound(self):
        self.control.write_bytes(b"stale")
        with self.assertRaisesRegex(ValueError, "reference archive"):
            self.assemble()
        self.assertFalse(self.full.exists())

    def test_no_downgrade(self):
        self.assemble()
        rt = self.dist / "Adapter/runtime"
        home = self.dist / "gufo"
        (rt / f"native{self.generation}.index").unlink()
        with patch.object(cfg, "__file__", str(rt / "adapter_config.py")):
            with self.assertRaisesRegex(ValueError, f"G{self.generation} engine index"):
                cfg.identity(home)
            (rt / "native73.index").write_text(cfg.marker_offsets((home / "gufo.exe").read_bytes(), 73))
            with self.assertRaisesRegex(ValueError, "G73 engine index conflicts"):
                cfg.identity(home)


class Assembly80(Assembly79):
    generation = 80

    def test_strict_g79_downgrade_and_corrupt_index(self):
        self.assemble()
        rt = self.dist / "Adapter/runtime"
        home = self.dist / "gufo"
        index = rt / "native80.index"
        exe = (home / "gufo.exe").read_bytes()
        with patch.object(cfg, "__file__", str(rt / "adapter_config.py")):
            for marker in cfg.WAVE80:
                with self.assertRaisesRegex(ValueError, "Incomplete G80"):
                    cfg.marker_offsets(exe.replace(marker, b""), 80)
            index.write_text(cfg.marker_offsets(exe, 79))
            with self.assertRaisesRegex(ValueError, "Invalid G80 engine index"):
                cfg.identity(home)
            index.rename(rt / "native79.index")
            with self.assertRaisesRegex(ValueError, "G79 engine index conflicts"):
                cfg.identity(home)
            with self.assertRaisesRegex(ValueError, "Wrong generation"):
                package.stage_engine(self.engine, self.root / "wrong", self.pin["sha256"], 79)
