"""Port G68 to gufo-org/gufo #2560 (1948bc2f or test merge fbb2a8cb)."""
import argparse
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("g68_base", HERE.parent / "native68/apply.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
HEADER = base.HEADER
MANAGED = base.MANAGED
ENGINE = "src/families/qwen/qwen4exp_engine/engine.cpp"
NANO = "src/models/nemochonk_nano/nemochonk_engine.cpp"
# Private module instance. Only the six changed blobs and new routes differ.
FILES = base.FILES
FILES.update({
    "src/families/qwen/qwen4exp_engine/rocm/device_model.cpp":
        ("a589eb8155535f58c6adfd5ed6c3b790e22c7f3d092ec069bef54bf5d89b75da", 2, 0),
    "src/families/qwen/qwen4exp_engine/rocm/executor.cpp":
        ("e0378c084234fd3709b60ff1ba13481d256f3d6aa7663a7fbcb9f856ce693d6e", 1, 0),
    "src/models/nemochonk_nano/nemochonk_engine.cpp":
        ("a7aab6c40b4f5efd41b2367db209908eb0eaa465a80a8ea6a1ff5e00c74027e4", 3, 0),
    "src/models/nemochonk_nano/nemochonk_speculative.cpp":
        ("22a6fc09bd5785da571a7c39bea82b57cf02494b13b00c9a4bd4cfb30342d7d6", 1, 0),
    "src/runtime/hip/expert_stream/store.cpp":
        ("d921c63d54703b3446b0e79bbcaf482d73dadfae6fbe8ab8f4bb81d77dbbba74", 6, 1),
    "src/runtime/hip/managed_alloc.hpp":
        ("60370e08ae58d3c3c62827fc2c2286ef9ddc6728aaffb7662ce9ebf85bc45111", 1, 0),
    "src/families/qwen/qwen4exp_engine/rocm/buffer_sink.hpp":
        ("58cedd2b70e780941cadc083efca27c88ddbc6845e9c726523f2db913be276e4", 1, 0),
    "src/families/qwen/qwen4exp_engine/engine.cpp":
        ("d922a8cf760b4d0c5dfa4b0e61c47c3f61109ff60ed06252d0775ec4cb2b587a", 0, 0),
    "src/families/qwen/vision/encoder.hip":
        ("5657cda2ef0d2945465e9bb785885c1d1c5a55c2d195d974205d9615368906d2", 2, 0),
})

original_transform = base.transform
once = base.once


def transform(name, src):
    if name != ENGINE:
        return original_transform(name, src)
    policy = (HERE / "need.hpp").read_text(encoding="utf-8").replace("#pragma once\n", "")
    src = once(src, "namespace gufo::models::qwen4exp {",
               policy + "\nnamespace gufo::models::qwen4exp {")
    src = once(src, "  m->device_ = rocm::DeviceModel::Upload(",
               "  try {\n    m->device_ = rocm::DeviceModel::Upload(")
    src = once(src, "m->Announce(planned, vocab); });", r'''m->Announce(planned, vocab); });
  } catch (const hip::strict69::Denied& denied) {
    std::fprintf(stderr, "event=qwen_plan result=deny reason=%s\n", denied.reason);
    AssignError(error_msg, "Strict VRAM refused Qwen memory plan");
    return nullptr;
  }''')
    src = once(src, "  ext::MemoryNeed announced{", """  using hip::strict69::Add;
  using hip::strict69::Multiply;
  if (hip::strict68::Enabled() && !options_.dflash_model_path.empty() && !drafter_bytes)
    throw hip::strict69::Denied{"drafter_size"};
  ext::MemoryNeed announced{""")
    for old, new in [
        ("planned.held_bytes() + drafter_bytes + vision_bytes",
         "Add(Add(planned.held_bytes(), drafter_bytes), vision_bytes)"),
        ("need.buffer_bytes + kRuntimeBytes", "Add(need.buffer_bytes, kRuntimeBytes)"),
        ("sessions * need.session_bytes", "Multiply(sessions, need.session_bytes)"),
        ("need.host_bytes + sessions * need.session_host_bytes",
         "Add(need.host_bytes, Multiply(sessions, need.session_host_bytes))"),
        ("sessions * (need.session_growth_bytes +\n                                  VisionStateBytes(options_.max_context))",
         "Multiply(sessions, Add(need.session_growth_bytes, VisionStateBytes(options_.max_context)))"),
        ("  ext::AnnounceNeed(announced);",
         "  hip::strict69::Require(announced);\n  ext::AnnounceNeed(announced);"),
    ]:
        src = once(src, old, new)
    return src


base.transform = transform


def apply(root):
    base.apply(root)
    print("G69 strict Qwen pre-upload check installed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    apply(parser.parse_args().root)
