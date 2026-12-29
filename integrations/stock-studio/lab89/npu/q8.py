"""Run Gufo Q8Gemm host pack/plan on CPU, without XRT, downloaded weights or HIP."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    if len(sys.argv) != 2 or not __debug__:
        raise SystemExit("python3 -I -B q8.py CLEAN")
    root = Path(sys.argv[1])
    path = root/"src/platform/npu/q8_gemm.cpp"
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    if sha256(raw).hexdigest() != "09f2df6273017c644dd6ed6b038081b1fdf127e9346d4c937c9d37b7b2c8339a":
        raise ValueError(f"{path} hash")
    s = raw.decode("utf8")
    layout = s[s.index("constexpr int kStreams"):s.index("}  // namespace")]
    methods = s[s.index("  int Upload("):s.index("  const Instructions& Stream(")]
    methods += s[s.index("  void Pack("):s.index("  void Unpack(")]
    body = Path(__file__).with_name("q8.cpp.in").read_text(encoding="utf-8")
    source = body.replace("@LAYOUT@", layout).replace("@METHODS@", methods)
    with tempfile.TemporaryDirectory() as work:
        exe = Path(work)/"probe"
        subprocess.run(["g++", "-std=c++20", "-Wall", "-Wextra", "-Werror", "-O2",
                        "-fsanitize=undefined,address", "-fno-sanitize-recover=all",
                        "-no-pie", "-x", "c++", "-", "-o", exe], input=source, text=True, check=True)
        subprocess.run([exe], check=True)


if __name__ == "__main__":
    main()
