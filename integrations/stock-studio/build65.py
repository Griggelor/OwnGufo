"""Build the standalone G88 adapter. Use assemble67.py for the fixed CI engine."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import urllib.request
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from adapter_config import UP45
from pack_gufo import package_gufo
from package import PY, PY_SHA, digest, hashes

HERE = Path(__file__).resolve().parent
MODULES = ("bench89.py", "policy89.py", "workloads88.py", "continuation88.py", "series88.py", "media88.py", "qwen88.py", "profile88.py", "lookup88parse.py", "mtp88parse.py", "gpu88parse.py", "warm88.py",
           "labcheck96.py", "profile87.py", "compare87.py", "model85.py", "labcheck92.py", "labcheck90.py", "flash_events88.py", "labcheck88.py", "labcheck86.py", "labcheck85.py", "labcheck84.py", "labcheck83.py", "prefix83.py", "prefill82.py", "thinking80.py", "qwen80.py", "transport80.py", "trials80.py", "filter80.py", "retention80.py", "driver79.py", "tool79.py", "metrics79.py", "cancel79.py", "hip79.py", "cache73.py", "agent73.py", "long73.py", "pairs72.py", "compare71.py", "smoke71.py", "field70.py", "probe70.py", "flash70.py", "policy67.py", "budget67.py", "launch_args.py", "bridge.py", "adapter_config.py", "gufo_model.py", "memory_watch.py", "vision.py", "win_guard.py")
LAUNCHERS = ("Nano-Alltag-G89.cmd", "Nano-G89.cmd", "Nano-G89-Lang.cmd", "Nano-Analyse-G89.cmd",
             "Nano-Cache-G89.cmd", "Nano-Cache-G89-Plus.cmd", "Nano-Vergleich-G89.cmd",
             "Nano-Aufgaben.cmd", "Nano-Fortsetzung.cmd", "Nano-G88-Streuung.cmd", "Nano-G88-Auswertung.cmd", "Qwen4-Sprache.cmd", "Qwen4-Q8-Lang.cmd", "Nano-G88.cmd", "Nano-G88-Lang.cmd", "Nano-G88-Vergleich.cmd", "Nano-Log.cmd",
             "Nano-Head.cmd", "Nano-Referenz.cmd", "Nano-Labor.cmd", "Nano-Labor-Lang.cmd", "Nano-Verifikation.cmd", "Nano-Studio-Lang.cmd", "Nano-Studio.cmd", "Qwen4-Modellcheck.cmd", "Qwen4-Kernel.cmd", "Pfade-Test.cmd", "Flash-Ereignisse.cmd", "VRAM-Test.cmd", "Nano-Shortlist.cmd", "Nano-Register.cmd", "Nano-Reuse.cmd", "Nano-MTP.cmd", "Nano-Kompakt.cmd", "Nano-Prefill.cmd", "Qwen4-Budget.cmd", "Nano-Host.cmd", "Nano-Filter.cmd", "Nano-Q8.cmd", "Nano-Grenze.cmd", "Nano-Abbruch.cmd", "Nano-ROCm.cmd", "Nano-Test.cmd", "Nano-Plus.cmd", "Nano-6001.cmd", "Nano-131k.cmd", "Nano-Lang.cmd", "Nano-Agent.cmd", "Nano-Wechsel.cmd", "Nano-Serie.cmd", "Nano-Auswertung.cmd", "Flash-Plan.cmd")
G64_ZIP = "fcf7335263f47ec20d6e1569f4e2a197a8b2005e179b60a574baa5c0c47b5871"
GUFO_ZIP = "1d8f2193460ba5c84a8084939678a6407b8c58aff5b09f45ad4773dcd93ebcec"
HOSTS = ("llama-server.exe", "Gufo-Direct.exe")


def compile_host(destination, work, fake=False):
    flags = ["/DTEST_CHILD"] if fake else []
    subprocess.run(["cl.exe", "/nologo", "/std:c++17", "/EHsc", "/MT", "/O2", *flags,
                    "/Fe:" + str(destination), HERE / "host.cpp", "comdlg32.lib",
                    "/link", "/IMPLIB:" + str(work / (destination.stem+".lib"))],
                   check=True, cwd=work, timeout=100)


def host_from_package(old, adapter):
    # Reuse the two identical native hosts and the embedded Python runtime only.
    if digest(old) != G64_ZIP:
        raise ValueError("Unexpected G64 archive")
    with ZipFile(old) as z:
        if z.read("adapter-source/host.cpp").decode().replace("\r\n","\n") != (HERE/"host.cpp").read_text():
            raise ValueError("Host source changed, rebuild on Windows")
        expected = json.loads(z.read("manifest.json"))["sha256"]
        for name in z.namelist():
            if not name.startswith("hip/"):
                continue
            rel = name[4:]
            if rel not in HOSTS and not rel.startswith("runtime/"):
                continue
            if rel.endswith(".py") or rel == "runtime/gufo-revision.txt":
                continue
            dest = adapter / rel
            dest.write_bytes(z.read(name))
            if digest(dest) != expected[name]:
                raise ValueError("Bad adapter runtime input")


def fresh_host(work, adapter):
    embedded = work / "python.zip"
    with urllib.request.urlopen(PY, timeout=80) as source, embedded.open("xb") as target:
        shutil.copyfileobj(source, target)
    if digest(embedded) != PY_SHA:
        raise ValueError("Embedded CPython archive mismatch")
    with ZipFile(embedded) as z:
        z.extractall(adapter / "runtime")
    (adapter / "runtime/python314._pth").write_text("python314.zip\n.\n", encoding="ascii")
    compile_host(adapter / HOSTS[0], work)
    shutil.copyfile(adapter / HOSTS[0], adapter / HOSTS[1])


def windows_probe(adapter, work):
    # Run an unpacked copy of the exact host and scripts. The child stub never enters the ZIP.
    case = work / "probe with spaces"
    a = case / "Adapter"
    shutil.copytree(adapter, a)
    (case / "gufo").mkdir()
    shutil.copytree(a / "runtime", case / "runtime")
    shutil.copyfile(HERE / "fake_backend.py", case / "runtime/fake_backend.py")
    compile_host(case / "gufo/gufo.exe", work, True)
    for option, marker in (("--version", b"Gufo Studio G88, package G89,"), ("--help", b"--reasoning-effort")):
        data = subprocess.check_output([a / HOSTS[0], option], timeout=30, cwd=case)
        if marker not in data:
            raise RuntimeError("Unexpected launcher output")
    for host in HOSTS:
        bad = subprocess.run([a / host, "--no-mmap", "-ngl", "0", "--port", "0",
                              "--reasoning", "PRIVATE_SENTINEL"], capture_output=True, timeout=15, cwd=case)
        output = bad.stdout + bad.stderr
        if bad.returncode != 2 or b"PRIVATE_SENTINEL" in output or not all(
                key in output for key in (b"--gufo-native-loading", b"--gpu-layers", b"--port", b"--reasoning")):
            raise RuntimeError("Bad packaged preflight " + host)
        print("G88 preflight PASS", host)
    subprocess.run([sys.executable, "-B", "-m", "unittest", "-v", "test_bridge", "test_control85",
                    "test_probe70.Host", "test_wire81r1.Wire.test_incomplete_count_no_chat_and_recovery",
                    "test_medium82.Medium82.test_real_bridge_count_then_chat_with_synthetic_backend"], cwd=HERE,
                   env=dict(os.environ, TEST_G63_PACKED=str(a)), timeout=180, check=True)


def write_checked(root, target):
    entries = hashes(root)
    entries["manifest.json"] = digest(root / "manifest.json")
    if any("fake_backend" in f or "__pycache__" in f or "gufo-revision.txt" in f for f in entries):
        raise ValueError("Test or stale files in distribution")
    with ZipFile(target, "x", ZIP_DEFLATED) as z:
        for name in sorted(entries):
            zi = ZipInfo(name, (2026, 12, 25, 0, 0, 0))
            zi.compress_type = ZIP_DEFLATED
            with z.open(zi, "w") as out, (root / name).open("rb") as src:
                shutil.copyfileobj(src, out, length=1<<20)
    with ZipFile(target) as z:
        if sorted(z.namelist()) != sorted(entries):
            raise ValueError("Bad output file set")
        for name, sha in entries.items():
            with z.open(name) as part:
                if hashlib.file_digest(part, "sha256").hexdigest() != sha:
                    raise ValueError("Bad packed file: " + name)
    print("G88 verified", target.name, len(entries), target.stat().st_size, digest(target), flush=True)


def build(work, target, old=None, engine=None, revision=None):
    work.mkdir(parents=True, exist_ok=False)
    root = work / "dist"
    a = root / "Adapter"
    rt = a / "runtime"
    rt.mkdir(parents=True)
    if old:
        host_from_package(old, a)
    else:
        fresh_host(work, a)
    for path in [a / name for name in HOSTS] + [rt / name for name in ("python314.dll","LICENSE.txt","python314.zip")]:
        if not path.is_file() or not path.stat().st_size:
            raise ValueError("Missing runtime component " + path.name)
    if digest(a / HOSTS[0]) != digest(a / HOSTS[1]):
        raise ValueError("Launcher mismatch")
    for name in MODULES:
        compile((HERE / name).read_bytes(), name, "exec")
        shutil.copyfile(HERE / name, rt / name)
    for name in LAUNCHERS:
        (a / name).write_bytes((HERE / name).read_text(encoding="ascii").replace("\n", "\r\n").encode("ascii"))
    for name in ("host.cpp", "README.md"):
        shutil.copyfile(HERE / name, a / name)
    shutil.copyfile(HERE.parents[1] / "LICENSE", a / "LICENSE")
    shutil.copyfile(HERE / "checks/field64.py", a / "diagnose.py")
    if engine:
        home = root / "gufo"
        package_gufo(home, archive=engine, expected_sha256=GUFO_ZIP)
        if digest(home/"gufo.exe") != UP45 or not (home/"amdhip64_7.dll").is_file():
            raise ValueError("Missing or wrong Gufo release")
        with ZipFile(engine) as z:
            files = {i.filename for i in z.infolist() if not i.is_dir()}
            if files != set(hashes(home)):
                raise ValueError("Incomplete Gufo distribution")
    rev = revision or subprocess.check_output(["git","rev-parse","HEAD"], cwd=HERE, text=True).strip()
    info = dict(adapter="G88", package_version="G89", source=rev, runtime_sha256=PY_SHA, host_source="G64" if old else "MSVC",
                engine="gufo-org/gufo v0.45.0" if engine else None, engine_zip_sha256=GUFO_ZIP if engine else None,
                sha256=hashes(root))
    (root/"manifest.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    write_checked(root, target)
    if os.name == "nt":
        with ZipFile(target) as z:
            z.extractall(work/"verify")
        windows_probe(work/"verify/Adapter", work)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("work", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--g64", type=Path, help="inner G64 ZIP, otherwise use MSVC")
    cli.add_argument("--gufo", type=Path, help="official v0.45.0 Windows ZIP")
    cli.add_argument("--revision", help="source revision for offline assembly")
    args = cli.parse_args()
    build(args.work.resolve(), args.output.resolve(), args.g64, args.gufo, args.revision)
