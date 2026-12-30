"""Install exact reuse of synchronized Nano target rows after native86/lookup."""
from hashlib import sha256
from pathlib import Path
import sys

BASE = Path("src/models/nemochonk_nano")
PINS = {
    "nemochonk_speculative.cpp": "049caea2752929b8aa4f297476aa41b2d41bd516b81afbf0394521dce93f49fc",
    "nemochonk_runner.cpp": "87f61d01d63ef3ccd6199bfa98d80b3c35e072858c5be16da9a48cc63af7b985",
    "nemochonk_engine.hpp": "3b2bce5e3312d8d902ea64ab8901350bd93757652604578cc147242b2d970fa2",
    "nemochonk_engine.cpp": "1f52df52ea83f132ca93f5bb913045ca1b30a8f4348765681e8dc99605b85180",
    "nemochonk_coupled.cpp": "db055fdc662ad44cb766755a8778e465c0cbc89e15f444b90a253e6928a5c2da",
    "nemochonk_coupled.hpp": "bb1d3934728acdcfe31bb6996e6ea6374133924307681ec83741747e87aef057",
    "hip/nemochonk_coupled.hip": "c4ff016c043812e0f934acaed69ccec06cab106e154b72a3f3a6891e6037ee2c",
}

WINNERS = r"""// Only immediately after ListRows in the locked single-executor path.
// Near already synchronized this stream. Require every raw winner, including
// the lowest id on a tie. Padding requires ArgmaxHost's full validation.
static bool Winners86(Engine& e, std::span<const ListedRow> listed,
                      std::size_t rows, std::size_t vocab,
                      std::vector<sampling::TokenId>& out) {
  if (!e.solo79_ || !rows || listed.size() != rows || vocab != kVocabRow)
    return false;
  static const bool enabled = [] {
    const auto* v = std::getenv("OWNGUFO_ARGMAX86");
    return !v || std::string_view(v) != "1";
  }();
  if (!enabled) return false;
  for (const auto& row : listed)
    if (!row.whole || row.top.empty() || row.winner86 < 0 ||
        static_cast<std::size_t>(row.winner86) >= vocab)
      return false;
  e.CheckedCompletion86("listed argmax");
  out.resize(rows);
  for (std::size_t i = 0; i < rows; ++i)
    out[i] = static_cast<sampling::TokenId>(listed[i].winner86);
  e.solo79_->reuse86 += static_cast<int>(rows);
  return true;
}

"""

MAKE = """  out.top.reserve(static_cast<std::size_t>(row.count));
  int best = -1;
  for (int i = 0; i < row.count; ++i) {
    const int id = row.ids[i];
    const float value = row.values[i];
    if (id < 0 || static_cast<std::uint32_t>(id) >= Config::kVocab || !std::isfinite(value) || value > row.max)
      return {};
    if (value == row.max && (best < 0 || id < best)) best = id;
    out.top.push_back({static_cast<sampling::TokenId>(id), value});
  }
  if (best < 0) return {};
  out.winner86 = best;
  out.token_order86 = linear86;
  out.whole = true;
  out.mass = row.mass;
  if (linear86) {
    // Match the dense sampler's vocabulary order exactly, once per row.
    std::sort(out.top.begin(), out.top.end(), [](const auto& a, const auto& b) {
      return a.token < b.token;
    });
    for (std::size_t i = 1; i < out.top.size(); ++i)
      if (out.top[i].token == out.top[i - 1].token) return {};
    return out;
  }
"""

REPORT = r"""      std::fprintf(stderr,
                   "event=nano_verify86 source=%s rows=%d listed=%d overflow=%d reuse=%d "
                   "compact=%d full=%d bonus_compact=%d bonus_full=%d\n",
                   label, rows, listed86, overflow86, reuse86, compact86, full86,
                   bonus_compact86, bonus_full86);
"""


