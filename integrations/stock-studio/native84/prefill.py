"""Install G84 selective Nano recovery on a disposable G83 build tree."""
import hashlib
from pathlib import Path
import sys

BASE = Path("src/models/nemochonk_nano")
ENGINE = BASE / "nemochonk_engine.cpp"
KERNEL = BASE / "hip/nemochonk_kernels.hip"
PINS = {
    ENGINE: "d022e097ac11124412271f082c766a6b63dc67e1487268c688bd0aca03022556",
    KERNEL: "cea97ef0d778992f38e72e3169d1d494f73e7f1629d580b4891e4e959586e321",
}


def once(src, before, after):
    if src.count(before) != 1:
        raise ValueError(f"G84 Nano prefill anchor drift: {before[:60]}")
    return src.replace(before, after)


RECOVER = """      // TopKCandKernel writes zero for a failed row and k for success.
      // Read only after the group flags have drained. A rejected launch
      // produces no counts. Bound both extra waits and fragmented replays.
      const auto recover84 = [&](int start, int n) {
        if (n <= 1 || n > 512 || f.reads84 >= 4)
          return false;
        const auto copy = hipMemcpyAsync(
            sc.lengths84, sc.count + start, sizeof(sc.lengths84[0]) * n,
            hipMemcpyDeviceToHost, st);
        const auto wait = hipStreamSynchronize(st);
        Check(copy, "Nano filter lengths");
        Check(wait, "Nano filter lengths wait");
        ++f.reads84;

        // Validate the entire plan before the first write. A missing
        // witness, invalid length or expensive plan uses the original path.
        struct Range {
          int begin, end;
        } runs[4];
        int used = 0, failed = 0;
        for (int i = 0; i < n;) {
          if (sc.lengths84[i] == C::kIdxTopK) {
            ++i;
            continue;
          }
          if (sc.lengths84[i] != 0 || used == 4)
            return false;
          const int begin = i;
          while (i < n && sc.lengths84[i] == 0)
            ++i;
          failed += i - begin;
          runs[used++] = {start + begin, start + i};
        }
        if (!failed || failed * 2 > n)
          return false;
        for (int i = 0; i < used; ++i) {
          run_dense(runs[i].begin, runs[i].end, true);
        }
        ++f.selective84;
        f.retained84 += static_cast<std::size_t>(n - failed);
        sc.filtered_rows += static_cast<std::size_t>(n - failed);
        sc.fallback_rows += static_cast<std::size_t>(failed);
        return true;
      };
"""


def _runner(src):
    # Keep the regular dense TopK for short repairs too. One check per
    # launch, before another HIP call can mask a failed submission.
    src = once(src, "const auto run_dense = [&](int r_begin, int r_end) {",
               "const auto run_dense = [&](int r_begin, int r_end, bool repair84 = false) {")
    src = once(src, "        void* topk_scratch = (nr <= 8 && used + need <= sc.score_floats)",
               """        if (repair84)
          Check(hipPeekAtLastError(), "Nano selective scores launch");
        void* topk_scratch = (!repair84 && nr <= 8 && used + need <= sc.score_floats)""")
    marker = "                   sc.count + r0, topk_scratch);"
    src = once(src, marker, marker + """
        if (repair84)
          Check(hipPeekAtLastError(), "Nano selective TopK launch");""")
    return src


def engine(src):
    start = src.index("    const auto run_dense =")
    old = src[start:src.index("    if (sc.prefill && p0 >= kFilterPromptFrom)", start)]
    src = once(src, old, _runner(old))
    marker = "  } filter80;"
    src = once(src, marker, """    std::size_t reads84{}, selective84{}, retained84{};
  } filter80;
  // Engine-owned, as for overflow80. No extra VRAM or per-pass allocation.
  std::int32_t lengths84[512];""")
    marker = "      const int width80 = f.enabled ? hipk::kFilterSlots80 : 1;"
    src = once(src, marker, RECOVER + marker)
    src = once(src, """            else
              ++f.overflows;""", """            else {
              ++f.overflows;
              if (recover84(r0, nr))
                continue;
            }""")
    src = once(src, "rejected=%zu stage=checked",
               'rejected=%zu "\n                 "reads84=%zu selective84=%zu retained84=%zu stage=checked')
    return once(src, "f.overflows, f.rejected);",
                "f.overflows, f.rejected, f.reads84, f.selective84, f.retained84);")


def dense(src):
    # A short replay can end in either half of the 32-row tile. Do not
    # form pointers into absent rows, even transiently after the final store.
    start = src.index("void IndexerScoreMmaKernel(")
    end = src.index("__device__ inline std::uint32_t OrderedKey(", start)
    old = src[start:end]
    body = once(old, "  const std::size_t step2 = static_cast<std::size_t>(ld) * 2;\n", "")
    body = once(body, "    float* sp = score + static_cast<std::size_t>(row_base) * ld + key;\n", "")
    for half in (0, 1):
        value = f"key > pos0 + t ? -INFINITY : total{half}[e];"
        body = once(body, f"        *sp = {value}\n      sp += step2;",
                    f"        score[static_cast<std::size_t>(t) * ld + key] =\n            {value}")
    return once(src, old, body)


def apply(root):
    sources = {}
    for name, pin in PINS.items():
        path = Path(root) / name
        raw = path.read_bytes().replace(b"\r\n", b"\n")
        if path.is_symlink() or hashlib.sha256(raw).hexdigest() != pin:
            raise ValueError(f"G84 Nano prefill requires G83 input {name}")
        sources[path] = (engine if name == ENGINE else dense)(raw.decode("utf-8"))
    for path, body in sources.items():
        path.write_bytes(body.encode("utf-8"))
    print("G84 Nano selective prefill installed")


if __name__ == "__main__":
    apply(Path(sys.argv[1]))
