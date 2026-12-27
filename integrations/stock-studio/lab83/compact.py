"""One ordered GPU list per overflow group. Generate from the pinned G82 replay."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from lab82 import prefill as ref

once = ref.once


def generate(root, hip):
    src = ref.generate(root, hip)
    dense = ref.cut(src, "__global__ __launch_bounds__(256, 3) void IndexerScoreMmaKernel(",
                    "\n}\n") + "\n}\n"
    # Both arms have partial tiles. A pointer increment past one-past-end
    # would already be invalid even if the last store were predicated off.
    safe = once(dense, "  const std::size_t step2 = static_cast<std::size_t>(ld) * 2;\n", "")
    safe = once(safe, "    float* sp = score + static_cast<std::size_t>(row_base) * ld + key;\n", "")
    if safe.count("*sp = ") != 2 or safe.count("sp += step2;") != 2:
        raise ValueError("store source drift")
    safe = safe.replace("*sp = ", "score[static_cast<std::size_t>(t) * ld + key] = ")
    safe = safe.replace("      sp += step2;\n", "")
    mapped = once(safe, "IndexerScoreMmaKernel(", "MappedScore83(const int* map, ")
    mapped = once(mapped, "int pos0, int rows,", "int pos0, int bound,")
    mapped = once(mapped, "  const int last_key = pos0 + min(t0 + kIdxTileTokens - 1, rows - 1);",
                  """  const int rows = map[0];
  if (rows <= t0 || rows > bound) return;
  const int last_key = pos0 + map[1 + min(t0 + kIdxTileTokens - 1, rows - 1)];""")
    # Keep packed scratch contiguous. Load the original sparse query and
    # weight rows, cap each result at its own original causal frontier.
    # Stage causal positions alongside query weights. Reuse the existing
    # block barrier and avoid sixteen global map reads per output lane.
    mapped = once(mapped, "  __shared__ float ws[", "  __shared__ int causal[kIdxTileTokens];\n  __shared__ float ws[")
    mapped = once(mapped, "    ws[tt][h] =", """    if (!h) causal[tt] = pos0 + map[1 + min(t0 + tt, rows - 1)];
    ws[tt][h] =""")
    for old, new in (("static_cast<std::size_t>(min(t0 + tt, rows - 1))",
                      "static_cast<std::size_t>(map[1 + min(t0 + tt, rows - 1)])"),
                     ("w[min(t0 + tt, rows - 1)", "w[map[1 + min(t0 + tt, rows - 1)]"),
                     ("key > pos0 + t ?", "key > causal[t-t0] ?")):
        if mapped.count(old) != (2 if old.startswith("key") else 1):
            raise ValueError("mapped score source drift")
        mapped = mapped.replace(old, new)
    if hip:
        pick = ref.cut(src, "__global__ __launch_bounds__(kTopKThreads) void TopKKernel(",
                       "\n}\n") + "\n}\n"
        pick = once(pick, "TopKKernel(", "MappedTop83(const int* map, ")
        pick = once(pick, "  const int t = blockIdx.x;", """  const int packed = blockIdx.x;
  if (packed >= map[0]) return;
  const int t = map[1 + packed];""")
        pick = once(pick, "static_cast<std::size_t>(t) * ld", "static_cast<std::size_t>(packed) * ld")
        pivot = "constexpr int kTopKSplits = 32;"
        src = once(src, pivot, pick + pivot)
    src = once(src, dense, safe + mapped)
    # Exact power-of-two scaling preserves the closed-form oracle. Using
    # a packed row for q or w alone now changes the winning set on row 33.
    src = once(src, "      w.host[t*4+3]=1;", """      const float scale = (t&1 || t==16) ? 16.f : 1.f;
      q.host[t*512+3*128+axis[3]]=scale;
      w.host[t*4+3]=1.f/scale;""")
    decl, method, tests = (HERE / "compact.inc").read_text().split("// @section")
    src = once(src, "struct Trial {", decl + "\nstruct Trial {" + method)
    src = src[:src.index("  void run(")] + tests
    return src


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--emit-hip", type=Path)
    parser.add_argument("--sanitize", action="store_true")
    args = parser.parse_args()
    data = generate(args.root, bool(args.emit_hip))
    if args.emit_hip:
        args.emit_hip.parent.mkdir(parents=True, exist_ok=True)
        args.emit_hip.write_text(data, encoding="utf-8")
        return
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "compact"
        flags = ["-fsanitize=address,undefined","-fno-sanitize-recover=all","-no-pie"] if args.sanitize else []
        subprocess.run(["g++", "-std=c++20", "-O2", "-fno-strict-aliasing", "-ffp-contract=off",
                        *flags, "-x", "c++", "-", "-o", exe], text=True, input=data, check=True, timeout=120)
        subprocess.run([exe], check=True, timeout=180)


if __name__ == "__main__":
    main()
