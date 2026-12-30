"""Experimental Qwen4 input staging on disposable source copies only."""
import hashlib
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
SOURCE = Path("src/families/qwen/qwen4exp_mmq/mmvq.hip.cpp")
PIN = "d4c3021689faa354a15dab630d7dd8c4af100a0b424942a7ad27c227c3141fc3"

STAGE = """  // One owner per group of 8 bytes. 3 planes make neighboring
  // lanes read neighboring 32-bit words. 256 participating threads.
  static_assert(S % 8 == 0);
  __shared__ volatile int first[T][S][32];
  __shared__ volatile int second[T][S][32];
  __shared__ volatile float scale[T][S][32];
#pragma unroll
  for (int t = 0; t < T; ++t)
#pragma unroll
    for (int i = 0; i < S; i += 8) {
      const int s = i + threadIdx.x / 32;
      const auto& b = x[t * B + lane / 4 + 8 * s];
      int words[2];
      __builtin_memcpy(words, b.qs + offset, 8);
      first[t][s][lane] = words[0];
      second[t][s][lane] = words[1];
      scale[t][s][lane] = __low2float(b.ds);
    }
  __syncthreads();
"""


def variant(text, rolled=False):
    if hashlib.sha256(text.encode()).hexdigest() != PIN:
        raise ValueError("unexpected G83 input")
    start = text.index("  int input[T][S][2];", text.index("// G83:"))
    end = text.index("#pragma unroll 1", start)
    tail = text[end:text.index("template<int K, int T = 1>", end)]
    result = tail
    for before, after in (("input[t][s][0]", "first[t][s][lane]"),
                          ("input[t][s][1]", "second[t][s][lane]"),
                          ("scale[t][s]", "scale[t][s][lane]")):
        if result.count(before) != 1:
            raise ValueError("drift " + before)
        result = result.replace(before, after)
    if rolled:
        # Keep a single set of accumulators live and issue the next
        # row's reads only after the last token has consumed this row.
        begin = result.index("    float sums[R][T]")
        dot = result.index("#pragma unroll\n      for (int s", begin)
        fetch = result.index("    if (row + step", dot)
        end_row = result.index("  }\n}", fetch)
        result = (result[:begin] + """#pragma unroll 1
    for (int t = 0; t < T; ++t) {
      float sums[R] = {};
""" + result[dot:fetch].replace("sums[r][t]", "sums[r]") + """
      if (t + 1 == T && row + step < rows)
        load(row + step);
#pragma unroll
      for (int r = 0; r < R; ++r) {
        const float reduced = warp_reduce_sum<32>(sums[r]);
        if (lane == 0)
          y[t * rows + row + r] = reduced;
      }
    }
""" + result[end_row:])
    return text[:start] + STAGE + result + text[end+len(tail):]


def host(root, rolled):
    print("LDS rolled", rolled)
    code = variant((root/SOURCE).read_text(), rolled)
    start = code.index("template<int K, int T>\n__launch_bounds__(256) static", code.index("// G83:"))
    kernel = code[start:code.index("template<int K, int T = 1>", start)]
    dispatch = runpy.run_path(str(HERE.parents[1]/"native83/qwen.py"))["DISPATCH"]
    driver = (HERE.parent/"qwen/check.cpp").read_text()
    driver = driver.replace('#include "device.inc"', '''static bool stage;
#define __shared__ static
#define __syncthreads() do { if (stage) return; } while (false)
#include "device.inc"''')
    driver = driver.replace("    for (int tid = 255;", """    for (bool fill : {true,false})
    for (int tid = 255;""").replace("threadIdx.x = tid;", "threadIdx.x = tid; stage = fill;")
    driver = driver.replace("if (call * 128 != rows * T)", "if (stage ? call != 0 : call * 128 != rows * T)")
    if driver.count("stage = fill") != 1 or kernel.count("__syncthreads();") != 1:
        raise ValueError("unexpected staging")
    with tempfile.TemporaryDirectory() as work:
        path = Path(work)
        (path/"host.cpp").write_text(driver)
        (path/"dispatch.inc").write_text(dispatch)
        for corrupt in (False, True):
            body = kernel.replace("words[1]", "words[0]") if corrupt else kernel
            (path/"device.inc").write_text(body)
            subprocess.run(["g++", "-std=c++20", "-O2", "-ffp-contract=off", "-Wall", "-Wextra",
                            "-Wno-unknown-pragmas", "-Werror", "-fno-sanitize-recover=all",
                            "-fsanitize=address,undefined", "-no-pie", "host.cpp", "-o", "test"],
                           cwd=work, check=True, timeout=100)
            p = subprocess.run([path/"test"], capture_output=True, text=True, timeout=100)
            if corrupt:
                if p.returncode != 3 or "mismatch K=" not in p.stderr:
                    raise RuntimeError("incorrect second word not detected")
                print("wrong LDS word rejected")
            elif p.returncode:
                raise RuntimeError(p.stderr)
            else:
                print(p.stdout, end="")


if __name__ == "__main__":
    for rolled in (True, False):
        host(Path(sys.argv[1]), rolled)