def apply(root):
    paths = {k: root / BASE / k for k in PINS}
    src = {k: p.read_text(encoding="utf-8") for k, p in paths.items()}
    for key, pin in PINS.items():
        if sha256(src[key].encode()).hexdigest() != pin:
            raise ValueError("G86 verify input drift " + key)

    def edit(key, old, new):
        if src[key].count(old) != 1:
            raise ValueError((key, old))
        src[key] = src[key].replace(old, new)

    h = "nemochonk_engine.hpp"
    edit(h, "  void Synchronize(const char* what);",
         "  void Synchronize(const char* what);\n  void CheckedCompletion86(const char* what);")
    edit(h, "    int trend84 =", """    int listed86 = 0, overflow86 = 0, reuse86 = 0;
    int compact86 = 0, full86 = 0, bonus_compact86 = 0, bonus_full86 = 0;
    int trend84 =""")
    mark = '      std::fprintf(stderr,\n                   "event=nano_cost79'
    edit(h, mark, REPORT + mark)
    edit("nemochonk_engine.cpp", """  Check(hipStreamSynchronize(stream_), what);
  if (TakeWaitError())""", """  Check(hipStreamSynchronize(stream_), what);
  CheckedCompletion86(what);
}

void Engine::CheckedCompletion86(const char* what) {
  if (TakeWaitError())""")

    h, c = "nemochonk_coupled.hpp", "nemochonk_coupled.cpp"
    edit(h, "struct FilteredRows {\n  float window{0.0f}, inv_t{0.0f};",
         "struct FilteredRows {\n  float window{0.0f}, inv_t{0.0f};\n  bool linear86{false};")
    edit(h, "best first.\nstruct ListedRow", "best first unless token_order86.\nstruct ListedRow")
    edit(h, "  std::vector<sampling::LogitCandidate> top;", """  std::vector<sampling::LogitCandidate> top;
  int winner86{-1};
  bool token_order86{false};""")
    sig = "ListedRow MakeListedRow(const hipk::NearRow& row"
    edit(h, sig + ");", sig + ", bool linear86 = false);")
    edit(c, sig + ")", sig + ", bool linear86)")
    start = src[c].index("  out.whole = true;", src[c].index(sig))
    end = src[c].index("  std::sort(out.top.begin()", start)
    edit(c, src[c][start:end], MAKE)
    edit(c, "if (!row.whole || n < least)", "if (row.token_order86 || !row.whole || n < least)")
    edit(c, "FilteredRows{.window = window, .inv_t = 0};",
         "FilteredRows{.window = window, .inv_t = 0, .linear86 = true};")
    edit(c, "    if (auto old = RankedTarget83", """    if (row.token_order86) return std::nullopt;
    if (auto old = RankedTarget83""")
    edit(c, """  auto ordered = row.top;
  std::sort(ordered.begin(), ordered.end(), [](const auto& a, const auto& b) {
    return a.token < b.token;
  });""", """  std::vector<sampling::LogitCandidate> scratch;
  if (!row.token_order86) {
    scratch = row.top;
    std::sort(scratch.begin(), scratch.end(), [](const auto& a, const auto& b) {
      return a.token < b.token;
    });
  }
  const auto& ordered = row.token_order86 ? row.top : scratch;""")
    edit("nemochonk_runner.cpp", "          {&rule, 1}));",
         "          {&rule, 1}), f->linear86);")

    s = "nemochonk_speculative.cpp"
    edit(s, "        x->listed_.push_back(MakeListedRow(*near++));", """      {
        if (auto* cost = shared.engine().solo79_) {
          ++cost->listed86;
          if (near->count > hipk::kNearCap) ++cost->overflow86;
        }
        x->listed_.push_back(MakeListedRow(*near++, x->filtered_->linear86));
      }""")
    edit(s, "  if (const auto target = ListedDistribution(row, sampler))",
         """  const auto target = ListedDistribution(row, sampler);
  if (auto* cost = shared_->engine().solo79_)
    ++(target ? cost->bonus_compact86 : cost->bonus_full86);
  if (target)""")
    edit(s, "  if (!target)\n    return ISpeculativeTargetExecutor::VerifySampledToken(",
         """  if (auto* cost = shared_->engine().solo79_)
    ++(target ? cost->compact86 : cost->full86);
  if (!target)
    return ISpeculativeTargetExecutor::VerifySampledToken(""")
    mark = "speculative::VerificationChunkResult\nNemoChonkTargetExecutor::ForwardVerificationChunk("
    edit(s, mark, WINNERS + mark)
    mark = "  result.predictions = RowPredictions(shared_->verify_logits(), ids, start_pos);"
    edit(s, mark, """  if (!guided_ && !coupled_ && sampled_ && filtered_ &&
      Winners86(e, listed_, rows, VocabularySize(), result.predictions))
    return result;
""" + mark)

    # Same publication protocol as the mass path, no reductions of zeros.
    hip = "hip/nemochonk_coupled.hip"
    start = src[hip].index("  mass = SumBlock(mass, red);")
    end = src[hip].index("  if (threadIdx.x == 0) {\n    out[row].max = m;", start)
    orig = src[hip][start:end]
    edit(hip, orig, """  if (rule.inv_t > 0.0f) {
""" + "".join("  " + line for line in orig.splitlines(True)) + """  } else {
    // All threads have finished their appends before the release signal.
    __syncthreads();
    if (threadIdx.x != 0 || Signal(&sc->done_pick[row]) != kBlocks - 1)
      return;
    __atomic_thread_fence(__ATOMIC_ACQUIRE);
  }
""")

    for key, path in paths.items():
        path.write_bytes(src[key].encode())
    print("G86 Nano synchronized winners, linear ordering and no-mass collection installed")


if __name__ == "__main__":
    apply(Path(sys.argv[1]))
