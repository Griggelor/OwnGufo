"""Offline assembly of the two pinned Windows Actions inputs. Only the inner adapter ZIP is used."""
from pathlib import Path
import json
import re
import shutil
import sys
from zipfile import ZipFile

from adapter_config import STOCK_SHA, NATIVE_MARKERS, WAVE69, WAVE70, WAVE71, WAVE72, WAVE73, WAVE79, WAVE80, WAVE81, WAVE82, WAVE83, WAVE84, WAVE85, WAVE86, WAVE87, WAVE88, marker_offset, marker_offsets
from build65 import HOSTS, MODULES, LAUNCHERS, PY_SHA, digest, hashes, write_checked
from pack_gufo import package_gufo

UPSTREAM = "db9b741ccb37098e477e6093410e9ef6f51df41e"
UPSTREAM69 = "fbb2a8cbff2c55736bdd16848766d9540a48b1d0"
UPSTREAM70 = "cb2674bb1f97d36104388cda9d2dc96724650e48"
UPSTREAM71 = "3eeeacf6a1f974599e2a107c0fa2f1bc203a47d3"
UPSTREAM72 = "9f6261379c770427c89c20dbbfa8837af3118571"
UPSTREAM73 = "4da5cd873eee8af0baa9ff267770fa9ea1119518"
STOCK_ZIP = "491e950b19f28b01ac636b0fcf92fe73115e76fdda30e3d99463e71fd022abd9"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def stage_engine(archive, root, engine_sha, native):
    require(type(native) is int and native in (0, 68, 69, 70, 71, 72, 73, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88), "Bad native generation")
    home = root / "gufo"
    package_gufo(home, archive=archive, expected_sha256=engine_sha)
    exe = home / "gufo.exe"
    if native:
        binary = exe.read_bytes()
        require(engine_sha != STOCK_ZIP and digest(exe) != STOCK_SHA and
                all(x in binary for x in NATIVE_MARKERS),
                "Native allocator or upload marker missing")
        require(all((x in binary) == (native >= 69) for x in WAVE69) and
                all((x in binary) == (native >= 70) for x in WAVE70) and
                all((x in binary) == (native >= 71) for x in WAVE71) and
                all((x in binary) == (native >= 72) for x in WAVE72) and
                all((marker_offset(binary, x, native) >= 0) == (native >= 73) for x in WAVE73) and
                all((x in binary) == (native >= 79) for x in WAVE79) and
                all((x in binary) == (native >= 80) for x in WAVE80) and
                all((x in binary) == (native >= 81) for x in WAVE81) and
                all((x in binary) == (native >= 82) for x in WAVE82) and
                all((x in binary) == (native >= 83) for x in WAVE83) and
                all((x in binary) == (native >= 84) for x in WAVE84) and
                all((x in binary) == (native >= 85) for x in WAVE85) and
                all((x in binary) == (native >= 86) for x in WAVE86) and
                all((x in binary) == (native >= 87) for x in WAVE87) and
                all((x in binary) == (native == 88) for x in WAVE88),
                "Wrong generation of native overlay")
    else:
        require(engine_sha == STOCK_ZIP and digest(exe) == STOCK_SHA, "Unexpected upstream engine")
    manifest = home / "bundle-manifest.txt"
    sizes = {}
    for line in manifest.read_text(encoding="utf-8-sig").splitlines():
        count, name = line.split("\t", 1)
        name = name.replace("\\", "/")
        require(name not in sizes, "Duplicate in build manifest")
        sizes[name] = int(count)
    actual = {p.relative_to(home).as_posix():p.stat().st_size for p in home.rglob("*")
              if p.is_file() and p != manifest}
    require(actual == sizes, "Upstream manifest mismatch")
    # Keep upstream runtime, kernels, extension payloads and license tree together.
    shutil.rmtree(home / "tests")
    for f in home.glob("*.exe"):
        if f.name != "gufo.exe":
            f.unlink()
    (home / "gufo.lib").unlink()
    manifest.rename(root / "upstream-input-manifest.txt")
    for n in ("hipblaslt", "rocblas", "npu"):
        require(any(f.is_file() for f in (home / n).rglob("*")), "Missing kernel payload")
    for n in ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md"):
        require((home / "share/licenses/gufo" / n).stat().st_size, "Missing license")
    for n in ["amdhip64_7.dll", "hipblas.dll", "rocm_kpack.dll",
              *(home / "runtime-libraries.txt").read_text(encoding="utf-8-sig").splitlines()]:
        require((home / n).is_file(), "Missing runtime library")


