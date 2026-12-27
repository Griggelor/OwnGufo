"""Static add / non-add epilogues for Nano's full Q8 GEMM tiles."""
UNIT = "src/models/nemochonk_nano/hip/nemochonk_prefill.hip"

CONTROL = r"""// Only a controlled field run may opt back into the original dispatch.
inline bool UseQ8Split80() {
  static const bool enabled = [] {
    const char* value = std::getenv("OWNGUFO_Q8_BASE80");
    return !value || std::strcmp(value, "1") != 0;
  }();
  return enabled;
}

template<bool XH, bool Add>
inline void ReportQ880() {
  static const bool once = [] {
    const char* trace = std::getenv("OWNGUFO_TRACE73");
    if (trace && std::strcmp(trace, "1") == 0)
      std::fprintf(stderr,
                   "event=nano_q8_80 split=%d xh=%d add=%d stage=submitted\n",
                   UseQ8Split80() ? 1 : 0, XH ? 1 : 0, Add ? 1 : 0);
    return true;
  }();
  (void)once;
}

template<bool XH>
inline void TraceQ880(bool add) {
  if (add)
    ReportQ880<XH, true>();
  else
    ReportQ880<XH, false>();
}

"""


def one(src, a, b):
    if src.count(a) != 1:
        raise ValueError(f"G80 Q8 source drift at {a}")
    return src.replace(a,b)


def specialize(src):
    src = one(src, "#include <cstring>", "#include <cstdio>\n#include <cstdlib>\n#include <cstring>")
    start = src.index("template<int TMW, int NW, int NA, bool Full, bool XH = false, bool Conv = false,")
    stop = src.index("// ---- router",start)
    kernel = src[start:stop]
    new = one(kernel, "bool YH = false>", "bool YH = false, int Add = -1>")
    anchor = "  // YH: y holds F16"
    new = one(new, anchor, """  static_assert(Add == -1 || (Full && !Conv && !YH && (Add == 0 || Add == 1)));
""" + anchor)
    new = one(new, "!YH && g.ep == static_cast<int>(Epilogue::kAdd)",
              "!YH && (Add == 1 || (Add < 0 && g.ep == static_cast<int>(Epilogue::kAdd)))")
    new = one(new, "if (ep == Epilogue::kAdd)",
              "if (Add == 1 || (Add < 0 && ep == Epilogue::kAdd))")
    new = one(new, "v[e] = ep == Epilogue::kRelu2 ?", "v[e] = Add != 1 && ep == Epilogue::kRelu2 ?")
    src = one(src,kernel,new)
    anchor = "/// Whole token tiles in one launch"
    src = one(src, anchor, CONTROL + anchor)
    launch = """    GemmQ8RegWKernel<TMW, NW, TMW, true, XH, Conv, YH>
        <<<full * Blocks(g.n, kBn), NW * kWave, 0, s>>>(a);"""

    def call(idx):
        return "    " + launch.replace("\n", "\n    ").replace("Conv, YH>", f"Conv, YH, {idx}>")
    return one(src, launch, """    if constexpr (!Conv && !YH) {
      // Only whole FP32 output tiles. Same stream, operands and grid.
      if (!UseQ8Split80()) {
""" + call(-1) + """
      } else if (g.ep == static_cast<int>(Epilogue::kAdd)) {
""" + call(1) + """
      } else {
""" + call(0) + """
      }
      TraceQ880<XH>(g.ep == static_cast<int>(Epilogue::kAdd));
    } else {
""" + "  " + launch.replace("\n","\n  ") + """
    }""")
