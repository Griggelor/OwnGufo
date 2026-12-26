"""Apply the G72 delta to gufo 9f626137. Reuse the audited G71 transformations."""
import argparse
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("wave71", HERE.parent / "native71/apply.py")
prev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prev)
FILES = prev.FILES = prev.base.FILES = json.loads((HERE / "blobs.json").read_text())
MANAGED, HEADER, once = prev.MANAGED, prev.HEADER, prev.once
SPEC = "src/models/nemochonk_nano/nemochonk_speculative.cpp"
PINS = "src/runtime/hip/host_allocations.cpp"
LEAF = "src/platform/os/os_info.cpp"


def lookup(src):
    start = src.index("std::vector<sampling::TokenId> LookupDrafts(")
    end = src.index("\n}  // namespace", start)
    src = once(src, src[start:end], (HERE / "lookup.inc").read_text())
    src = once(src, """      std::vector<sampling::TokenId> ctx(hist.begin(), hist.end());
      ctx.push_back(current_token);
      if (!LookupDrafts(ctx, Engine::kDraftDepth, Engine::kLookupDepth).empty())""",
               """      if (!LookupDrafts(hist, current_token, Engine::kDraftDepth,
                        Engine::kLookupDepth).empty())""")
    return once(src, """    std::vector<sampling::TokenId> ctx(hist.begin(), hist.end());
    ctx.push_back(prompt_tokens.back());
    hit = LookupDrafts(ctx, at_most(Engine::kDraftDepth),
                       at_most(Engine::kLookupDepth));""",
                r"""    hit = LookupDrafts(hist, prompt_tokens.back(), at_most(Engine::kDraftDepth),
                       at_most(Engine::kLookupDepth));
    if (!hit.empty() && ::gufo::hip::strict68::Enabled()) {
      [[maybe_unused]] static const int first_hit =
          std::fprintf(stderr, "event=nano_lookup hit=1\n");
    }""")


def direct(src):
    # Windows PinHostPages always returns -1. Avoid committing, touching
    # and freeing a throwaway buffer before taking the same HIP fallback.
    src = once(src, "namespace gufo::hip {", """namespace gufo::platform {
bool DirectHostPin() noexcept;
}

namespace gufo::hip {""")
    src = once(src, """  void* data = platform::CommitZeroedPages(bytes);
  if (!data)
    return hipErrorOutOfMemory;
  const int pin = platform::PinHostPages(data, bytes);
  if (pin < 0) {""", """  void* data = nullptr;
  int pin = -1;
  if (!platform::DirectHostPin()) {
    data = platform::CommitZeroedPages(bytes);
    if (!data)
      return hipErrorOutOfMemory;
    pin = platform::PinHostPages(data, bytes);
    if (pin < 0) {
      platform::ReleaseCommittedPages(data, bytes);
      data = nullptr;
    }
  }
  if (pin < 0) {""")
    return once(src,
        "    platform::ReleaseCommittedPages(data, bytes);\n    if (!strict71::HostFits",
        "    if (!strict71::HostFits")


def transform(name, raw):
    # #2615 is upstream. Check its inputs, but never reapply the hunks.
    if name in prev.LOAD_FIX or name in ("src/platform/os/page_pin_windows.cpp",
                                         "src/runtime/hip/transfer_pool.cpp", "src/ext/memory_need.hpp"):
        return raw
    src = prev.transform(name, raw)
    if name == SPEC:
        return lookup(src)
    if name == LEAF:
        return once(src, "std::uint64_t LiveCommitBytes() {", """bool DirectHostPin() noexcept {
#if defined(_WIN32)
  return true;
#else
  return false;
#endif
}

std::uint64_t LiveCommitBytes() {""")
    if name == PINS:
        return direct(src)
    if name == prev.CACHE:
        # Keep injected hooks. Strict mode does not credit hypothetical
        # page-file expansion or query free disk space on the hot path.
        return once(src, "    hooks.available_commit = platform::AvailableCommitBytes;",
                    """    hooks.available_commit = strict68::Enabled()
        ? +[]() -> std::optional<std::uint64_t> { return platform::LiveCommitBytes(); }
        : platform::AvailableCommitBytes;""")
    if name == "src/runtime/hip/scratch_arena.cpp":
        src = once(src, "namespace gufo::hip::strict68 {", """namespace gufo::platform {
std::uint64_t StrictAvailableBytes();
}
namespace gufo::hip::strict68 {""")
        return once(src, "    const auto now = Clock::now();", r"""    // A cached GPU credit cannot waive the current host commit floor.
    if (platform::StrictAvailableBytes() < kHostFloor) {
      credit = 0;
      std::fprintf(stderr, "event=strict_vram phase=%s result=deny reason=host\n", phase);
      return false;
    }
    const auto now = Clock::now();""")
    if name in (prev.RUNNER, prev.ENGINE):
        src = once(src, "need.managed_bytes ||",
                   "need.managed_bytes || need.npu_bytes ||")
        src = once(src, "Add(need.state_bytes, need.growth_bytes)",
                   "Add(Add(need.state_bytes, need.growth_bytes), need.later_bytes)")
        src = once(src, '"host_bytes=%llu error_bytes=%llu gpu_bytes=%llu',
                   '"host_bytes=%llu error_bytes=%llu gpu_bytes=%llu later_bytes=%llu')
        src = once(src, "u(*need.error_bytes), u(gpu));",
                   "u(*need.error_bytes), u(gpu), u(need.later_bytes));")
        if name == prev.RUNNER:
            # Nano's measured 371 MiB excludes transfer streams. Besides
            # the sessions+1 pool the same backing eagerly constructs two
            # restore lanes and one background lane, even for one session.
            src = once(src, "gufo::hip::PlanComponentTransfers(sessions).native_streams,",
                       """Add(gufo::hip::PlanComponentTransfers(sessions).native_streams,
          ::gufo::hip::strict68::Enabled() ? 3 : 0),""")
            src = once(src, "      vision_->Encode(inputs, vision_stream_, hooks);",
                       r"""      vision_->Encode(inputs, vision_stream_, hooks);
      if (!encoded.empty() && ::gufo::hip::strict68::Enabled())
        std::fprintf(stderr, "event=nano_vision encoded=%zu\n", encoded.size());""")
    if name == prev.NANO:
        for label, sync in (("top", '  Synchronize("draft top");'),
                            ("lanes", '  Synchronize("draft pick");\n  for (int r = 0; r < n; ++r) {')):
            line = sync.splitlines()[0]
            log = r"""
  if (::gufo::hip::strict68::Enabled()) {
    [[maybe_unused]] static const int first_head =
        std::fprintf(stderr, "event=nano_mtp source=SOURCE\n");
  }""".replace("SOURCE", label)
            src = once(src, sync, line + log + sync[len(line):])
    return src


prev.base.transform = transform


def apply(root):
    prev.apply(root)
    print("G72 in-place Nano lookup, host pin and commit guards installed")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root", type=Path)
    apply(cli.parse_args().root)
