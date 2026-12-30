"""Preserve BF16 target rows and give DFlash2 its own counted Q8_0 head."""
from hashlib import sha256
from pathlib import Path
import sys

BASE = Path("src/families/qwen/qwen4exp_engine")
MODEL = "rocm/device_model.cpp"
ATTACH = "dflash2_attach.cpp"
PINS = {
    MODEL: "ee785791416e1472404e94cac4c9d8e10ca66dbafab89c911c4220450317542e",
    ATTACH: "ab081e4c61e650cf0ea5fc1b4cb5d92aab626cd50e7ab467a40cedd8df3da7b1",
}

# The normal Dense path reads BF16 directly. No Q8/Q6 planar sketch may
# bypass it. Both measurement and upload walk the same Uploader::Model.
DRAFT = """    // G85: only DFlash2 reads this Q8_0 copy. The target stays BF16.
    if (!mtp && w.config.hidden_size == 2048 && !tied &&
        !w.output.format_state && w.output.type == core::GgmlType::kBF16)
      u.dflash_q8 = CopyAsQ8_0(w.output, /*bf16=*/true);
"""
PLAN = """  if (!mtp && w.config.hidden_size == 2048 && !planned_tied_head_ &&
      !w.output.format_state && w.output.type == core::GgmlType::kBF16)
    output_.type = core::GgmlType::kBF16;
"""
BIND = """  if (!uploaded.dflash_q8.empty() &&
      !m->UseDraftSource(uploaded.dflash_q8, error_msg))
    return nullptr;
"""
LOG = r'''  if (dflash_ && device_->output().type == core::GgmlType::kBF16 &&
      head.data != device_->output().data)
    std::fprintf(stderr, "event=qwen_head85 target=bf16 draft=q8_0\n");
'''


def apply(root):
    root = root.resolve(strict=True)
    paths = {k: root / BASE / k for k in PINS}
    src = {}
    for key, path in paths.items():
        if path.resolve(strict=True) != path:
            raise ValueError("G85 linked Qwen source " + key)
        src[key] = path.read_text(encoding="utf-8")
        if sha256(src[key].encode()).hexdigest() != PINS[key]:
            raise ValueError("G85 Qwen input drift " + key)

    def edit(key, old, new):
        if src[key].count(old) != 1:
            raise ValueError("G85 Qwen anchor " + old)
        src[key] = src[key].replace(old, new)

    edit(MODEL, "  DeviceTensor output_q6k;", "  DeviceTensor output_q6k;\n  DeviceTensor dflash_q8;")
    start = "    // A Q6_K head is projected in its own bytes"
    edit(MODEL, start, DRAFT + start)
    anchor = "  stored.type = output_.type;"
    edit(MODEL, anchor, PLAN + anchor)
    anchor = "  m->output_q6k_ = uploaded.output_q6k;\n"
    edit(MODEL, anchor, anchor + BIND)
    edit(ATTACH, "#include <string>", "#include <cstdio>\n#include <string>")
    edit(ATTACH, "  // Q8_0 output()).", "  // Q8_0 draft source, separate for a BF16 target).")
    edit(ATTACH, "head_q6k ? device_->output_q6k() : device_->output();",
         "head_q6k ? device_->output_q6k() : device_->draft_source();")
    edit(ATTACH, "  return dflash_ != nullptr;", LOG + "  return dflash_ != nullptr;")
    for key, path in paths.items():
        path.write_bytes(src[key].encode())
        print("G85 Qwen", key, sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    apply(Path(sys.argv[1]))
