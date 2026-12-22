"""Build the complete standalone OwnGufo Windows Studio package."""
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
MODULES = ("bridge.py", "gufo_model.py", "vision.py", "win_guard.py")


def stage_engine(archive, expected_sha256, top, root):
    engine = top / "hip/gufo"
    pack_gufo.package_gufo(engine, archive=archive, expected_sha256=expected_sha256)
    rows = (engine / "bundle-manifest.txt").read_text(encoding="utf-8-sig").splitlines()
    expected = {}
    for row in rows:
        size, name = row.split("\t", 1)
        expected[name.replace("\\", "/")] = int(size)
    actual = {f.relative_to(engine).as_posix(): f.stat().st_size
              for f in engine.rglob("*") if f.is_file() and f.name != "bundle-manifest.txt"}
    if actual != expected:
        raise RuntimeError("Gufo validation manifest mismatch")
    # Retain licenses, all runtime libraries, kernels and provenance. Drop only
    # CI test tools and files outside the gufo.exe runtime.
    shutil.rmtree(engine / "tests")
    for f in engine.glob("*.exe"):
        if f.name != "gufo.exe":
            f.unlink()
    (engine / "gufo.lib").unlink()
    (engine / "bundle-manifest.txt").rename(top / "upstream-input-manifest.txt")
    for folder in ("npu", "hipblaslt", "rocblas", "share/licenses/gufo"):
        if not any((engine / folder).rglob("*")):
            raise RuntimeError("Missing validation payload " + folder)
    notes = top / "gufo-notices"
    notes.mkdir()
    for name in ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md"):
        shutil.copyfile(root / name, notes / name)


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def hashes(top):
    return {p.relative_to(top).as_posix(): digest(p) for p in sorted(top.rglob("*"))
            if p.is_file() and p != top / "manifest.json"}


def check_windows(top, work, revision):
    hip = top / "hip"
    server = hip / "llama-server.exe"
    native = hip / "gufo" / "gufo.exe"
    for cmd, required in [
        ([server, "--help"], ["--spec-default", "--mmproj", "--chat-template-kwargs"]),
        ([server, "--version"], ["G64", revision[:12]]),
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


def main(archive, sha, engine_revision, work):
    if os.name != "nt":
        raise RuntimeError("Run from a Windows x64 developer prompt")
    work.mkdir(parents=True, exist_ok=False)
    top = work / "package"
    hip = top / "hip"
    runtime = hip / "runtime"
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=SOURCE, text=True).strip()
    pin = json.loads((SOURCE / "engine64.json").read_text(encoding="utf-8"))
    if (engine_revision, sha) != (pin["commit"], pin["sha256"]):
        raise RuntimeError("Engine source/digest mismatch")
    subprocess.run(["git", "diff", "--exit-code", "--stat", engine_revision, revision, "--",
                    ".", ":(exclude)integrations/stock-studio/**", ":(exclude).github/workflows/studio-*.yml",
                    ":(exclude)*.md"], check=True, cwd=SOURCE.parents[1])
    stage_engine(archive, sha, top, SOURCE.parents[1])
    image = (hip / "gufo/gufo.exe").read_bytes()
    if hashlib.sha256(image).hexdigest() != pin["exe_sha256"]:
        raise RuntimeError("Engine executable mismatch")
    # Release builds can inline the short query comparison as two overlapping words.
    for marker in (b"event=expert_placement build=G64", b"event=studio_speed", b"chat tokens unavailable"):
        if marker not in image:
            raise RuntimeError("Missing G64 native marker " + repr(marker))
    print("G64 native markers PASS", digest(hip / "gufo/gufo.exe"))
    runtime.mkdir()
    embedded = work / "python.zip"
    urllib.request.urlretrieve(PY, embedded)
    if digest(embedded) != PY_SHA:
        raise RuntimeError("Embedded CPython archive mismatch")
    with ZipFile(embedded) as z:
        z.extractall(runtime)
    if not (runtime / "LICENSE.txt").is_file():
        raise RuntimeError("Missing embedded runtime license")
    (runtime / "python314._pth").write_text("python314.zip\n.\n", encoding="ascii")
    (runtime / "gufo-revision.txt").write_text(engine_revision + "\n", encoding="ascii")
    sources = top / "adapter-source"
    sources.mkdir()
    for name in (*MODULES, "host.cpp"):
        shutil.copyfile(SOURCE / name, sources / name)
        if name in MODULES:
            shutil.copyfile(SOURCE / name, runtime / name)
    shutil.copyfile(SOURCE / "README.md", top / "README.md")
    server = hip / "llama-server.exe"
    subprocess.run(["cl.exe", "/nologo", "/std:c++17", "/EHsc", "/MT", "/O2",
                    "/Fe:" + str(server), sources / "host.cpp", "comdlg32.lib"],
                   check=True, cwd=work, timeout=100)
    shutil.copyfile(server, hip / "Gufo-Direct.exe")
    check_windows(top, work, engine_revision)
    files = hashes(top)
    if any("fake_backend" in f or "test folder" in f or "__pycache__" in f for f in files):
        raise RuntimeError("Test files leaked into the payload")
    info = dict(adapter=revision, adapter_repository="Griggelor/OwnGufo", engine=engine_revision,
                engine_repository="Griggelor/OwnGufo", native_build=pin,
                gufo_validation_sha256=sha, python_zip_sha256=PY_SHA, sha256=files)
    manifest = top / "manifest.json"
    manifest.write_text(json.dumps(info, indent=2), encoding="utf-8")
    bundle = work / "Gufo-Studio-G64-Windows-x64.zip"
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
    print("G64 VERIFIED", digest(bundle), bundle.stat().st_size, len(expected), revision)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3], Path(sys.argv[4]).resolve())
