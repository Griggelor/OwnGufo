"""G83 Nano context copies. Apply once to a disposable G82R3 build tree."""
from hashlib import sha256
from pathlib import Path
import sys

SOURCE = "src/models/nemochonk_nano/nemochonk_speculative.cpp"
# Anchor only the shared implementation. Independent G83 overlays may edit
# other parts of this translation unit.
R3 = "4a04211fb50eb9d753249aa7d56576079ca039af888388e79e7a5b2f9c9e0d6f"


def fragment(src):
    start = src.index("/// Context lookup:")
    return src[start:src.index("\n}  // namespace", start)]


def transform(src):
    if sha256(fragment(src).encode()).hexdigest() != R3:
        raise ValueError("G83 requires the pinned G82R3 Nano lookup")
    for call in ("Find81<kLookupMinMatch>(hist, current_token, Engine::kDraftDepth)",
                 "!LookupDrafts(hist, current_token, Engine::kDraftDepth,",
                 "hit = LookupDrafts(hist, prompt_tokens.back(), at_most(Engine::kDraftDepth),"):
        if src.count(call) != 1:
            raise ValueError("G83 Nano lookup call changed: " + call)

    def edit(old, new):
        nonlocal src
        if src.count(old) != 1:
            raise ValueError("G83 Nano lookup drift: " + old[:80])
        src = src.replace(old, new)

    edit("kLookupWindow = 16384;", "kLookupWindow = 262144;")
    # Keep both the scalar path and the fast newest-candidate check. All
    # surviving lanes must match the preceding seven IDs, also for the probe.
    edit("    std::size_t len = 1;\n    const auto limit = std::min(Limit81, end - lo);", """    if (!std::equal(history.data() + end - kLookupMinMatch,
                    history.data() + end - 1, history.data() + n - kLookupMinMatch))
      return;
    std::size_t len = kLookupMinMatch;
    const auto limit = std::min(Limit81, end - lo);""")
    edit("    if (len >= kLookupMinMatch && len > best_len) {", "    if (len > best_len) {")
    edit("Build a disposable 16-bit index", "Combine two disposable 16-bit masks")
    edit("    best_end = end;\n    best_len = Limit81;", "    return {Limit81, end};")
    edit("""  const auto head = _mm_set1_epi32(history[n - kLookupMinMatch]);
  // Bits 0..15 represent ends [end-15,end]. Both comparisons are necessary
  // for any match, including overlapping matches that draft current itself.
  while (end >= first + 15 && best_len < Limit81) {
    unsigned hits = mask16(history.data() + end - 16, tail);
    if (hits)
      hits &= mask16(history.data() + end - 15 - kLookupMinMatch, head);""",
         """  // Choose a different interior ID when possible. This rejects long
  // uniform runs even if the first and last IDs of the suffix are equal.
  static_assert(kLookupMinMatch == 8);
  std::size_t offset = 1;
  while (offset < 6 && static_cast<sampling::TokenId>(history[n - 1 - offset]) == current)
    ++offset;
  const auto pivot = _mm_set1_epi32(history[n - 1 - offset]);
  const auto head = _mm_set1_epi32(history[n - kLookupMinMatch]);
  // Bit i means exclusive end (end - 31 + i). The oldest load starts
  // at end - 39 >= lo and the newest ends before the pending token.
  while (end >= first + 31 && best_len < Limit81) {
    const auto* p = history.data() + end - 32;
    const auto mask32 = [&](const std::int32_t* q, __m128i key) {
      return mask16(q, key) | (mask16(q + 16, key) << 16);
    };
    unsigned hits = mask32(p, tail);
    if (hits)
      hits &= mask32(p - offset, pivot) & mask32(p - 7, head);""")
    edit("      consider(end - 15 + bit);", "      consider(end - 31 + bit);")
    edit("    end -= 16;", "    end -= 32;")
    edit("bool* expansion = nullptr) {\n  if (expansion)", """bool* expansion = nullptr,
    bool* beyond16k = nullptr) {
  if (beyond16k) *beyond16k = false;
  if (expansion)""")
    edit("  if (expansion) *expansion = best_len < kLookupLong && take > depth;", """  if (beyond16k && take && n > 16384)
    *beyond16k = best_end - best_len < n - 16384;
  if (expansion) *expansion = best_len < kLookupLong && take > depth;""")
    edit("    hit = LookupDrafts(hist,", """    bool beyond16k = false;
    hit = LookupDrafts(hist,""")
    edit("? nullptr : feedback73.Expansion());", "? nullptr : feedback73.Expansion(), &beyond16k);")
    edit("      [[maybe_unused]] static const int first_hit =", r"""      if (beyond16k) {
        [[maybe_unused]] static const int first_far83 =
            std::fprintf(stderr, "event=nano_lookup83 window=262144 beyond16k=1\n");
      }
      [[maybe_unused]] static const int first_hit =""")
    return src


def apply(root):
    path = root / SOURCE
    updated = transform(path.read_text(encoding="utf-8"))
    path.write_bytes(updated.encode())
    print("G83 Nano exact probe and longest context copy window=262144 installed")


if __name__ == "__main__":
    apply(Path(sys.argv[1]))