def assemble(adapter, engine, root, target, source, engine_sha, native_source):
    native = 0
    if native_source != "stock":
        require(re.fullmatch(r"(?:(?:69|70|71|72|73|79|80|81|82|83|84|85|86|87|88):)?[0-9a-f]{40}", native_source), "Bad overlay revision")
        native = int(native_source[:2]) if ":" in native_source else 68
        native_source = native_source.split(":")[-1]
    root.mkdir(exist_ok=False, parents=True)
    # Adapter produced in this job or supplied by verified artifact digest.
    with ZipFile(adapter) as z:
        z.extractall(root)
    manifest = root / "manifest.json"
    info = json.loads(manifest.read_bytes())
    require(info["adapter"] == "G88" and info["package_version"] == "G89" and info["source"] == source and
            info["runtime_sha256"] == PY_SHA and info["engine"] is None and
            info["sha256"] == hashes(root), "Bad adapter manifest")
    a = root / "Adapter"
    require(not any(re.fullmatch(r"native[0-9]+[.]index|(?:native68|hip71)[.]sha256", p.name, re.I)
                    for p in (a / "runtime").iterdir()), "Stale native index or pin in adapter")
    require(digest(a / HOSTS[0]) == digest(a / HOSTS[1]), "Host mismatch")
    for launcher in LAUNCHERS:
        require((a / launcher).read_text(encoding="ascii") ==
                Path(__file__).with_name(launcher).read_text(encoding="ascii"), "Different field launcher")
    for n in MODULES:
        code = (a / "runtime" / n).read_text(encoding="utf-8")
        compile(code, n, "exec")
        require(code == Path(__file__).with_name(n).read_text(encoding="utf-8"),
                "Different adapter module " + n)
    stage_engine(engine, root, engine_sha, native)
    exe_sha = digest(root / "gufo/gufo.exe")
    if native:
        (a / "runtime/native68.sha256").write_text(exe_sha, encoding="ascii")
    if native >= 72:
        (a / f"runtime/native{native}.index").write_text(
            marker_offsets((root / "gufo/gufo.exe").read_bytes(), native), encoding="ascii")
    if native >= 71:
        hip = digest(root / "gufo/amdhip64_7.dll")
        pin = json.loads(Path(__file__).with_name("engine67.json").read_bytes())
        require(pin.get("native") is True and pin.get("hip_sha256") == hip and pin["sha256"] == engine_sha and
                pin["source"] == native_source and type(pin["generation"]) is int and pin["generation"] == native,
                f"Unverified G{native} HIP runtime or source")
        (a / "runtime/hip71.sha256").write_text(hip, encoding="ascii")
        info.update(hip_runtime_sha256=hip, hip_runtime_source="AMD ROCm 10.2.0 wheel",
                    compiler_sdk="TheRock 10.1.0")
    if native >= 79:
        require(pin.get("exe_sha256") == exe_sha, f"Unverified G{native} executable")
        # Keep the control outside all executable search directories.
        ref = engine.with_name("reference.zip")
        require(digest(ref) == pin["reference_zip_sha256"], "Unexpected reference archive")
        with ZipFile(ref) as z:
            require(z.namelist() == ["amdhip64_7.dll"] and z.infolist()[0].file_size < 128 << 20,
                    "Unexpected HIP control contents")
            target_dll = root / "reference/amdhip64_7.dll"
            target_dll.parent.mkdir()
            target_dll.write_bytes(z.read("amdhip64_7.dll"))
        require(digest(target_dll) == pin["reference_sha256"] != hip, "Unexpected HIP control")
        info.update(hip_reference_sha256=pin["reference_sha256"], hip_reference_source="TheRock 10.1.0")
    if native >= 81:
        # Keep the optional test outside both executable search paths.
        lab = engine.with_name("lab82.zip")
        require(digest(lab) == pin["lab82_zip_sha256"], "Unexpected prefill archive")
        with ZipFile(lab) as z:
            require(z.namelist()==["prefill82.exe"] and 0 < z.infolist()[0].file_size < 8<<20,
                    "Unexpected prefill contents")
            target_exe = root / "lab82/prefill82.exe"
            target_exe.parent.mkdir()
            target_exe.write_bytes(z.read("prefill82.exe"))
        require(digest(target_exe) == pin["lab82_exe_sha256"], "Unexpected prefill executable")
        info.update(lab82_source=pin["lab82_source"], lab82_zip_sha256=pin["lab82_zip_sha256"],
                    lab82_exe_sha256=pin["lab82_exe_sha256"])
        lab = engine.with_name("lab83.zip")
        require(digest(lab) == pin["lab83_zip_sha256"], "Unexpected lab83 archive")
        programs = ("mtp83", "compact83")
        with ZipFile(lab) as z:
            require(sorted(z.namelist()) == sorted(n+".exe" for n in programs)
                    and all(0 < member.file_size < 8<<20 for member in z.infolist()),
                    "Unexpected lab83 contents")
            (root/"lab83").mkdir()
            for program in programs:
                exe = root/"lab83"/(program+".exe")
                exe.write_bytes(z.read(exe.name))
                key = program+"_exe_sha256"
                require(digest(exe) == pin[key], "Unexpected lab83 executable")
                info[key] = pin[key]
        info.update(lab83_source=pin["lab83_source"], lab83_zip_sha256=pin["lab83_zip_sha256"])
        operators = ((84, "reuse84"), (85, "held85"), (86, "short86"), (88, "vram88"), (90, "paths90"), (92, "qwen92"))
        if native >= 87:
            operators += ((96, "head96"),)
        for number, name in operators:
            folder = f"lab{number}"
            exe = name + ".exe"
            archive_key = folder + "_zip_sha256"
            lab = engine.with_name(folder + ".zip")
            require(digest(lab) == pin[archive_key], f"Unexpected {folder} archive")
            with ZipFile(lab) as z:
                require(z.namelist()==[exe] and 0 < z.infolist()[0].file_size < 8<<20,
                        f"Unexpected {folder} contents")
                target_exe = root / folder / exe
                target_exe.parent.mkdir()
                target_exe.write_bytes(z.read(exe))
            exe_key = name + "_exe_sha256"
            require(digest(target_exe) == pin[exe_key], f"Unexpected {folder} executable")
            for key in (folder + "_source", archive_key, exe_key):
                info[key] = pin[key]
    info.update(adapter_zip_sha256=digest(adapter), engine="gufo-org/gufo CI " + {69: UPSTREAM69, 70: UPSTREAM70, 71: UPSTREAM71, 72: UPSTREAM72, 73: UPSTREAM73, 79: UPSTREAM73, 80: UPSTREAM73, 81: UPSTREAM73, 82: UPSTREAM73, 83: UPSTREAM73, 84: UPSTREAM73, 85: UPSTREAM73, 86: UPSTREAM73, 87: UPSTREAM73, 88: UPSTREAM73}.get(native, UPSTREAM),
                native_generation=native or None,
                native_overlay=native_source if native else None, engine_zip_sha256=engine_sha,
                engine_exe_sha256=exe_sha, sha256=hashes(root))
    manifest.write_text(json.dumps(info, indent=2), encoding="utf-8")
    write_checked(root, target)


if __name__ == "__main__":
    if len(sys.argv) != 8:
        sys.exit("Usage: assemble67.py ADAPTER_ZIP WINDOWS_ZIP NEW_FOLDER FULL_ZIP ADAPTER_COMMIT ENGINE_ARCHIVE_SHA256 stock|NATIVE_COMMIT")
    assemble(*map(Path, sys.argv[1:5]), *sys.argv[5:])
