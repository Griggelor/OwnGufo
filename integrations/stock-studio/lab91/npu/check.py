"""Model-free test of Q8 input fanout for the pinned Gufo plan and packer."""
import ast
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def pinned(path, digest):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    if sha256(raw).hexdigest() != digest:
        raise ValueError(f"source mismatch {path.name}")
    return raw.decode("utf8")


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError("unexpected source anchor")
    return text.replace(old, new)


def compact(host, kernel):
    # A separate dispatch library is mandatory. The stock stride selects
    # stream s rather than bank s//8 and would read outside the packed range.
    host = replace(host, "p->kp == 1 ? 1 : kStreams", "p->kp")
    host = replace(host, "p.kc = (chunks", '''if (p.kp > 2)
        throw Error("not a two-bank matrix");
      p.kc = (chunks''')
    host = replace(host, "j.Copies() == 1 ? 0 : slice * p.Sets()", "slice")
    start = host.index("      if (j.Copies() > 1)")
    end = host.index("\n    }\n  }", start)
    host = host[:start] + host[end:]
    kernel = replace(kernel, "a_base + a_ss * s,", "a_base + a_ss * (s // 8),")
    return host, kernel


def probe(host, kernel, namespace):
    # Reuse the production offset expression as the address selector. Only
    # accept the two audited shapes. No IRON, generated DLL or device call.
    expr, = [ast.unparse(c.args[1]) for c in ast.walk(ast.parse(kernel))
             if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == "tap"
             and ast.unparse(c.args[0]) == "A_WORDS"]
    if expr not in ("a_base + a_ss * s", "a_base + a_ss * (s // 8)"):
        raise ValueError("unsupported activation address")
    layout = host[host.index("constexpr int kStreams"):host.index("}  // namespace")]
    methods = host[host.index("  int Upload("):host.index("  const Instructions& Stream(")]
    methods += host[host.index("  void Pack("):host.index("  void Unpack(")]
    # Include the actual A stride used by Stream.
    stride, = [line.strip().rstrip(",") for line in host.splitlines()
               if "j.Copies() == 1 ? 0 : std::int32_t" in line]
    return "namespace " + namespace + " {\n" + layout + """
struct Probe {
  Buffer a = Buffer(kABytes), c = Buffer(kCBytes), arena;
  std::size_t arena_used{};
  std::vector<Matrix> matrices;
  std::vector<std::int16_t> q;
  explicit Probe(std::size_t n) : arena(n) {}
""" + methods + """
};
std::size_t offset(const Job& j, int s) {
  const int ga = 2 * j.g * j.p->kc;
  const auto a_base = j.a_words;
  const auto a_ss = """ + stride + """;
  return 4 * (""" + expr.replace("//", "/") + """);
}
}
"""


def main():
    if len(sys.argv) != 2 or not __debug__:
        raise SystemExit("use python3 -I -B check.py <clean Gufo 4da5cd87>")
    base = Path(sys.argv[1]) / "src/platform/npu"
    host = pinned(base / "q8_gemm.cpp", "09f2df6273017c644dd6ed6b038081b1fdf127e9346d4c937c9d37b7b2c8339a")
    kernel = pinned(base / "kernels/q8gemm/q8gemm.py", "e00dbf13179827ea13db126f4501e5f55ec63729b3663a079fb98f5aceec2192")
    revised, two = compact(host, kernel)
    body = (HERE / "fanout.cpp.in").read_text()
    code = replace(body, "@PACKERS@", probe(host, kernel, "control") + probe(revised, two, "paired"))
    with tempfile.TemporaryDirectory() as work:
        exe = Path(work) / "fanout"
        subprocess.run(["g++", "-x", "c++", "-std=c++20", "-O2", "-ffp-contract=off",
                        "-Wall", "-Wextra", "-Werror", "-fno-sanitize-recover=all",
                        "-fsanitize=address,undefined", "-no-pie", "-", "-o", exe],
                       input=code, text=True, check=True, timeout=90, cwd=work)
        subprocess.run([exe], check=True, timeout=120)


if __name__ == "__main__":
    main()
