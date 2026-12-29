"""Offline-Nachweis mit echtem Kontrollfluss und simulierten HIP-Aufrufen."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
DIGESTS = {
    "alloc.inc": "429853a620c858b182e23ddc9b55165c28ef6849745073e30a1de226ccc185f0",
    "alloc82.inc": "65915a364e51ee3f9da2ac075a0aec221f8f061d60352059fe0e4c1ef5a0491d",
    "state.inc": "0e6a8e62ab55c31774b9b0174ead7628a786b449cb2e726d3638639b19406ae9",
}


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Unerwartete Trefferzahl für {old!r}")
    return text.replace(old, new)


def run(args, variant, expected):
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        alloc = "alloc82.inc" if args.g82 else "alloc.inc"
        for name in (alloc, "state.inc"):
            digest = DIGESTS[name]
            body = (ROOT / name).read_text(encoding="utf-8")
            if hashlib.sha256(body.encode()).hexdigest() != digest:
                raise ValueError(f"Veränderte Referenz {name}")
            if args.source and body not in args.source.read_text(encoding="utf-8"):
                raise ValueError(f"{name} weicht vom angegebenen Quelltext ab")
            if variant and name == alloc:
                body = replace_once(body, "    allocs.push_back(p);", """    try {
      allocs.push_back(p);
    } catch (...) {
      (void)hipFree(p);
      throw;
    }""")
            if variant and name == "state.inc":
                body = replace_once(body, "    (void)hipFree(p);\n    if (error)",
                                    "    (void)hipFree(p);\n    *st = {};\n    if (error)")
            (work / ("alloc.inc" if name == alloc else name)).write_text(body, encoding="utf-8")
        host = (ROOT / "host.cpp").read_text(encoding="utf-8")
        if variant:
            # Simulate confirmed completion by the owner before FreeState.
            host = replace_once(host, "// Owner completion boundary.", "pending = false;")
        (work / "host.cpp").write_text(host, encoding="utf-8")
        flags = ["-std=c++20", "-Wall", "-Wextra", "-Werror", "-O1"]
        if args.sanitize:
            flags += ["-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie"]
        subprocess.run(["g++", *flags, "host.cpp", "-o", "probe"], cwd=work, check=True, timeout=60)
        result = subprocess.run([str(work / "probe")], cwd=work, check=True, timeout=10,
                                stdout=subprocess.PIPE, text=True)
        if result.stdout.splitlines() != expected:
            raise RuntimeError(f"Abweichender Verlauf {result.stdout!r}")
        print("Gegenprobe" if variant else ("G82" if args.g82 else "G64"), *expected)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="optionale dflash2.cpp für Quellabgleich")
    parser.add_argument("--g82", action="store_true", help="G82-Quellbasis vor den Overlays")
    parser.add_argument("--sanitize", action="store_true")
    options = parser.parse_args()
    run(options, False, ["registry_orphans=1", "stale_view=1", "pending_at_release=1"])
    run(options, True, ["registry_orphans=0", "stale_view=0", "pending_at_release=0"])
