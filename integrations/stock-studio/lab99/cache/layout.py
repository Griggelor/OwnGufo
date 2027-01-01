"""Compile the native Nano checkpoint geometry and strict policy on a CPU."""
from pathlib import Path
import subprocess
import sys
import tempfile


def fragment(path, start, end):
    text = path.read_text(encoding="utf-8")
    a = text.index(start)
    return text[a:text.index(end, a)]


def run(root):
    model = root / "src/models/nemochonk_nano"
    native = fragment(model/"nemochonk_state_layout.cpp", "StateLayout::StateLayout(", "// ---")
    policy = fragment(model/"nemochonk_runner.cpp", "namespace gufo::hip::strict82 {",
                      "}  // namespace gufo::hip::strict82")
    resources = root / "src/runtime/hip/component_cache_resources.cpp"
    assert fragment(resources, "namespace gufo::hip::strict82 {",
                    "}  // namespace gufo::hip::strict82") == policy
    prepare = fragment(resources, "backing->pool->GrowAhead(policy82.",
                       "backing->pool->WaitForGrowth();")
    assert "G89 Nano extended checkpoint admission" in resources.read_text(encoding="utf-8")
    source = r"""
#include <cassert>
#include <cstdlib>
#include <iostream>
#include <string_view>
#include "src/models/nemochonk_nano/nemochonk_state_layout.hpp"
#include "src/runtime/cache/component_resources.hpp"
namespace gufo::hip::strict68 {
using Bytes = std::uint64_t;
inline bool Enabled() { return true; }
}
NATIVE_POLICY
}
namespace gufo::models::nemochonk {
NATIVE_LAYOUT
}
int main() {
  using namespace gufo::models::nemochonk;
  using gufo::hip::strict82::Parse;
  constexpr std::size_t mib = 1u << 20;
  for (const char* invalid : {"2049", "4095", "4097", "4096 ", "04096", "-1"}) {
    const auto plan = Parse(invalid);
    assert(!plan.active && plan.cap == 2048*mib);
  }
  Config cfg;
  cfg.blocks.resize(40);
  for (int i = 0; i < 8; ++i) cfg.blocks[i].mixer = Mixer::kMqa;
  StateLayout layout(cfg, true);
  assert(layout.mqa_blocks() == 8 && layout.gdp_blocks() == 32);
  assert(layout.RowBytesPerToken() == 11520);
  for (auto cap : {2048u, 4096u}) {
    const auto p = Parse(std::to_string(cap).c_str());
    assert(p.active && p.cap == cap*mib && p.Admission() == p.cap);
    assert(p.WithMargin(p.cap) == (cap+512)*mib);
    const auto plan = layout.BackingPlan(p.cap);
    assert(plan.size() == 1 && plan[0].block_bytes == 65536);
    assert(plan[0].blocks == (cap == 2048 ? 28980 : 58018));
    struct Recorder {
      std::size_t requested{};
      void GrowAhead(std::size_t bytes) { requested = bytes; }
    } pool;
    struct Backing { Recorder* pool; } object{&pool};
    const auto* backing = &object;
    const auto& policy82 = p;
    const auto& allocation = plan.front();
    namespace cache = gufo::cache;
    PREPARE
    assert(pool.requested == (cap == 4096 ? 3802267648ULL : 2147483648ULL));
    for (auto n : {65528u, 128000u}) {
      std::size_t pages=0, payload=0;
      for (auto pos : layout.Positions(n)) {
        const auto d = layout.Component(pos.id).descriptor;
        const auto bytes = d.state_bytes + pos.valid_rows * d.row_bytes;
        payload += bytes;
        pages += (bytes+65535)/65536;
      }
      assert(payload == layout.PrivateBytes() + n*11520 - 1280);
      if (n == 128000) assert(payload == 1507273536);
      assert((2*pages <= plan[0].blocks) == (cap == 4096 || n == 65528));
      std::cout << "budget_mib=" << cap << " available_pages=" << plan[0].blocks
                << " target=" << n << " payload_bytes=" << payload
                << " pair_min_pages=" << pages*2 << '\n';
    }
  }
}
"""
    source = source.replace("NATIVE_POLICY", policy).replace("NATIVE_LAYOUT", native).replace("PREPARE", prepare)
    with tempfile.TemporaryDirectory() as tmp:
        binary = Path(tmp)/"layout"
        subprocess.run(["g++", "-std=c++20", "-Wall", "-Wextra", "-Werror", "-O2",
                        "-I", root, "-I", root/"include", "-x", "c++", "-", "-o", binary],
                       input=source, text=True, timeout=60, check=True)
        subprocess.run([binary], check=True, timeout=5)


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
