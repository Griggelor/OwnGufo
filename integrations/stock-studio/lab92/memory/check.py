"""Probe the G83 CLI and the actual generated load expressions on a copy."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

PATCH = Path(__file__).resolve().parents[2] / "native83" / "memory.py"
HIP = Path("src/models/nemochonk_nano/hip")
NAMES = ["nemochonk_" + suffix for suffix in (
    "kernels_common.hpp", "mega_gdp.hip", "sparse_gemv.hip",
    "kernels.hip", "mega_batch.hip",
)]
HEADER = "nemochonk_load_once.hpp"
EXPECTED = [
    "1f4620ca6b32b5108994fa1ca1d83701261ea1588091c848fa3420c06cf5a246",
    "459e2a3c88cf2e37a27748b5dcd47af65c5f57d83ae818049079d93f943f9505",
    "920838e5bf358dafb80ffb0984f66d890d5019c0e2cb01367ed00dc9346e7ca1",
    "6d3a1a2addd1925d78da429c25e408619fe66cc1a4b8da47f2a82dbb35aabd41",
]


def run(root, error=None):
    before = {p: p.read_bytes() for p in (root / HIP).iterdir()}
    result = subprocess.run([sys.executable, "-B", PATCH, root], text=True,
                            capture_output=True, timeout=15)
    after = {p: p.read_bytes() for p in (root / HIP).iterdir()}
    if error:
        assert result.returncode and error in result.stderr, result
        assert before == after, "a rejected input was modified"
        return
    assert result.returncode == 0, result.stderr
    assert after.keys() - before.keys() == {root / HIP / HEADER}
    for name in NAMES[3:]:
        assert after[root / HIP / name] == before[root / HIP / name]
    for name, digest in zip(NAMES[:3] + [HEADER], EXPECTED, strict=True):
        assert hashlib.sha256(after[root / HIP / name]).hexdigest() == digest, name


def snippet(source, start, end):
    return source[source.index(start):source.index(end, source.index(start))]


def host(root):
    base = root / HIP
    common, gdp, sparse = [(base / n).read_text() for n in NAMES[:3]]
    assert common.count("LoadOnce(") == gdp.count("LoadOnce(") == sparse.count("LoadOnce(") == 1
    assert "if (off < k) {" in common[common.index("void GemvQ8Rows("):common.index("LoadOnce(")]
    # Instrument the call sites, keeping the real header's ordinary host fallback.
    (root / "hip").mkdir()
    (root / "hip/hip_runtime.h").write_text("#define __device__\n#define __forceinline__ inline\n")
    src = (Path(__file__).with_name("probe.cpp.in").read_text()
           .replace("@COMMON@", snippet(common, "constexpr bool kOnce =", "if constexpr (kTail)"))
           .replace("@GDP@", snippet(gdp, "q[g][it] = LoadOnce", "sc[g][it] ="))
           .replace("@SPARSE@", snippet(sparse, "if (need == 0 || !live)", "for (int i = 0; i < 16; ++i) {")))
    for mutant in (False, True):
        probe = src.replace("kTokens != 8 || kExact", "true") if mutant else src
        (root / "probe.cpp").write_text(probe)
        subprocess.run(["c++", "-std=c++20", "-O2", "-I", root, "-I", base,
                        root / "probe.cpp", "-o", root / "probe"], check=True, timeout=30)
        status = subprocess.run([root / "probe"], timeout=10).returncode
        assert status == (3 if mutant else 0), (mutant, status)


def check(r3):
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        base = root / HIP
        base.mkdir(parents=True)
        for name in NAMES:
            shutil.copyfile(r3 / HIP / name, base / name)
        for name in NAMES:
            path = base / name
            data = path.read_bytes()
            path.write_bytes(data + b"\n")
            run(root, "expected G82R3 input " + name)
            path.write_bytes(data)
        run(root)
        run(root, "already present")
        host(root)
        (base / HEADER).unlink()
        for name in NAMES:
            content = (r3 / HIP / name).read_bytes().replace(b"\r\n", b"\n")
            (base / name).write_bytes(content.replace(b"\n", b"\r\n"))
        run(root)
    print("G83 memory: pins, drift, replay, CRLF, host paths and mutation passed")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("check.py requires assertions")
    check(Path(sys.argv[1]).resolve())
