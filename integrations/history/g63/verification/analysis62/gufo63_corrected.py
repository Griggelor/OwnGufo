"""Repack only two authenticated, pinned GitHub Actions inputs. No mixed engine files."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import sys
import urllib.request
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "gufo63"))
from pack_gufo import _sha256, _extract_safely

SOURCE = "0c2b9356f51c1a3fa84124d604e5b51604bdd6fa"
VALIDATION = "9f4234ceb876d2a1e820a52972aef0dcc395e953be1ff92933bdf8f8abb76f42"
STABLE = "e11a8c3731d5e007f295827690592455d410cc42e93fd42cfa0cf2f20c53589a"
INNER = "36b5933cdfe6b887cea52553864753644832e6f441c23af9e37c7632b2a6a525"


def check(path, expected):
    if _sha256(path) != expected:
        raise RuntimeError(f"Unverified archive {path.name}")


def main():
    stable, upstream, work = map(lambda x: Path(x).resolve(), sys.argv[1:4])
    check(stable, STABLE)
    check(upstream, VALIDATION)
    work.mkdir(parents=True, exist_ok=False)
    top = work / "content"
    with ZipFile(stable) as z:
        inner = Path(z.extract("Gufo-Studio-G63-Windows-x64.zip", work))
    check(inner, INNER)
    with ZipFile(inner) as z:
        for name in z.namelist():
            if name.startswith(("hip/gufo/", "gufo-notices/")):
                continue
            z.extract(name, top)
    engine = top / "hip" / "gufo"
    engine.mkdir()
    _extract_safely(upstream, engine)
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
        target = notes / name
        if len(sys.argv) > 4:
            shutil.copyfile(Path(sys.argv[4]) / name, target)
        else:
            urllib.request.urlretrieve(f"https://raw.githubusercontent.com/gufo-org/gufo/{SOURCE}/{name}", target)
    for path in (top / "hip/runtime/bridge.py", top / "adapter-source/bridge.py"):
        text = path.read_text(encoding="utf-8").replace("Gufo v0.44.0", "Gufo 0c2b935").replace("Gufo 0.44.0", "Gufo 0c2b935")
        path.write_text(text, encoding="utf-8")
    readme = top / "README.md"
    text = readme.read_text(encoding="utf-8").replace("Gufo v0.44.0", "Gufo 0c2b935")
    text = "\n".join(line for line in text.splitlines() if not line.startswith(("- Die Windows-Version", "[Gufo]")))
    readme.write_text("# G63b · Windows-Prüfbau von Gufo\n\n"
                      "Dieser Build enthält den Langkontext-Fix #2331. Die Modellprüfung auf der 8060S steht aus. "
                      "Das gesamte Paket in einen neuen Ordner entpacken. Keine anderen DLLs ergänzen.\n\n"
                      + text.replace("](gufo_model.py)", "](adapter-source/gufo_model.py)") +
                      "\n\n[Gufo-Quelle](https://github.com/gufo-org/gufo/tree/" + SOURCE +
                      ") · [Windows-Prüfung](https://github.com/gufo-org/gufo/actions/runs/51052066626)\n", encoding="utf-8")
    if os.name == "nt":
        for args in (["--version"], ["serve", "llm", "--help"]):
            result = subprocess.run([str(engine / "gufo.exe"), *args], cwd=engine, timeout=40,
                                    capture_output=True, check=True)
            usage = result.stdout + result.stderr
            if len(args) == 1:
                print("G63b native version", usage[:200])
            elif not all(flag.encode() in usage for flag in ("--context", "--mmproj", "--mtp-model",
                                                             "--sessions", "--dflash-model", "--served-model-name")):
                raise RuntimeError("Native Gufo flags missing")
        result = subprocess.run([str(top / "hip/llama-server.exe"), "--version"], capture_output=True,
                                timeout=10, check=True)
        if b"0c2b935" not in result.stdout:
            raise RuntimeError("Adapter provenance mismatch")
        print("G63b adapter and native Gufo CLI passed")
    old = json.loads((top / "manifest.json").read_text())
    hashes = {p.relative_to(top).as_posix(): _sha256(p) for p in top.rglob("*")
              if p.is_file() and p != top / "manifest.json"}
    for key, digest in old["sha256"].items():
        if key.startswith(("hip/", "adapter-source/")) and not key.startswith("hip/gufo/") and not key.endswith("/bridge.py"):
            if hashes.get(key) != digest:
                raise RuntimeError("Unexpected adapter change " + key)
    info = {"adapter": old["adapter"], "base": INNER, "upstream": SOURCE,
            "gufo_validation_sha256": VALIDATION, "python_zip_sha256": old["python_zip_sha256"],
            "sha256": hashes}
    (top / "manifest.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    out = work / "Gufo-Studio-G63b-Windows-x64.zip"
    with ZipFile(out, "x", ZIP_DEFLATED, compresslevel=5) as z:
        for f in sorted(top.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(top).as_posix())
    with ZipFile(out) as z:
        for name, value in hashes.items():
            with z.open(name) as part:
                if hashlib.file_digest(part, "sha256").hexdigest() != value:
                    raise RuntimeError(name)
    print("G63b VERIFIED", _sha256(out), out.stat().st_size, len(hashes) + 1)


if __name__ == "__main__":
    main()
