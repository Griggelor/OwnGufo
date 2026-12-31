"""Recompile the G88 log owner, acceptance, replay and grouping code on the host."""
import argparse
from pathlib import Path
import subprocess
import tempfile


def span(src, start, end):
    if src.count(start) != 1:
        raise ValueError(f"ambiguous source anchor {start!r}")
    i = src.index(start)
    return src[i:src.index(end, i + len(start))]


def function(src, name):
    return span(src, name, "\n}") + "\n}\n"


def replace(src, old, new):
    if src.count(old) != 1:
        raise ValueError(f"ambiguous replacement {old!r}")
    return src.replace(old, new)


def build(root):
    base = root / "src/models/nemochonk_nano"

    def read(name):
        return (base / name).read_text(encoding="utf-8")

    e, h = read("nemochonk_engine.cpp"), read("nemochonk_engine.hpp")
    k, kh = read("hip/nemochonk_kernels.hip"), read("hip/nemochonk_kernels.hpp")
    c, settle = read("hip/nemochonk_kernels_common.hpp"), read("hip/nemochonk_gdp_settle.hip")
    mega = read("hip/nemochonk_mega_gdp.hip")
    # Keep both row guards and template choices. Only the launch becomes a trace.
    run = function(mega, "GdpMegaRan GdpLayerMega(")
    run = replace(run, span(run, "  const unsigned blocks =", "  const auto run ="), "")
    run = replace(run, "GdpMegaKernel<kR, kLog, kTail><<<blocks, kMegaThreads, 0, s>>>(a);",
                  "launch = {kR, kLog, kTail};")
    fused = function(k, "bool GdpDecodeFused(")
    fused = replace(fused, span(fused, "  const int nconv =", "  return true;"),
                    "  launch = {rows, delta != nullptr, false};\n")
    # Require the production fallback's order even though Mm itself cannot run here.
    branch = span(e, "               gdp_mega(g)) {", 'gpu88_.mixer = "fused";')
    if not branch.index("Mm(sc, b.gdp_proj") < branch.index("if (!hipk::GdpDecodeFused("):
        raise ValueError("projection order changed")

    groups = function(k, "template<int M, bool kOneWave = false>\n__device__ inline int MoeGroupEntries")
    groups = replace(groups, "__builtin_amdgcn_ballot_w32(i * kWave + lane < n && id[i] == e)",
                     "vote(ids, n, i, e)")
    groups = replace(groups, 'asm("" : "+s"(m));', "(void)id;")
    regions = {
        "device": [
            span(kh, "inline constexpr std::size_t kGdpLogProj", "void GdpSettle("),
            span(c, "constexpr int kGdpHeads =", "constexpr int kConvWaves"),
            function(c, "__device__ __forceinline__ float GdpReplayedInput("),
            function(c, "constexpr int kRecurLanes ="),
            span(c, "constexpr int kRecurBlocksPerHead =", ";") + ";",
            function(settle, "constexpr int kSettleConv =").replace(
                "GdpSettleKernel(GdpSettleList A)", "GdpSettleKernel(const GdpSettleList& A)"),
            span(mega, "constexpr int kMaxRows =", ";") + ";",
            """struct GdpMegaArgs {
                int rows; unsigned* sync; WaitBound waits;
                struct { int n,k; bool tail; float* qs; } proj_w, out_w;
                float* streams; float* delta; GdpReplay replay;
            };""",
            run, fused,
            span(k, "constexpr int kExperts =", ";") + ";",
            span(k, "constexpr int kMoeGroup =", "/// The entries of ids[0..n)"),
            groups,
        ],
        "session": [span(h, "  struct LogOwners {", "  std::size_t bytes_{0};")],
        "rows": [span(h, "  static constexpr int kMaxBatchRows =", ";") + ";"],
        "log": [
            span(e, "constexpr std::size_t kLogRows =", "// Where the indexer"),
            function(e, "hipk::GdpRowLog RowLog("),
            function(e, "hipk::GdpReplay ReplayOf("),
            function(e, "Session::~Session() {"),
            function(e, "void Session::SettleRollback("),
            function(e, "void Engine::Accept(Session& s, int keep)"),
            function(e, "void Engine::NextLog()"),
            function(e, "hipk::GdpReplay Engine::TakeReplay("),
            function(e, "void Engine::KeepRows("),
        ],
        "pass": [
            span(e, "  sc.log = verify_logged_ = rows > 1;", "\n"),
            span(e, "  // the other), any other pass settles them.", "  const bool measure87"),
            span(e, "    p.prev = s.prev88_;", "    p.block = p.next;"),
        ],
    }
    source = Path(__file__).with_name("cases.cpp").read_text(encoding="utf-8")
    for marker, lines in regions.items():
        source = replace(source, f"// @{marker}", "\n".join(lines))
    return source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("g88", type=Path)
    parser.add_argument("--sanitize", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "cases.cpp"
        path.write_text(build(args.g88), encoding="utf-8")
        flags = ["-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                 "-no-pie"] if args.sanitize else ["-O2"]
        exe = path.with_suffix("")
        subprocess.run(["g++", "-std=c++20", "-fno-strict-aliasing", "-ffp-contract=off",
                        "-Wall", "-Wextra", "-Werror", "-Wno-unknown-pragmas",
                        "-Wno-unused-parameter", *flags, str(path), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True, timeout=120)


if __name__ == "__main__":
    main()
