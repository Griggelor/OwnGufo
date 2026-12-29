"""Pin Nano page arithmetic to G82's actual Gufo source. Does not allocate a model."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile


def source(path, pin):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != pin:
        raise ValueError(f"{path.name} drift")
    return raw.decode()


def proof(root):
    model = root / "src/models/nemochonk_nano"
    cfg = source(model / "nemochonk_config.hpp", "4a41e0065a8aec9f98868ae17f6984d83bd3099e6739e0733ed9cf159f3f663a")
    constants = source(model / "nemochonk_state_layout.hpp", "964f82fab597f9cd3efee6e1f634629045d3e8888fa6dd3c00c9b30bbeb7c4ab")
    layout = source(model / "nemochonk_state_layout.cpp", "3bfa34fe7b1040f27818b2e4f642b3aa78a9585bde0d391cae09fb5e25887df2")
    pool = source(root / "src/runtime/hip/committed_backing.cpp", "ec2a95c2dc8e56e5da07536581452f6df6d1094f7831739c46d7dcce0595a461")
    assert "payload.bytes ? 1 + (payload.bytes - 1) / state_->block_bytes : 1" in pool
    code = r'''
#include <cassert>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <vector>
namespace cache {
using Rows=unsigned;
struct BackingClass { std::size_t page,blocks,overhead; };
}
struct StateLayout {
  std::vector<cache::BackingClass> BackingPlan(std::size_t ram) const;
};
CONFIG
CONSTANTS
PLAN
int main() {
  const StateLayout layout;
  auto blocks = [&](unsigned m) {
    auto plan = layout.BackingPlan(std::size_t{m} << 20);
    if(plan.empty()) return std::size_t{0};
    assert(plan.size()==1 && plan[0].page==65536);
    return plan[0].blocks;
  };
  auto pages = [](std::size_t b) { return b ? 1+(b-1)/65536 : 1; };
  // One non-empty append per MQA component, one fewer position in MTP.
  auto rows = [&](unsigned n) {
    return n ? pages(kIdxRowBytes*n) + 2*pages(kKvRowBytes*n) : 0;
  };
  auto fixed = pages(kMetaBytes) + pages(kLogitsBytes) + pages(kHiddenBytes)
             + 32*(pages(kGdpStateBytes)+pages(kGdpConvBytes));
  auto required = [&](unsigned n) { return fixed + 8*rows(n) + rows(n-1); };
  assert(fixed==530 && required(1)==554 && required(128)==557 && required(kRowsPerChunk)==575);
  assert(blocks(4)==0 && blocks(5)>0 && blocks(43)==552 && blocks(44)==567);
  assert(blocks(44)<required(256) && blocks(45)>=required(256));
  std::size_t prev=0;
  for(unsigned m=0;m<=2048;++m) {
    auto n=blocks(m);
    assert(n>=prev && (n>=required(1))==(m>=44));
    prev=n;
  }
  for(unsigned m : {0,4,5,43,44,45,512,1024,2048})
    std::cout << m << " MiB, " << blocks(m) << " pages, " << blocks(m)*65536 << " bytes\n";
  assert(blocks(2048)*65536==1899233280);
}
'''
    start = layout.index("std::vector<cache::BackingClass> StateLayout::BackingPlan(")
    code = code.replace("CONFIG", cfg[cfg.index("struct Config {"):cfg.index("kIdxDim = 128;")+len("kIdxDim = 128;")]+"\n};")
    code = code.replace("CONSTANTS", constants[constants.index("inline constexpr std::size_t kKvRowBytes"):constants.index("enum class Part")])
    code = code.replace("PLAN", layout[start:layout.index("\n}", start)+2])
    with tempfile.TemporaryDirectory() as work:
        binary = Path(work)/"pages"
        subprocess.run(["g++", "-x", "c++", "-std=c++20", "-Wall", "-Wextra", "-Werror",
                        "-O2", "-", "-o", binary], input=code, text=True, check=True)
        subprocess.run([binary], check=True)


if __name__ == "__main__":
    proof(Path(sys.argv[1]))
