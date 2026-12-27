"""G79 Nano MTP single-session path, applied after G73 and index overlays."""
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = "src/models/nemochonk_nano/"


def once(src, key, replacement):
    if src.count(key) != 1:
        raise ValueError(f"G79 MTP anchor count {src.count(key)}: {key!r}")
    return src.replace(key, replacement)


def engine(src):
    # Keep one vocabulary check for both token transports. Verify's pass is
    # the only one with verify_session_ set and follow=false in solo decoding.
    anchor = "  void CopyTokens(hipStream_t s, const std::int32_t* src, int n) {"
    src = once(src, anchor, "  static void Validate79(const std::int32_t* src, int n) {")
    check = '    Check(hipEventSynchronize(copied), "token staging");'
    src = once(src, check, "  }\n" + anchor + "\n    Validate79(src, n);\n" + check)
    copy = "  sc.CopyTokens(stream_, tokens_host, rows);"
    src = once(src, copy, """  static_assert(kMaxVerifyRows == hipk::kVerifyIds79);
  const bool inline79 = solo79_ && !follow && !sc.prefill && verify_session_ == &s &&
                        rows > 0 && rows <= kMaxVerifyRows && token_embd_.k == 3072;
  if (inline79)
    Scratch::Validate79(tokens_host, rows);
  else
    sc.CopyTokens(stream_, tokens_host, rows);""")
    embed = "  hipk::EmbedQ8(stream_, token_embd_, sc.tokens, rows, sc.streams);\n  ApplyInputRows(s,"
    src = once(src, embed, """  if (inline79) {
    hipk::EmbedVerify79(stream_, token_embd_, tokens_host, rows, sc.streams, sc.tokens);
    Check(hipPeekAtLastError(), "inline verification ids");
    solo79_->inline_ids = 1;
  } else {
    hipk::EmbedQ8(stream_, token_embd_, sc.tokens, rows, sc.streams);
  }
  ApplyInputRows(s,""")
    # For one text lane MtpInput can read h_last_ / the preceding step's
    # distinct draft_hidden_ row directly, exactly as MtpRows does. Preserve
    # the original copy for mixed input rows, batches and other callers.
    start = src.index("void Engine::MtpDraftBatch(")
    part = src[start:]
    part = once(part, "  hipk::CopyRegions(st, hin);", """  const bool direct79 = solo79_ && n == 1 && !inputs;
  if (!direct79) hipk::CopyRegions(st, hin);""")
    part = once(part, "nullptr, n, sc.xf, lane_h_, mtp_enorm_,",
                "nullptr, n, sc.xf, direct79 ? hin.src[0] : lane_h_, mtp_enorm_,")
    part = once(part, "    Mm(sc, mtp_eh_proj_,", """    if (direct79) ++solo79_->direct;
    Mm(sc, mtp_eh_proj_,""")
    src = src[:start] + part
    for name, sync in (("MtpDraftTop", "draft top"), ("MtpDraftLanes", "draft pick")):
        start = src.index("void Engine::" + name + "(")
        end = src.index("\n}", start)
        part = src[start:end]
        first = part.index(") {\n") + 4
        part = part[:first] + """  auto* cost79 = solo79_ && solo79_->trace ? solo79_ : nullptr;
  if (cost79) cost79->BeginDraft();
""" + part[first:]
        call = f'  Synchronize("{sync}");'
        part = once(part, call, "  if (cost79) cost79->BeginWait();\n" + call +
                    "\n  if (cost79) cost79->EndDraft();")
        src = src[:start] + part + src[end:]
    mark = "  verify_session_ = &s;"
    return once(src, mark, mark + """
  if (solo79_ && solo79_->trace) solo79_->BeginVerify(rows, tree_mode);""")


def transform(name, src):
    if not name.startswith(BASE):
        return src
    leaf = name[len(BASE):]
    if leaf == "hip/nemochonk_kernels.hpp":
        anchor = "/// out[t][0..k) = dequantized row ids[t]"
        return once(src, anchor, """inline constexpr int kVerifyIds79 = 8;
void EmbedVerify79(hipStream_t s, const Q8Matrix& w, const std::int32_t* src,
                   int rows, float* streams, std::int32_t* dst);

""" + anchor)
    if leaf == "hip/nemochonk_mega_misc.hip":
        # Generate the inline specialization from the same pinned arithmetic
        # body without altering the existing kernel or its other callers.
        inc = '#include "src/models/nemochonk_nano/hip/nemochonk_mega_misc.hpp"'
        src = once(src, inc, inc.replace("mega_misc", "kernels") + "\n" + inc)
        a = src.index("__global__ __launch_bounds__(256) void EmbedRowKernel(")
        b = src.index("\n}", a) + 2
        original = src[a:b]
        fused = once(original, "EmbedRowKernel(", "EmbedVerifyKernel79(")
        fused = once(fused, "const std::int32_t* __restrict__ ids,",
                     "MtpIds args, std::int32_t* __restrict__ dst,")
        fused = once(fused, "  const std::size_t row = static_cast<std::size_t>(ids[t]);",
                     """  const std::size_t row = static_cast<std::size_t>(args.id[t]);
  if (threadIdx.x == 0) dst[t] = args.id[t];""")
        src = src[:b] + "\n\n" + fused + src[b:]
        anchor = "bool EmbedRows(hipStream_t s,"
        return once(src, anchor, (HERE / "mtp_ids.inc").read_text() + "\n" + anchor)
    if leaf == "nemochonk_engine.hpp":
        src = once(src, "#include <array>", "#include <array>\n#include <chrono>\n#include <cstdio>")
        anchor = "  static constexpr int kMaxVerifyRows = 8;"
        return once(src, anchor, anchor + "\n" + (HERE / "mtp_cost.inc").read_text())
    if leaf == "nemochonk_engine.cpp":
        return engine(src)
    if leaf == "nemochonk_speculative.hpp":
        src = once(src, "void Finish(std::size_t proposed, std::size_t accepted) {",
                   "void Finish(std::size_t proposed, std::size_t accepted, const Engine::Cost79& cost79) {")
        src = once(src, "    if (proposed && Measure()) {", "    if (Measure()) {")
        log = '      std::fprintf(stderr, "event=nano_drafts'
        return once(src, log, """      cost79.Report(label, proposed, accepted, static_cast<long long>(us));
      if (!proposed) return;
""" + log)
    if leaf == "nemochonk_runner.cpp":
        mark = "        speculative::SpeculativeVerifier::StepResult result;"
        src = once(src, mark, "        Engine::Cost79 cost79;\n" + mark)
        mark = "          spec_->SetBatchSessions(1);"
        src = once(src, mark, mark + """
          const bool solo79 = ::gufo::hip::strict68::Enabled();
          cost79.trace = solo79 && NanoFeedback73::Measure();
          Engine::Solo79 scope79(*access_->engine, solo79 ? &cost79 : nullptr);""")
        mark = "            spec_->SettleAll();\n          }"
        src = once(src, mark, mark + "\n          cost79.Settled();")
        return once(src, "feedback73.Finish(step.draft_tokens, step.draft_accepted_tokens);",
                    "feedback73.Finish(step.draft_tokens, step.draft_accepted_tokens, cost79);")
    return src
