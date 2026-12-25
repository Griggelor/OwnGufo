"""Offline assembly of the two pinned Windows Actions inputs. Only the inner adapter ZIP is used."""
from pathlib import Path
import json
import shutil
import sys
from zipfile import ZipFile

from adapter_config import FIXED, FIXED_LABEL, identity
from build65 import HOSTS, MODULES, PY_SHA, digest, hashes, write_checked
from pack_gufo import package_gufo

ADAPTER = "a29d3d0ef8b50a34850499042ad867e7001747bf381642936f483baf45e6b453"
SOURCE = "5a0fa5622f7fa299970aba8ddfd60c76537eb145"
UPSTREAM = "c8fe0858e60a2ae5194e2ba7855acabcc70977b2"
ENGINE = "7ad9684498ad684bfa0e798a4a3f6c0def73d2be724757447462a417c2e08d16"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def stage_engine(archive, root):
    home = root / "gufo"
    package_gufo(home, archive=archive, expected_sha256=ENGINE)
    require(identity(home) == (FIXED_LABEL, FIXED), "Unexpected upstream EXE")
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


def assemble(adapter, engine, root, target):
    require(digest(adapter) == ADAPTER, "Wrong adapter ZIP")
    root.mkdir(exist_ok=False, parents=True)
    with ZipFile(adapter) as z:
        z.extractall(root)
    manifest = root / "manifest.json"
    info = json.loads(manifest.read_bytes())
    require(info["adapter"] == "G66" and info["source"] == SOURCE and
            info["runtime_sha256"] == PY_SHA and info["engine"] is None and
            info["sha256"] == hashes(root), "Bad adapter manifest")
    a = root / "Adapter"
    require(digest(a / HOSTS[0]) == digest(a / HOSTS[1]), "Host mismatch")
    for n in MODULES:
        code = (a / "runtime" / n).read_bytes()
        compile(code, n, "exec")
        require(code.replace(b"\r\n", b"\n") == Path(__file__).with_name(n).read_bytes().replace(
            b"\r\n", b"\n"), "Different adapter module " + n)
    stage_engine(engine, root)
    info.update(adapter_zip_sha256=ADAPTER, engine="gufo-org/gufo CI " + UPSTREAM,
                engine_zip_sha256=ENGINE, engine_exe_sha256=FIXED, sha256=hashes(root))
    manifest.write_text(json.dumps(info, indent=2), encoding="utf-8")
    write_checked(root, target)


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit("Usage: assemble66.py ADAPTER_ZIP WINDOWS_CI_ZIP FRESH_FOLDER FULL_ZIP")
    assemble(*map(Path, sys.argv[1:]))
