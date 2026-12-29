"""G82R3. Borrow idle n-gram slots without reducing the original row capacity."""
import hashlib
from pathlib import Path

SOURCE = "src/families/qwen/qwen4exp_model/ngram.cpp"
PIN = "d43f2197a75a0a0463190c7a0d0d34dc73c874ac91e0ef33bbe8639a955c3080"


def transform(src):
    # The odd multiplier permutes the low bits. Pair each slot with its
    # neighbour. The even flag owns both. There is no lock across file I/O.
    a = src.index("  const std::size_t slot = (row * 2654435761U)")
    b = src.index("  return hit;", a)
    src = src[:a] + r'''  const std::size_t home = (row * 2654435761U) & (cache_count_ - 1);
  const std::size_t other = home ^ (cache_count_ > 1 ? 1U : 0U);
  auto& gate = cache_entries_[home & ~std::size_t{1}].busy;
  if (gate.test_and_set(std::memory_order_acquire))
    return false;
  const auto matches = [&](std::size_t i) {
    return cache_entries_[i].valid && cache_entries_[i].row == row;
  };
  const auto slot = matches(home) ? home : other;
  const bool hit = matches(slot);
  if (hit)
    DecodeRow(cache_rows_.data() + slot * row_bytes_, dst, row);
  gate.clear(std::memory_order_release);
  if (hit && slot != home) {
    // Process-wide milestones, never token IDs, row numbers or request data.
    static std::atomic<std::uint64_t> borrowed{0};
    const auto count = borrowed.fetch_add(1, std::memory_order_relaxed) + 1;
    if (std::has_single_bit(count))
      std::fprintf(stderr, "event=qwen_borrow82 hits=%llu\n",
                   static_cast<unsigned long long>(count));
  }
''' + src[b:]
    a = src.index("  const std::size_t slot =", src.index("bool NgramTable::ReadOne("))
    b = src.index("  if (read_row_) {", a)
    src = src[:a] + src[b:]
    a = src.index("  if (entry != nullptr &&", src.index("bool NgramTable::ReadOne("))
    b = src.index("  DecodeRow(base,", a)
    src = src[:a] + r'''  if (cache_count_ != 0) {
    const std::size_t home = (row * 2654435761U) & (cache_count_ - 1);
    const std::size_t other = home ^ (cache_count_ > 1 ? 1U : 0U);
    auto& gate = cache_entries_[home & ~std::size_t{1}].busy;
    if (!gate.test_and_set(std::memory_order_acquire)) {
      // An existing home row always wins over a borrowed row. Preserve
      // the previous home value only if the other slot has no owner.
      const auto& current = cache_entries_[home];
      const auto& peer = cache_entries_[other];
      const auto belongs = [&](std::uint32_t key) {
        return ((key * 2654435761U) & (cache_count_ - 1)) == home;
      };
      if (current.valid && current.row != row && belongs(current.row) &&
          (!peer.valid || belongs(peer.row)) && home != other) {
        std::memcpy(cache_rows_.data() + other * row_bytes_,
                    cache_rows_.data() + home * row_bytes_, row_bytes_);
        cache_entries_[other].row = current.row;
        cache_entries_[other].valid = true;
      }
      std::memcpy(cache_rows_.data() + home * row_bytes_, base, row_bytes_);
      cache_entries_[home].row = row;
      cache_entries_[home].valid = true;
      gate.clear(std::memory_order_release);
    }
  }
''' + src[b:]
    src = src.replace("  for (const auto& owner : owners)\n    owned += owner.rows;", """  for (const auto& owner : owners) {
    if (owner.rows > rows.size() - owned)
      return false;
    owned += owner.rows;
  }""")
    # Keep worker allocation failures on the existing failed-gather path.
    src = src.replace("    buf.resize(row_bytes_);", """    try {
      buf.resize(row_bytes_);
    } catch (const std::bad_alloc&) {
      return false;
    } catch (const std::length_error&) {
      return false;
    }""")
    # Reject impossible row spans before starting workers and before computing
    # a file position. Split encodings take their own addressing path.
    src = src.replace("  std::unique_ptr<NgramTable> t(new NgramTable());", """  if (!row_bytes || (!read_row && rows >
      (std::numeric_limits<std::uint64_t>::max() - file_offset) / row_bytes)) {
    if (error_msg)
      *error_msg = "n-gram row range exceeds file offsets";
    return nullptr;
  }
  std::unique_ptr<NgramTable> t(new NgramTable());""")
    src = src.replace("    t->cache_rows_.resize(t->cache_count_ * t->row_bytes_);",r'''    t->cache_rows_.resize(t->cache_count_ * t->row_bytes_);
    std::fprintf(stderr, "event=qwen_rows82 slots=%zu row_bytes=%zu pairing=%d\n",
                 t->cache_count_, row_bytes, int(t->cache_count_ > 1));''')
    return src.replace("#include <cstring>", "#include <cstdio>\n#include <cstring>")


def apply(root: Path):
    root = root.resolve(strict=True)
    path = root / SOURCE
    raw = path.read_bytes()
    lf = raw.replace(b"\r\n", b"\n")
    if path.resolve() != path or hashlib.sha256(lf).hexdigest() != PIN:
        raise ValueError(f"G82R3 input mismatch {SOURCE}")
    data = transform(lf.decode()).encode()
    path.write_bytes(data if raw == lf else data.replace(b"\n", b"\r\n"))
