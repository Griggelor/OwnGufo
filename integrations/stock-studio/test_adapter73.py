"""Model-free G73–G88 identity, archive assembly, marker and pin validation."""
from contextlib import redirect_stdout
import hashlib
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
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

    def test_one_new_marker_cannot_hide_behind_an_older_index(self):
        self.index.unlink()
        for generation in (72, 73, 79, 80, 81, 82, 83, 84, 85, 86, 87):
            index = self.home / f"native{generation}.index"
            old = b"|".join(cfg.INDEXED[generation])
            index.write_text(cfg.marker_offsets(old, generation), encoding="ascii")
            for marker in (cfg.WAVE82 if generation < 82 else ()) + (cfg.WAVE87 if generation < 87 else ()) + cfg.WAVE88:
                with self.subTest(generation=generation, marker=marker):
                    self.install(old + b"|" + marker)
                    with self.assertRaisesRegex(ValueError, f"G{generation} engine index conflicts"):
                        cfg.identity(self.home)
            index.unlink()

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
        info = dict(adapter="G88", package_version="G89", engine=None, runtime_sha256=package.PY_SHA,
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

        if self.generation >= 81:
            self.lab = self.engine.with_name("lab82.zip")
            with ZipFile(self.lab, "x") as z:
                z.writestr("prefill82.exe", b"lab")
            self.pin.update(lab82_exe_sha256=sha(b"lab"), lab82_source="c"*40,
                            lab82_zip_sha256=package.digest(self.lab))

            self.operators = self.engine.with_name("lab83.zip")
            with ZipFile(self.operators, "x") as z:
                z.writestr("mtp83.exe", b"mtp")
                z.writestr("compact83.exe", b"compact")
            self.pin.update(mtp83_exe_sha256=sha(b"mtp"), compact83_exe_sha256=sha(b"compact"),
                            lab83_source="d"*40, lab83_zip_sha256=package.digest(self.operators))

            self.reuse = self.engine.with_name("lab84.zip")
            with ZipFile(self.reuse, "x") as z:
                z.writestr("reuse84.exe", b"reuse")
            self.pin.update(reuse84_exe_sha256=sha(b"reuse"), lab84_source="e"*40,
                            lab84_zip_sha256=package.digest(self.reuse))
            self.held = self.engine.with_name("lab85.zip")
            with ZipFile(self.held, "x") as z:
                z.writestr("held85.exe", b"held")
            self.pin.update(held85_exe_sha256=sha(b"held"), lab85_source="f"*40,
                            lab85_zip_sha256=package.digest(self.held))

            self.short = self.engine.with_name("lab86.zip")
            with ZipFile(self.short, "x") as z:
                z.writestr("short86.exe", b"short")
            self.pin.update(short86_exe_sha256=sha(b"short"), lab86_source="1"*40,
                            lab86_zip_sha256=package.digest(self.short))
            self.vram = self.engine.with_name("lab88.zip")
            with ZipFile(self.vram, "x") as z:
                z.writestr("vram88.exe", b"vram")
            self.pin.update(vram88_exe_sha256=sha(b"vram"), lab88_source="1"*40,
                            lab88_zip_sha256=package.digest(self.vram))

            self.paths = self.engine.with_name("lab90.zip")
            with ZipFile(self.paths, "x") as z:
                z.writestr("paths90.exe", b"paths")
            self.pin.update(paths90_exe_sha256=sha(b"paths"), lab90_source="1"*40,
                            lab90_zip_sha256=package.digest(self.paths))
            self.dense = self.engine.with_name("lab92.zip")
            with ZipFile(self.dense, "x") as z:
                z.writestr("qwen92.exe", b"dense")
            self.pin.update(qwen92_exe_sha256=sha(b"dense"), lab92_source="2"*40,
                            lab92_zip_sha256=package.digest(self.dense))

        if self.generation >= 87:
            self.head = self.engine.with_name("lab96.zip")
            with ZipFile(self.head, "x") as z:
                z.writestr("head96.exe", b"verify")
            self.pin.update(head96_exe_sha256=sha(b"verify"), lab96_source="3"*40,
                            lab96_zip_sha256=package.digest(self.head))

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

    def test_cannot_relabel_g80_as_g81(self):
        with self.assertRaisesRegex(ValueError, "Wrong generation"):
            package.stage_engine(self.engine, self.root / "wrong", self.pin["sha256"], 81)
        self.assemble()
        rt = self.dist / "Adapter/runtime"
        (rt / "native80.index").rename(rt / "native81.index")
        with patch.object(cfg, "__file__", str(rt / "adapter_config.py")):
            with self.assertRaisesRegex(ValueError, "Invalid G81 engine index"):
                cfg.identity(self.dist / "gufo")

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


class LabAssembly:

    def test_reject_unbound_operator(self):
        self.pin["lab82_exe_sha256"] = sha(b"other")
        with self.assertRaisesRegex((PackagingError,ValueError),"Unexpected prefill executable"):
            self.assemble()

    def test_reject_extra_operator_members(self):
        with ZipFile(self.lab, "a") as z:
            z.writestr("amdhip64_7.dll", b"wrong")
        self.pin["lab82_zip_sha256"] = package.digest(self.lab)
        with self.assertRaisesRegex((PackagingError,ValueError),"Unexpected prefill contents"):
            self.assemble()

    def test_wrong_lab83_zip(self):
        self.pin["lab83_zip_sha256"] = sha(b"other")
        with self.assertRaisesRegex((PackagingError,ValueError),"Unexpected lab83 archive"):
            self.assemble()

    def test_wrong_mtp83(self):
        self.pin["mtp83_exe_sha256"] = self.pin["compact83_exe_sha256"]
        with self.assertRaisesRegex((PackagingError,ValueError),"Unexpected lab83 executable"):
            self.assemble()

    def test_wrong_compact83(self):
        self.pin["compact83_exe_sha256"] = self.pin["mtp83_exe_sha256"]
        with self.assertRaisesRegex((PackagingError,ValueError),"Unexpected lab83 executable"):
            self.assemble()

    def test_reject_extra_lab83_members(self):
        with ZipFile(self.operators, "a") as z:
            z.writestr("amdhip64_7.dll", b"wrong")
        self.pin["lab83_zip_sha256"] = package.digest(self.operators)
        with self.assertRaisesRegex((PackagingError,ValueError),"Unexpected lab83 contents"):
            self.assemble()

    def test_unbound_reuse84_archive(self):
        self.pin["lab84_zip_sha256"] = sha(b"other")
        with self.assertRaisesRegex((PackagingError,ValueError),"Unexpected lab84 archive"):
            self.assemble()

    def test_wrong_reuse84(self):
        self.pin["reuse84_exe_sha256"] = self.pin["mtp83_exe_sha256"]
        with self.assertRaisesRegex((PackagingError,ValueError),"Unexpected lab84 executable"):
            self.assemble()

    def test_reject_extra_lab84_members(self):
        with ZipFile(self.reuse, "a") as z:
            z.writestr("extra.exe", b"extra")
        self.pin["lab84_zip_sha256"] = package.digest(self.reuse)
        with self.assertRaisesRegex((PackagingError,ValueError),"Unexpected lab84 contents"):
            self.assemble()

    def test_unbound_held85_archive(self):
        self.pin["lab85_zip_sha256"] = sha(b"other")
        with self.assertRaisesRegex((PackagingError,ValueError),"Unexpected lab85 archive"):
            self.assemble()

    def test_wrong_held85(self):
        self.pin["held85_exe_sha256"] = self.pin["mtp83_exe_sha256"]
        with self.assertRaisesRegex((PackagingError,ValueError),"Unexpected lab85 executable"):
            self.assemble()

    def test_reject_extra_lab85_members(self):
        with ZipFile(self.held, "a") as z:
            z.writestr("extra.exe", b"extra")
        self.pin["lab85_zip_sha256"] = package.digest(self.held)
        with self.assertRaisesRegex((PackagingError,ValueError),"Unexpected lab85 contents"):
            self.assemble()

    def test_unbound_short86_archive(self):
        self.pin["lab86_zip_sha256"] = sha(b"other")
        with self.assertRaisesRegex((PackagingError,ValueError),"Unexpected lab86 archive"):
            self.assemble()

    def test_wrong_short86(self):
        self.pin["short86_exe_sha256"] = self.pin["mtp83_exe_sha256"]
        with self.assertRaisesRegex((PackagingError,ValueError),"Unexpected lab86 executable"):
            self.assemble()

    def test_reject_extra_lab86_members(self):
        with ZipFile(self.short, "a") as z:
            z.writestr("extra.exe", b"extra")
        self.pin["lab86_zip_sha256"] = package.digest(self.short)
        with self.assertRaisesRegex((PackagingError,ValueError),"Unexpected lab86 contents"):
            self.assemble()

    def test_unbound_vram88_archive(self):
        self.pin["lab88_zip_sha256"] = sha(b"other")
        with self.assertRaisesRegex((PackagingError,ValueError),"Unexpected lab88 archive"):
            self.assemble()

    def test_wrong_vram88(self):
        self.pin["vram88_exe_sha256"] = self.pin["mtp83_exe_sha256"]
        with self.assertRaisesRegex((PackagingError,ValueError),"Unexpected lab88 executable"):
            self.assemble()

    def test_reject_extra_lab88_members(self):
        with ZipFile(self.vram, "a") as z:
            z.writestr("extra.exe", b"extra")
        self.pin["lab88_zip_sha256"] = package.digest(self.vram)
        with self.assertRaisesRegex((PackagingError,ValueError),"Unexpected lab88 contents"):
            self.assemble()

    def test_unbound_paths90_archive(self):
        self.pin["lab90_zip_sha256"] = sha(b"other")
        with self.assertRaisesRegex((PackagingError,ValueError),"Unexpected lab90 archive"):
            self.assemble()

    def test_wrong_paths90(self):
        self.pin["paths90_exe_sha256"] = self.pin["mtp83_exe_sha256"]
        with self.assertRaisesRegex((PackagingError,ValueError),"Unexpected lab90 executable"):
            self.assemble()

    def test_reject_extra_lab90_members(self):
        with ZipFile(self.paths, "a") as z:
            z.writestr("extra.exe", b"extra")
        self.pin["lab90_zip_sha256"] = package.digest(self.paths)
        with self.assertRaisesRegex((PackagingError,ValueError),"Unexpected lab90 contents"):
            self.assemble()

    def test_previous_generation_downgrade(self):
        previous = self.generation - 1
        self.assemble()
        rt = self.dist / "Adapter/runtime"
        home = self.dist / "gufo"
        exe = (home / "gufo.exe").read_bytes()
        label = getattr(cfg, f"NATIVE{self.generation}")
        self.assertEqual(label, f"OwnGufo-G{self.generation}-4da5cd87")
        self.assertIn(label, cfg.CAPACITY)
        self.assertIn(label, cfg.PINNED)
        self.assertEqual(cfg.ADAPTER_REVISION, "G88")
        self.assertEqual(set(cfg.WAVE81), {b"OWNGUFO_BASE81", b"fast81=", b"possible81=", b"skip81=", b"probe81=", b"guided81="})
        index = rt / f"native{self.generation}.index"
        with patch.object(cfg, "__file__", str(rt / "adapter_config.py")):
            for marker in cfg.INDEXED[self.generation]:
                with self.subTest(marker=marker):
                    damaged = exe.replace(marker, b"?" * len(marker))
                    with self.assertRaisesRegex(ValueError, f"Incomplete G{self.generation}"):
                        cfg.marker_offsets(damaged, self.generation)
                    # Preserve every offset and update the pin. The indexed
                    # runtime itself must reject the missing marker.
                    (home / "gufo.exe").write_bytes(damaged)
                    (rt / "native68.sha256").write_text(sha(damaged))
                    with self.assertRaisesRegex(ValueError, f"Invalid G{self.generation} engine index"):
                        cfg.identity(home)
            (home / "gufo.exe").write_bytes(exe)
            (rt / "native68.sha256").write_text(sha(exe))
            index.write_text(cfg.marker_offsets(exe, previous))
            with self.assertRaisesRegex(ValueError, f"Invalid G{self.generation} engine index"):
                cfg.identity(home)
            index.rename(rt / f"native{previous}.index")
            with self.assertRaisesRegex(ValueError, f"G{previous} engine index conflicts"):
                cfg.identity(home)
        with self.assertRaisesRegex(ValueError, "Wrong generation"):
            package.stage_engine(self.engine, self.root / "wrong", self.pin["sha256"], previous)

    def test_exe_runtime_and_index_are_jointly_required(self):
        previous = self.generation - 1
        label = getattr(cfg, f"NATIVE{self.generation}")
        self.assemble()
        rt = self.dist / "Adapter/runtime"
        home = self.dist / "gufo"
        with patch.object(cfg, "__file__", str(rt / "adapter_config.py")):
            index = rt / f"native{self.generation}.index"
            for path in (home / "gufo.exe", rt / "native68.sha256", home / "amdhip64_7.dll",
                         rt / "hip71.sha256", index):
                with self.subTest(path=path.name):
                    saved = path.read_bytes()
                    path.write_bytes(saved + b"x")
                    with self.assertRaises(ValueError):
                        cfg.identity(home)
                    path.write_bytes(saved)
            (rt / f"native{previous}.index").write_text(cfg.marker_offsets((home / "gufo.exe").read_bytes(), previous))
            with self.assertRaisesRegex(ValueError, "conflict"):
                cfg.identity(home)
            (rt / f"native{previous}.index").unlink()
            self.assertEqual(cfg.identity(home), (label, self.pin["exe_sha256"]))

    def test_generation_is_an_integer(self):
        with patch.dict(self.pin, generation=float(self.generation)), self.assertRaisesRegex(ValueError, f"Unverified G{self.generation}"):
            self.assemble()
        self.assertFalse(self.full.exists())

    def test_stale_index_and_old_adapter_cannot_enter_assembly(self):
        previous = self.generation - 1
        for kind in ("index", "adapter"):
            self.dist = self.root / ("bad-" + kind)
            source = self.root / ("bad-" + kind + ".zip")
            with ZipFile(self.adapter) as z, ZipFile(source, "x") as new:
                info = json.loads(z.read("manifest.json"))
                for name in info["sha256"]:
                    new.writestr(name, z.read(name))
                if kind == "index":
                    key = f"Adapter/runtime/native{previous}.index"
                    new.writestr(key, b"obsolete")
                    info["sha256"][key] = sha(b"obsolete")
                else:
                    info["adapter"] = "G81R5"
                new.writestr("manifest.json", json.dumps(info))
            reason = "Stale native index" if kind == "index" else "Bad adapter manifest"
            with patch.object(self, "adapter", source), self.assertRaisesRegex(ValueError, reason):
                self.assemble()
            self.assertFalse(self.full.exists())

    def test_archive_rejects_stale_index_even_with_matching_manifest(self):
        from checks.archive73 import audit
        previous = self.generation - 1
        self.assemble()
        stale = self.root / "mixed.zip"
        with ZipFile(self.full) as z, ZipFile(stale, "x") as new:
            info = json.loads(z.read("manifest.json"))
            for name in z.namelist():
                if name != "manifest.json":
                    new.writestr(name, z.read(name))
            old = f"Adapter/runtime/native{previous}.index"
            offsets = cfg.marker_offsets(z.read("gufo/gufo.exe"), previous).encode("ascii")
            new.writestr(old, offsets)
            info["sha256"][old] = sha(offsets)
            new.writestr("manifest.json", json.dumps(info))
        with self.assertRaisesRegex(ValueError, "index"):
            audit(stale, self.engine, self.source, self.pin)

    def test_archive_rejects_truncated_generation(self):
        from checks.archive73 import audit
        previous = self.generation - 1
        self.assemble()
        stale = self.root / "truncated.zip"
        with ZipFile(self.full) as z, ZipFile(stale, "x") as new:
            info = json.loads(z.read("manifest.json"))
            info["native_generation"] = previous
            del info["sha256"][f"Adapter/runtime/native{self.generation}.index"]
            for name in info["sha256"]:
                new.writestr(name, z.read(name))
            old = f"Adapter/runtime/native{previous}.index"
            offsets = cfg.marker_offsets(z.read("gufo/gufo.exe"), previous).encode("ascii")
            new.writestr(old, offsets)
            info["sha256"][old] = sha(offsets)
            new.writestr("manifest.json", json.dumps(info))
        with self.assertRaisesRegex(ValueError, "generation"):
            audit(stale, self.engine, self.source, dict(self.pin, generation=previous))


class Assembly81(LabAssembly, Assembly79):
    generation = 81

    def test_cannot_relabel_g81_as_g82(self):
        with self.assertRaisesRegex(ValueError, "Wrong generation"):
            package.stage_engine(self.engine, self.root / "wrong", self.pin["sha256"], 82)
        self.assemble()
        rt = self.dist / "Adapter/runtime"
        (rt / "native81.index").rename(rt / "native82.index")
        with patch.object(cfg, "__file__", str(rt / "adapter_config.py")):
            with self.assertRaisesRegex(ValueError, "Invalid G82 engine index"):
                cfg.identity(self.dist / "gufo")


class Assembly82(LabAssembly, Assembly79):
    generation = 82

    def test_cache_markers_are_cumulative(self):
        self.assertEqual(cfg.WAVE82, (b"event=nano_host82", b"OWNGUFO_NANO_CACHE82",
                                      b"Nano cache commitment exceeds host plan", b"event=nano_cache82", b"event=qwen_view82 crlf=1", b"event=qwen_dflash82 state_bytes=",
          b"event=qwen_vision82 images=", b"event=qwen_rows82 slots=", b"event=qwen_borrow82 hits=",
          b"event=qwen_verify82 sampled=", b"event=cache_registration82 result=fatal reason=unregister",
          b"event=cache_registration82 result=denied reason=address"))
        self.assertEqual(cfg.STRICT82, cfg.STRICT81 + cfg.WAVE82)

    def test_archive_rejects_missing_lab_despite_rewritten_manifest(self):
        from checks.archive73 import audit
        self.assemble()
        stale = self.root / "no-lab.zip"
        with ZipFile(self.full) as z, ZipFile(stale, "x") as new:
            info = json.loads(z.read("manifest.json"))
            del info["sha256"]["lab86/short86.exe"]
            for name in info["sha256"]:
                new.writestr(name, z.read(name))
            new.writestr("manifest.json", json.dumps(info))
        with self.assertRaisesRegex(ValueError, "lab86 drift"):
            audit(stale, self.engine, self.source, self.pin)

    def test_archive_rejects_missing_vram_lab_despite_rewritten_manifest(self):
        from checks.archive73 import audit
        self.assemble()
        stale = self.root / "no-lab.zip"
        with ZipFile(self.full) as z, ZipFile(stale, "x") as new:
            info = json.loads(z.read("manifest.json"))
            del info["sha256"]["lab88/vram88.exe"]
            for name in info["sha256"]:
                new.writestr(name, z.read(name))
            new.writestr("manifest.json", json.dumps(info))
        with self.assertRaisesRegex(ValueError, "lab88 drift"):
            audit(stale, self.engine, self.source, self.pin)

    def test_archive_rejects_missing_paths_lab_despite_rewritten_manifest(self):
        from checks.archive73 import audit
        self.assemble()
        stale = self.root / "no-lab.zip"
        with ZipFile(self.full) as z, ZipFile(stale, "x") as new:
            info = json.loads(z.read("manifest.json"))
            del info["sha256"]["lab90/paths90.exe"]
            for name in info["sha256"]:
                new.writestr(name, z.read(name))
            new.writestr("manifest.json", json.dumps(info))
        with self.assertRaisesRegex(ValueError, "lab90 drift"):
            audit(stale, self.engine, self.source, self.pin)

    def test_r3_requires_each_path_marker(self):
        for marker in cfg.WAVE82:
            with self.subTest(marker=marker):
                incomplete = b"|".join(key for key in cfg.STRICT82 if key != marker)
                with self.assertRaisesRegex(ValueError, "Incomplete G82"):
                    cfg.marker_offsets(incomplete, 82)

    def test_isolated_host_trial_gate(self):
        # Use the packaged modules and pins from a foreign working directory.
        # Substitute only Win32 availability and the dialog. No engine starts.
        probe = r"""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

runtime = Path(sys.argv[1])
generation = int(sys.argv[2])
sys.path.insert(0, str(runtime))
import bridge
import probe70 as p
from smoke71 import Stop

assert Path(p.__file__).parent == runtime
with redirect_stdout(StringIO()) as out:
    assert bridge.main(["--version"], p.ADAPTER.parent / "gufo") == 0
assert "Gufo Studio G88," in out.getvalue() and f"OwnGufo-G{generation}-4da5cd87" in out.getvalue()
p.os = SimpleNamespace(name="nt")
with patch.object(p, "select_model") as dialog, patch.object(p, "filter_trial") as trial:
    sys.argv = ["probe70.py", "--host-trial", "--check-install"]
    if generation == 88:
        with redirect_stdout(StringIO()) as out:
            assert p.main() == 0
        assert out.getvalue().strip() == "G88 install OK"
        dialog.assert_called_once_with(check=True)
        sys.argv.pop()
        with patch("builtins.input", return_value="nein"), redirect_stdout(StringIO()) as out:
            assert p.main() == 0
        assert "Abgebrochen. Kein Modellstart." in out.getvalue()
        dialog.assert_called_once_with(check=True)
    else:
        try:
            p.main()
        except Stop as exc:
            assert str(exc) == "matching_G88_required"
        else:
            raise AssertionError("an old engine reached the host trial")
        dialog.assert_not_called()
    trial.assert_not_called()

if generation == 88:
    import compare87
    import profile87
    assert Path(compare87.__file__).parent == Path(profile87.__file__).parent == runtime
    with redirect_stdout(StringIO()) as out:
        assert compare87.main(["--check-install"]) == 0
    assert out.getvalue().strip() == "G88 reference OK"
    for opts in (["--lab87"], ["--lab87", "--long-context"]):
        with patch.object(p, "select_model") as dialog, patch.object(p, "laboratory87") as trial:
            sys.argv = ["probe70.py", *opts, "--check-install"]
            with redirect_stdout(StringIO()) as out:
                assert p.main() == 0
            assert out.getvalue().strip() == "G88 install OK"
            sys.argv.pop()
            with patch("builtins.input", return_value="nein"), redirect_stdout(StringIO()) as out:
                assert p.main() == 0
            assert "Abgebrochen. Kein Modellstart." in out.getvalue()
            dialog.assert_called_once_with(check=True)
            trial.assert_not_called()
"""
        for fixture in (self, Assembly81(), Assembly80()):
            if fixture is not self:
                self.addCleanup(fixture.doCleanups)
                fixture.setUp()
            fixture.assemble()
            unpacked = fixture.root / "Ü test package"
            with ZipFile(fixture.full) as z:
                z.extractall(unpacked)
            runtime = unpacked / "Adapter/runtime"
            self.assertIn("--host-trial", (runtime.parent / "Nano-Host.cmd").read_text(encoding="ascii"))
            subprocess.run([sys.executable, "-I", "-B", "-c", probe, runtime, str(fixture.generation)],
                           cwd=fixture.root, timeout=30, check=True)


class Assembly83(Assembly82):
    generation = 83

    def test_require_every_g83_marker(self):
        self.assertEqual(cfg.STRICT83, cfg.STRICT82 + cfg.WAVE83)
        for marker in cfg.WAVE83:
            binary = b"|".join(key for key in cfg.STRICT83 if key != marker)
            with self.assertRaisesRegex(ValueError, "Incomplete G83"):
                cfg.marker_offsets(binary, 83)
        with self.assertRaisesRegex(ValueError, "Wrong generation"):
            package.stage_engine(self.engine, self.root / "wrong", self.pin["sha256"], 82)

    def test_archive_rejects_missing_dense_lab_despite_rewritten_manifest(self):
        from checks.archive73 import audit
        self.assemble()
        stale = self.root / "no-lab.zip"
        with ZipFile(self.full) as z, ZipFile(stale, "x") as new:
            info = json.loads(z.read("manifest.json"))
            del info["sha256"]["lab92/qwen92.exe"]
            for name in info["sha256"]:
                new.writestr(name, z.read(name))
            new.writestr("manifest.json", json.dumps(info))
        with self.assertRaisesRegex(ValueError, "lab92 drift"):
            audit(stale, self.engine, self.source, self.pin)

    def test_unbound_qwen92_archive(self):
        self.pin["lab92_zip_sha256"] = sha(b"other")
        with self.assertRaisesRegex((PackagingError,ValueError),"Unexpected lab92 archive"):
            self.assemble()

    def test_wrong_qwen92(self):
        self.pin["qwen92_exe_sha256"] = self.pin["mtp83_exe_sha256"]
        with self.assertRaisesRegex((PackagingError,ValueError),"Unexpected lab92 executable"):
            self.assemble()


class Assembly84(Assembly83):
    generation = 84

    def test_require_every_g84_marker(self):
        self.assertEqual(cfg.STRICT84, cfg.STRICT83 + cfg.WAVE84)
        for marker in cfg.WAVE84:
            binary = b"|".join(key for key in cfg.STRICT84 if key != marker)
            with self.assertRaisesRegex(ValueError, "Incomplete G84"):
                cfg.marker_offsets(binary, 84)
        with self.assertRaisesRegex(ValueError, "Wrong generation"):
            package.stage_engine(self.engine, self.root / "wrong84", self.pin["sha256"], 83)


class Assembly85(Assembly84):
    generation = 85

    def test_require_every_g85_marker(self):
        self.assertEqual(cfg.STRICT85, cfg.STRICT84 + cfg.WAVE85)
        for marker in cfg.WAVE85:
            binary = b"|".join(key for key in cfg.STRICT85 if key != marker)
            with self.assertRaisesRegex(ValueError, "Incomplete G85"):
                cfg.marker_offsets(binary, 85)
        with self.assertRaisesRegex(ValueError, "Wrong generation"):
            package.stage_engine(self.engine, self.root / "wrong85", self.pin["sha256"], 84)


class Assembly86(Assembly85):
    generation = 86

    def test_require_every_g86_marker(self):
        self.assertEqual(cfg.STRICT86, cfg.STRICT85 + cfg.WAVE86)
        for marker in cfg.WAVE86:
            binary = b"|".join(key for key in cfg.STRICT86 if key != marker)
            with self.assertRaisesRegex(ValueError, "Incomplete G86"):
                cfg.marker_offsets(binary, 86)
        with self.assertRaisesRegex(ValueError, "Wrong generation"):
            package.stage_engine(self.engine, self.root / "wrong86", self.pin["sha256"], 85)


class Assembly87(Assembly86):
    generation = 87

    def test_wrong_head96(self):
        self.pin["head96_exe_sha256"] = sha(b"different")
        with self.assertRaisesRegex((PackagingError,ValueError),"Unexpected lab96 executable"):
            self.assemble()

    def test_unbound_head96_archive(self):
        self.pin["lab96_zip_sha256"] = sha(b"other")
        with self.assertRaisesRegex((PackagingError,ValueError),"Unexpected lab96 archive"):
            self.assemble()

    def test_require_every_g87_marker(self):
        self.assertEqual(cfg.STRICT87, cfg.STRICT86 + cfg.WAVE87)
        for marker in cfg.WAVE87:
            binary = b"|".join(key for key in cfg.STRICT87 if key != marker)
            with self.assertRaisesRegex(ValueError, "Incomplete G87"):
                cfg.marker_offsets(binary, 87)
        with self.assertRaisesRegex(ValueError, "Wrong generation"):
            package.stage_engine(self.engine, self.root / "wrong87", self.pin["sha256"], 86)

    def test_head_prefix_is_not_an_indexed_event(self):
        old = b"event=nano_head"
        new = b"event=nano_head87 rows=3"
        binary = b"|".join(key for key in cfg.STRICT87 if key != old)
        with self.assertRaisesRegex(ValueError, "Incomplete G87"):
            cfg.marker_offsets(binary, 87)
        binary += b"|" + old + b" mode=q8"
        offsets = cfg.marker_offsets(binary, 87).split()
        i = cfg.STRICT87.index(old)
        self.assertEqual(int(offsets[i]), binary.rfind(old))
        offsets[i] = str(binary.index(new))
        (self.root / "gufo.exe").write_bytes(binary)
        (self.root / "native68.sha256").write_text(sha(binary))
        (self.root / "native87.index").write_text(" ".join(offsets))
        with patch.object(cfg, "__file__", str(self.root / "adapter_config.py")):
            with self.assertRaisesRegex(ValueError, "Invalid G87 engine index"):
                cfg.identity(self.root)


class Assembly88(Assembly87):
    generation = 88

    def test_require_every_g88_marker(self):
        self.assertEqual(cfg.STRICT88, cfg.STRICT87 + cfg.WAVE88)
        for marker in cfg.WAVE88:
            binary = b"|".join(key for key in cfg.STRICT88 if key != marker)
            with self.assertRaisesRegex(ValueError, "Incomplete G88"):
                cfg.marker_offsets(binary, 88)
        with self.assertRaisesRegex(ValueError, "Wrong generation"):
            package.stage_engine(self.engine, self.root / "wrong88", self.pin["sha256"], 87)
