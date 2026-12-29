"""G82R3. Borrow idle n-gram slots without reducing the original row capacity."""
import hashlib
from pathlib import Path

SOURCE = "src/families/qwen/qwen4exp_model/ngram.cpp"
PIN = "d43f2197a75a0a0463190c7a0d0d34dc73c874ac91e0ef33bbe8639a955c3080"


def transform(src):
    # The table serializes StartRead and forbids a second outstanding gather.
    # All workers are idle until we publish active_ and release mutex_.
    # Large gathers keep the original worker fast path and independent locks.
    before = """      if (!ReadCached(job.row, job.dst))
        return false;"""
    if src.count(before) != 1:
        raise ValueError("unexpected n-gram lookup")
    src = src.replace(before, r'''      if (!ReadCached(job.row, job.dst)) {
        if (resident_ || cache_count_ < 2)
          return false;
        const auto slot = [this](std::uint32_t key) {
          return (key * 2654435761U) & (cache_count_ - 1);
        };
        const auto home = slot(job.row);
        const auto other = home ^ 1U;
        const auto& current = cache_entries_[home];
        auto& peer = cache_entries_[other];
        auto* spare = cache_rows_.data() + other * row_bytes_;
        if (!peer.valid || peer.row != job.row) {
          // Copy only a complete old home line to an unclaimed neighbour.
          // A worker for that neighbour unconditionally takes it back.
          if (current.valid && slot(current.row) == home &&
              (!peer.valid || slot(peer.row) == home)) {
            std::memcpy(spare, cache_rows_.data() + home * row_bytes_, row_bytes_);
            peer.row = current.row;
            peer.valid = true;
          }
          return false;
        }
        DecodeRow(spare, job.dst, job.row);
        // Power-of-two milestones across the process, never row IDs.
        static std::atomic<std::uint64_t> borrowed{0};
        const auto count = borrowed.fetch_add(1, std::memory_order_relaxed) + 1;
        if (std::has_single_bit(count))
          std::fprintf(stderr, "event=qwen_borrow82 hits=%llu\n",
                       static_cast<unsigned long long>(count));
      }''')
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
