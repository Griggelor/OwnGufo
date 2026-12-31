"""L06. Run against the G88 scanner and its actual SSE2 fallback."""
import argparse
from pathlib import Path
import subprocess
import tempfile


def section(text, first, after):
    if text.count(first) != 1:
        raise ValueError(f"G88 source drift at {first!r}")
    i = text.index(first)
    return text[i:text.index(after, i)]


def generate(root):
    base = root / "src/models/nemochonk_nano"
    source = (base / "nemochonk_speculative.cpp").read_text(encoding="utf-8")
    header = (base / "nemochonk_speculative.hpp").read_text(encoding="utf-8")
    scan = section(source, "/// Context lookup:", "}  // namespace")
    fall = section(scan, "/// Context lookup:", "// Treat current as the pending")
    guard = 'if (__builtin_cpu_supports("avx2"))'
    if fall.count(guard) != 1:
        raise ValueError("unexpected scanner")
    stub = Path(__file__).with_name("cases.cpp").read_text(encoding="utf-8")
    g88 = section(header, "struct Lookup87 {", "// Per slot. The verifier") + scan
    return stub.replace("// @g88", g88).replace("// @sse2", fall.replace(guard, "if (false)"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("g88", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--bench", action="store_true")
    mode.add_argument("--sanitize", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "index.cpp"
        path.write_text(generate(args.g88), encoding="utf-8")
        binary = path.with_suffix("")
        flags = ["-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                 "-no-pie"] if args.sanitize else ["-O3"]
        subprocess.run(["g++", "-std=c++20", "-Wall", "-Wextra", "-Werror", *flags,
                        str(path), "-o", str(binary)], check=True)
        subprocess.run([str(binary)] + (["--bench"] if args.bench else []),
                       check=True, timeout=120)


if __name__ == "__main__":
    main()
