"""Assemble the portable test package on a Windows runner. No changes to Studio."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import urllib.request
from zipfile import ZipFile, ZIP_DEFLATED

import pack_gufo

PY = "https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip"
PY_SHA = "52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964"
SOURCE = Path(__file__).parent.resolve()
OUT = SOURCE.parent / "release63"
TOP = OUT / "package"
HIP = TOP / "hip"
RUNTIME = HIP / "runtime"
GUFO = HIP / "gufo"


def run(*cmd, **kwargs):
    print("Checking", cmd[0], flush=True)
    return subprocess.run(list(map(str, cmd)), check=True, **kwargs)


def main():
    if os.name != "nt":
        raise RuntimeError("Run on Windows x64")
    RUNTIME.mkdir(exist_ok=False, parents=True)
    embedded = OUT / "python.zip"
    urllib.request.urlretrieve(PY, embedded)
    if pack_gufo._sha256(embedded) != PY_SHA:
        raise RuntimeError("CPython archive hash mismatch")
    with ZipFile(embedded) as z:
        z.extractall(RUNTIME)
    (RUNTIME / "python314._pth").write_text("python314.zip\n.\n", encoding="ascii")
    for module in ("bridge.py", "gufo_model.py", "win_guard.py"):
        shutil.copyfile(SOURCE / module, RUNTIME / module)
    server = HIP / "llama-server.exe"
    source = SOURCE / "host.cpp"
    for target, options in [(server, []), (OUT / "fake.exe", ["/DTEST_CHILD"])]:
        run("cl.exe", "/nologo", "/std:c++17", "/EHsc", "/MT", "/O2", *options,
            "/Fe:" + str(target), source, "comdlg32.lib", cwd=OUT)
    shutil.copyfile(server, HIP / "Gufo-Direct.exe")
    for flag, text in [("--help", "--api-key-file"), ("--version", "Gufo")]:
        result = run(server, flag, cwd=OUT, capture_output=True, timeout=10)
        if text.encode() not in result.stdout:
            raise RuntimeError("Adapter probe failed")
    # Use an isolated package copy. The test binary never enters the deliverable.
    test = OUT / "test folder" / "hip"
    shutil.copytree(HIP, test)
    (test / "gufo").mkdir()
    shutil.copyfile(OUT / "fake.exe", test / "gufo" / "gufo.exe")
    shutil.copyfile(SOURCE / "fake_backend.py", test / "runtime" / "fake_backend.py")
    run(sys.executable, "-m", "unittest", "-v", "test_bridge",
        cwd=SOURCE, env=dict(os.environ, TEST_G63_PACKED=str(test)), timeout=150)
    digest = pack_gufo.package_gufo(GUFO)
    print("Verified Gufo", digest)
    help_result = subprocess.run([str(GUFO / "gufo.exe"), "serve", "llm", "--help"],
                                 cwd=GUFO, capture_output=True, timeout=45)
    usage = help_result.stdout + help_result.stderr
    print("G63-CLI", help_result.returncode, "available flags:",
          [f for f in ("--context", "--mtp-model", "--dflash-model", "--mmproj",
                       "--sessions", "--served-model-name") if f.encode() in usage])
    if help_result.returncode:
        print("Native CLI unavailable on this non-GPU runner", usage[:350])
    if not any(GUFO.glob("*.dll")) or not any(p.is_dir() for p in GUFO.iterdir()):
        raise RuntimeError("Gufo runtime directory missing")
    if not (RUNTIME / "LICENSE.txt").exists():
        raise RuntimeError("Missing embedded runtime license")
    # Keep notices from the exact published source alongside any bundled ones.
    base = "https://raw.githubusercontent.com/gufo-org/gufo/6162ae2b8e6a1368fa421eddf60ecca300c2869d/"
    notes = TOP / "gufo-notices"
    notes.mkdir()
    for name in ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md"):
        urllib.request.urlretrieve(base + name, notes / name)
    shutil.copyfile(SOURCE / "README.md", TOP / "README.md")
    for p in SOURCE.glob("*"):
        if p.name in ("host.cpp", "bridge.py", "gufo_model.py", "win_guard.py"):
            (TOP / "adapter-source").mkdir(exist_ok=True)
            shutil.copyfile(p, TOP / "adapter-source" / p.name)
    files = {f.relative_to(TOP).as_posix(): pack_gufo._sha256(f) for f in TOP.rglob("*") if f.is_file()}
    info = {"adapter": os.environ.get("GITHUB_SHA"), "gufo_release_sha256": digest,
            "python_zip_sha256": PY_SHA, "sha256": files}
    (TOP / "manifest.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    bundle = OUT / "Gufo-Studio-G63-Windows-x64.zip"
    with ZipFile(bundle, "x", ZIP_DEFLATED, compresslevel=5) as z:
        for f in sorted(TOP.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(TOP).as_posix())
    with ZipFile(bundle) as z:
        for name, value in files.items():
            with z.open(name) as part:
                if hashlib.file_digest(part, "sha256").hexdigest() != value:
                    raise RuntimeError(name)
    final = dict(sha256=pack_gufo._sha256(bundle), bytes=bundle.stat().st_size,
                 files=len(files) + 1, dlls=len(list(GUFO.rglob("*.dll"))))
    (OUT / "G63.json").write_text(json.dumps(final, indent=2), encoding="utf-8")
    print("G63-VERIFIED", final)


if __name__ == "__main__":
    main()
