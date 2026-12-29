"""Cumulative G82 over G81. Bound the optional cache, keep session and VRAM gates."""
import argparse
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("overlay81", HERE.parent / "native81/apply.py")
previous = importlib.util.module_from_spec(spec)
spec.loader.exec_module(previous)
once, HEADER = previous.once, previous.HEADER
CACHE = "src/serving/text/component_text_cache.cpp"
BACKING = "src/runtime/hip/component_cache_resources.cpp"
CAPACITY = {previous.BASE + "nemochonk_runner.cpp", "src/families/qwen/qwen4exp_engine/engine.cpp"}
FILES = {**previous.FILES, CACHE: ("b0333295302edc80004f9f311a7ba4ee02d6c8268704afbf4868b43de60b0831", 0, 0)}


def transform(name, raw):
    if name == CACHE:
        # Gufo #2682. Allocation may throw. Keep any reservation intact and
        # the slot idle until the new identity exists.
        claim = """    if (pin && pin->active) {
      impl_->entries.at(pin->slot)->reserved = false;
      pin->Disarm();
      pinned_slot->reset();
    }
    entry->busy = true;
    entry->used = ++impl_->clock;
    entry->adapted = adapted;
"""
        identity = """    if (!live) {
      entry->branch = std::make_shared<const std::uint8_t>(0);
      entry->durable.reset();
    }
"""
        return once(raw, claim + identity, identity + claim)
    src = previous.transform(name, raw)
    if name not in CAPACITY and name != BACKING:
        return src
    anchor = '#include "src/runtime/hip/strict_vram.hpp"'
    src = once(src, anchor, anchor + "\n\n" + (HERE / "nano_cache.hpp").read_text())
    if name in CAPACITY:
        return once(src, """  // Leave the maximum adapter checkpoint allowance free even when the
  // requested cache is smaller. Actual pinned buffers are checked again.
  const auto host = Add(need.host_bytes, 2ull << 30);""", r"""  const Bytes allowance82 = nano ? strict82::Current().Admission() : 2ull << 30;
  const auto host = Add(need.host_bytes, allowance82);
  if (nano)
    std::fprintf(stderr,
                 "event=nano_host82 checkpoint_bytes=%llu admission_bytes=%llu host_bytes=%llu\n",
                 static_cast<unsigned long long>(strict82::Current().cap),
                 static_cast<unsigned long long>(allowance82),
                 static_cast<unsigned long long>(host));""")
    plan = "    const auto plan = adapter->BackingPlan(budget);"
    src = once(src, plan, r"""    const auto& policy82 = strict82::Current();
    if (policy82.active) {
      if (budget > policy82.cap)
        throw std::invalid_argument("Nano cache commitment exceeds host plan");
      std::fprintf(stderr, "event=nano_cache82 budget_bytes=%llu margin_mib=512\n",
                   static_cast<unsigned long long>(budget));
    }
""" + plan)
    check = "strict71::CacheLimit(bytes)"
    if src.count(check) != 2:
        raise ValueError("G82 backing growth checks changed")
    return src.replace(check, "strict71::CacheLimit(strict82::Current().WithMargin(bytes))")


def apply(root):
    original = previous.previous.previous.previous
    base = original.prev.prev.base
    old_files, old_transform = base.FILES, base.transform
    try:
        base.FILES, base.transform = FILES, transform
        original.apply(root)
    finally:
        base.FILES, base.transform = old_files, old_transform
    print("G82 bounded Nano cache and exception-safe slot acquisition installed")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    apply(cli.parse_args().root)
