"""Bound the Qwen image staging buffer after the G82R2 overlay."""
import hashlib
from pathlib import Path
import sys

SOURCE = "src/families/qwen/vision/encoder.hip"
PIN = "539c72e9046a7d4fc29c9b2db352c0529bbd5ed61999e104b64e11a66327cb58"


def transform(s):
    def edit(old, new):
        nonlocal s
        if s.count(old) != 1:
            raise ValueError(f"unexpected vision anchor {old!r}")
        s = s.replace(old, new)

    edit("#include <cstring>", "#include <cstdio>\n#include <cstring>")
    edit("  void Copy(void* destination", """  static constexpr std::size_t Capacity(std::size_t bytes) {
    return std::min(bytes, kBytes);
  }

  void Copy(void* destination""")
    edit("capacity_(std::min(bytes, kBytes))", "capacity_(Capacity(bytes))")

    # Reuse the native shape/payload predicate. The 64-bit pixel bound
    # precedes all products for grouping and all narrowing conversions.
    start = s.index("    if (image->width == 0")
    stop = s.index("    const std::uint32_t height = image->height", start)
    check = s[start:stop]
    edit(check, "")
    signature = "std::shared_ptr<const Encoder::Embedding> Encoder::Encode("
    edit(signature, """static void ValidateVisionGrid(const core::Image* image) {
""" + check.replace("if (image->width", "if (!image || image->width") + """}

""" + signature)
    edit("  const auto* const images = &image;", """  ValidateVisionGrid(&image);
  const auto* const images = &image;""")
    edit("  while (embeddings.size() < images.size()) {", """  for (const auto* image : images)
    ValidateVisionGrid(image);
  while (embeddings.size() < images.size()) {""")

    edit("  std::size_t pixel_bytes = 0;", """  std::size_t largest_image = 0;
  std::size_t pixel_bytes = 0;""")
    edit("    items.push_back(\n        {{static_cast", """    // The encoder admits at most 8192 padded rows, except for a single
    // image (up to 65536). Check before narrowing or accumulating offsets.
    const std::size_t limit = images.size() == 1 ? 65536 : kBatchPatches;
    if (positions.size() + ops::PaddedRows(height * width) > limit)
      throw std::invalid_argument("Qwen vision batch exceeds row budget");
    largest_image = std::max(largest_image, image->pixels.size());
    items.push_back(
        {{static_cast""")
    device = """  impl_->Upload();
  const auto stream = impl_->stream;
"""
    edit(device, "")
    edit("  const Allocation scratch(scratch_bytes);", """  // PinnedUpload synchronizes each chunk before the next write. All
  // images share the same host buffer, as does the full positions copy.
  const auto upload_bytes = PinnedUpload::Capacity(
      std::max(largest_image, positions.size() * sizeof(positions[0])));
  const auto prior_upload_bytes = PinnedUpload::Capacity(std::max(pixel_bytes, positions_at));
""" + device + "  const Allocation scratch(scratch_bytes);")
    edit("PinnedUpload upload(stream, std::max(pixel_bytes, positions_at));",
         "PinnedUpload upload(stream, upload_bytes);")
    edit("  return embeddings;\n}\n\nvoid PrepareForServing", r'''  std::fprintf(stderr,
               "event=qwen_vision82 images=%zu patches=%zu padded=%zu scratch_bytes=%zu "
               "upload_bytes=%zu prior_upload_bytes=%zu\n",
               images.size(), pixel_bytes / kPatchPixels, positions.size(),
               scratch_bytes, upload_bytes, prior_upload_bytes);
  return embeddings;
}

void PrepareForServing''')
    return s


def apply(root: Path):
    root = root.resolve(strict=True)
    path = root / SOURCE
    if path.resolve() != path:
        raise ValueError("unexpected vision source link")
    raw = path.read_bytes()
    lf = raw.replace(b"\r\n", b"\n")
    if hashlib.sha256(lf).hexdigest() != PIN:
        raise ValueError(f"G82R2 input mismatch {SOURCE}")
    data = transform(lf.decode()).encode()
    path.write_bytes(data if raw == lf else data.replace(b"\n", b"\r\n"))


if __name__ == "__main__":
    apply(Path(sys.argv[1]))
