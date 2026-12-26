"""Gufo cb2674bb: use the same MTP layout walk before and during the upload."""
import argparse
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = HERE / "plan.hpp"
spec = importlib.util.spec_from_file_location("port69", HERE.parent / "native69/apply.py")
port = importlib.util.module_from_spec(spec)
spec.loader.exec_module(port)
once = port.once
FILES, HEADER, MANAGED = port.FILES, port.HEADER, port.MANAGED
NANO, ENGINE = port.NANO, port.ENGINE


def transform(name, src):
    src = port.transform(name, src)
    if name != NANO:
        return src
    header = PLAN.read_text(encoding="utf-8").replace("#pragma once\n", "")
    src = once(src, f'#include "{HEADER}"', header)
    src = once(src, "  // ---- planning ----", """  static constexpr std::size_t UploadBytes() {
    return kStaging + sizeof(int);
  }
  // ---- planning ----""")
    # Keep one authority for MTP tensor layout and reuse the reader so the
    # actual upload cannot silently reopen a replacement at the same path.
    start = src.index("      const Tensor eh = mtp->eh_proj;")
    end = src.index("      const hip::WeightAllocator mtp_alloc", start)
    walk = src[start:end]
    src = once(src, walk, """      const Tensor eh = mtp->eh_proj;
      plan_mtp(M, mtp);
      if (strict && M.total() != planned_mtp)
        throw std::runtime_error("Nano MTP plan changed before upload");
""")
    opening = "      e->mtp_reader_ = core::GgufReader::OpenFile(mtp_model, &why);"
    src = once(src, opening, "      if (!strict)\n  " + opening)
    anchor = "    const hip::WeightAllocator alloc(L.total());"
    src = once(src, anchor, """    const auto plan_mtp = [](WeightLoader& M, const auto& mtp) {
""" + walk + """    };
    const bool strict = ::gufo::hip::strict68::Enabled();
    std::size_t planned_mtp = 0;
    if (strict) {
      if (mtp_model.empty())
        throw std::runtime_error("Strict Nano requires an MTP drafter");
      e->mtp_reader_ = core::GgufReader::OpenFile(mtp_model, &why);
      if (!e->mtp_reader_)
        throw std::runtime_error("Cannot open MTP for memory planning");
      auto draft = MtpWeights::Bind(*e->mtp_reader_, e->config_, &why);
      if (!draft)
        throw std::runtime_error("Invalid MTP for memory planning");
      WeightLoader measure(*e->mtp_reader_, e->stream_);
      plan_mtp(measure, draft);
      planned_mtp = measure.total();
      ::gufo::hip::strict70::Admit(L.total(), planned_mtp,
                                  streaming.other_resident_bytes,
                                  WeightLoader::UploadBytes());
    }
""" + anchor)
    return src


port.base.transform = transform


def apply(root):
    port.apply(root)
    print("G70 joint Nano MTP plan installed before first weight allocation")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    apply(parser.parse_args().root)
