"""Install Nano's stateless AVX2 suffix scan in a disposable G85 tree."""
from hashlib import sha256
from pathlib import Path
import sys

SOURCE = "src/models/nemochonk_nano/nemochonk_speculative.cpp"
PIN = "4df07d2412a54334bf94b6a28de65098d57467e788285de8ee51e2636609f71c"
GUARD = "#if defined(__x86_64__) && (defined(__clang__) || defined(__GNUC__))"

SCAN = """
// AVX2 packs within each 128-bit lane. Restore chronological groups of four
// before extracting bits, so the highest bit is always the newest match.
__attribute__((target("avx2")))
inline __m256i Packed86(const std::int32_t* p, __m256i key) {
  const auto a = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(p));
  const auto b = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(p + 8));
  const auto c = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(p + 16));
  const auto d = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(p + 24));
  return _mm256_packs_epi16(
      _mm256_packs_epi32(_mm256_cmpeq_epi32(a, key), _mm256_cmpeq_epi32(b, key)),
      _mm256_packs_epi32(_mm256_cmpeq_epi32(c, key), _mm256_cmpeq_epi32(d, key)));
}

template <std::size_t Limit, class Consider>
__attribute__((target("avx2")))
void Scan86(std::span<const std::int32_t> history, sampling::TokenId current,
            std::size_t first, std::size_t offset, std::size_t& end,
            const std::size_t& best_len, const Consider& consider) {
  const auto tail = _mm256_set1_epi32(std::bit_cast<std::int32_t>(current));
  const auto pivot = _mm256_set1_epi32(history[history.size() - offset]);
  const auto order = _mm256_setr_epi32(0, 4, 1, 5, 2, 6, 3, 7);
  const auto lo = first - kLookupMinMatch;
  // Older ties cannot win. After finding a match, require its preceding
  // ID as well. Stop at a partial block so even this load stays in-window.
  std::size_t required = 7;
  auto key = _mm256_set1_epi32(history[history.size() - required]);
  while (end >= lo + required + 32 && best_len < Limit) {
    const auto* p = history.data() + end - 32;
    const auto possible = Packed86(p - required, key);
    if (!_mm256_movemask_epi8(possible)) {
      end -= 32;
      continue;
    }
    const auto both = _mm256_and_si256(Packed86(p, tail), Packed86(p - offset, pivot));
    const auto mask = _mm256_permutevar8x32_epi32(_mm256_and_si256(possible, both), order);
    unsigned hits = static_cast<unsigned>(_mm256_movemask_epi8(mask));
    while (hits && best_len < Limit) {
      const auto bit = std::bit_width(hits) - 1u;
      consider(end - 31 + bit);
      hits ^= 1u << bit;
    }
    if (best_len > required && best_len < Limit) {
      required = best_len;
      key = _mm256_set1_epi32(history[history.size() - required]);
    }
    end -= 32;
  }
}
#endif

"""


def transform(src):
    if sha256(src.encode()).hexdigest() != PIN:
        raise ValueError("G86 Nano lookup requires pinned G85 speculative.cpp")
    src = src.replace("#include <emmintrin.h>", "#include <emmintrin.h>\n" + GUARD +
                      "\n#include <immintrin.h>\n#endif")
    anchor = "template <std::size_t Limit81>"
    src = src.replace(anchor, GUARD + SCAN + anchor)
    start = src.index("  const auto mask16 =")
    offset = src.index("  // Choose a different", start)
    pivot = src.index("  const auto pivot =", offset)
    end = src.index("\n#endif", pivot)
    fallback = src[start:offset] + src[pivot:end]
    src = (src[:start] + src[offset:pivot] + GUARD + """
  if (__builtin_cpu_supports("avx2")) {
    Scan86<Limit81>(history, current, first, offset, end, best_len, consider);
  } else
#endif
  {
""" + "".join("  " + line for line in fallback.splitlines(True)) +
           "\n  }" + src[end:])
    return src.replace("Combine two disposable 16-bit masks", "Build disposable 32-bit masks")


def apply(root):
    path = root / SOURCE
    updated = transform(path.read_text(encoding="utf-8"))
    path.write_bytes(updated.encode())
    print("G86 Nano AVX2 lookup installed", sha256(updated.encode()).hexdigest())


if __name__ == "__main__":
    apply(Path(sys.argv[1]))
