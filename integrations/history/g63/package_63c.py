"""Repackage the verified G63b runtime. Only the adapter script and docs change."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from zipfile import ZipFile, ZIP_DEFLATED

SOURCE = Path(__file__).resolve().parent
BASE = "Gufo-Studio-G63b-Windows-x64.zip"
OUTER_SHA = "ec7bac383372b91caa64f0d1bd5516e151239b71542c9150dae208f75ccc8cba"
BASE_SHA = "6972e1961acd08c09729e33215aba4db3030b1541ef2912dcfcfc0c36cd41dff"
GUFO = "0c2b9356f51c1a3fa84124d604e5b51604bdd6fa"
BRIDGES = ("hip/runtime/bridge.py", "adapter-source/bridge.py")


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def hashes(top):
    return {p.relative_to(top).as_posix(): digest(p) for p in sorted(top.rglob("*"))
            if p.is_file() and p != top / "manifest.json"}


def check_windows(top, work):
    hip = top / "hip"
    server = hip / "llama-server.exe"
    native = hip / "gufo" / "gufo.exe"
    for cmd, required in [
        ([server, "--help"], ["--spec-default", "--mmproj", "--chat-template-kwargs"]),
        ([server, "--version"], ["G63c", GUFO[:7]]),
        ([native, "serve", "llm", "--help"], ["--mtp-model", "--dflash-model", "--mmproj", "--sessions"]),
    ]:
        out = subprocess.run(cmd, check=True, capture_output=True, timeout=45, cwd=cmd[0].parent)
        if any(s.encode() not in out.stdout + out.stderr for s in required):
            raise RuntimeError("Missing CLI contract " + str(required))
        print("CLI PASS", cmd[0].name, required)
    # Keep the fake child entirely outside the deliverable.
    test = work / "test folder" / "hip"
    shutil.copytree(hip / "runtime", test / "runtime")
    for exe in ("llama-server.exe", "Gufo-Direct.exe"):
        shutil.copyfile(hip / exe, test / exe)
    (test / "gufo").mkdir()
    shutil.copyfile(SOURCE / "fake_backend.py", test / "runtime/fake_backend.py")
    subprocess.run(["cl.exe", "/nologo", "/std:c++17", "/EHsc", "/MT", "/O2", "/DTEST_CHILD",
                    "/Fe:" + str(test / "gufo/gufo.exe"), top / "adapter-source/host.cpp", "comdlg32.lib"],
                   check=True, cwd=work, timeout=100)
    subprocess.run([sys.executable, "-m", "unittest", "-v", "test_bridge"], check=True,
                   cwd=SOURCE, env=dict(os.environ, TEST_G63_PACKED=str(test)), timeout=180)


def main(archive, work):
    work.mkdir(parents=True, exist_ok=False)
    top = work / "package"
    base = archive
    if digest(archive) == OUTER_SHA:
        with ZipFile(archive) as z:
            base = Path(z.extract(BASE, work))
    if digest(base) != BASE_SHA:
        raise RuntimeError("G63b input hash mismatch")
    with ZipFile(base) as z:
        z.extractall(top)
    manifest = top / "manifest.json"
    old = json.loads(manifest.read_bytes())
    if old["upstream"] != GUFO or hashes(top) != old["sha256"]:
        raise RuntimeError("G63b manifest mismatch")
    for name in ("win_guard.py", "gufo_model.py"):
        if (SOURCE / name).read_text(encoding="utf-8") != (top / "hip/runtime" / name).read_text(encoding="utf-8"):
            raise RuntimeError("Pinned module differs " + name)
    for name in (*BRIDGES, "README.md"):
        shutil.copyfile(SOURCE / Path(name).name, top / name)
    if os.name == "nt":
        check_windows(top, work)
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=SOURCE, text=True).strip()
    else:
        print("NOT_RUN Windows launcher checks. Local archive check only.")
        revision = "local-check"
    files = hashes(top)
    if files.keys() != old["sha256"].keys() or {
        k for k, v in files.items() if old["sha256"][k] != v
    } != {*BRIDGES, "README.md"}:
        raise RuntimeError("Unexpected package change")
    info = dict(old, adapter=revision, adapter_repository="Griggelor/OwnGufo", base=BASE_SHA, sha256=files)
    manifest.write_text(json.dumps(info, indent=2), encoding="utf-8")
    bundle = work / "Gufo-Studio-G63c-Windows-x64.zip"
    expected = dict(files, **{"manifest.json": digest(manifest)})
    with ZipFile(bundle, "x", ZIP_DEFLATED, compresslevel=5) as z:
        for name in sorted(expected):
            z.write(top / name, name)
    with ZipFile(bundle) as z:
        if sorted(z.namelist()) != sorted(expected):
            raise RuntimeError("Archive file set mismatch")
        for name, value in expected.items():
            with z.open(name) as part:
                if hashlib.file_digest(part, "sha256").hexdigest() != value:
                    raise RuntimeError(name)
    print("G63c VERIFIED", digest(bundle), bundle.stat().st_size, len(expected), revision)


if __name__ == "__main__":
    main(*(Path(p).resolve() for p in sys.argv[1:]))
