"""Generate one self-contained HIP unit from the pinned Nano G86/G87 kernels."""
import argparse
from hashlib import sha256
from pathlib import Path

HIP = Path("src/models/nemochonk_nano/hip")
# G87 adds a declaration and the dispatch only. The extracted functions agree.
REVISIONS = {
    ("ab83890ea6c94dbf58f8fd31203c7786fb761d7a7527d5b869ee5f29b7b570c4",
     "bdf1c760216a45081b447a77bc2acf0129d419f70fda5c9dded4bbdcbd4e9c9f"),
    ("cc4cf5bca229e01e12310458972cfa42721f93d4934accc15afe64552304bae9",
     "e8fedfad3a5f3ad21a1bb2edfb778bf94e0d405c8f9432ee457d803524ea0990"),
}
COMMON = "1f4620ca6b32b5108994fa1ca1d83701261ea1588091c848fa3420c06cf5a246"
LOAD = "6d3a1a2addd1925d78da429c25e408619fe66cc1a4b8da47f2a82dbb35aabd41"


def section(src, begin, end):
    start = src.index(begin)
    return src[start:src.index(end, start)]


def generate(root):
    base = root.resolve(strict=True) / HIP
    inputs = []
    hashes = []
    for name in ("kernels.hpp", "kernels.hip", "kernels_common.hpp", "load_once.hpp"):
        p = base / ("nemochonk_" + name)
        if p.resolve(strict=True) != p:
            raise ValueError(f"linked Nano input {name}")
        data = p.read_bytes().replace(b"\r\n", b"\n")
        hashes.append(sha256(data).hexdigest())
        inputs.append(data.decode())
    if tuple(hashes[:2]) not in REVISIONS or hashes[2:] != [COMMON, LOAD]:
        raise ValueError("expected Nano G86/G87 HIP inputs including G83 LoadOnce")
    h, unit, common, load = inputs
    source = "".join([
        "// gufo contributors, MIT. Extracted from NemoChonk Nano. See LICENSE.\n",
        "#include <hip/hip_runtime.h>\n#include <hip/hip_fp16.h>\n",
        "#include <cmath>\n#include <cstddef>\n#include <cstdint>\n#include <type_traits>\n",
        "namespace {\n",
        section(h, "[[nodiscard]] constexpr int Q8RowStride", "/// Repacked MXFP4"),
        section(h, "enum class Epilogue", "\n\n"),
        "\n",
        section(h, "inline constexpr int kQ8TailCols", "[[nodiscard]] inline bool HasQ8TailRoom"),
        section(load, "template<class T>", "}  // namespace"),
        section(common, "constexpr int kWave", "constexpr int kEmbd"),
        section(unit, "template<int kTokens, int kRows = kGemvRowsPerWave", "/// grid (blocks, regions)"),
        "}  // namespace\n",
        Path(__file__).with_suffix(".inc").read_text(encoding="utf-8"),
    ])
    return source.encode()


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("root", type=Path)
    parser.add_argument("--emit-hip", required=True, type=Path)
    args = parser.parse_args()
    data = generate(args.root)
    out = args.emit_hip
    if out.suffix != ".hip" or out.is_symlink() or out.resolve().is_relative_to(args.root.resolve() / "src"):
        raise ValueError("expected a .hip output outside src")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    print("HEAD96 HIP SHA256", sha256(data).hexdigest())


if __name__ == "__main__":
    main()
