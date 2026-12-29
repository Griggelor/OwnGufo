"""G82R1 model-free check of Gufo 4da5cd87's native RAM-off branch and parser.

Compile the exact source fragments. Stub resource callbacks, no HIP, no model.
The G82 cache overlay changes slot ownership outside the branch under test.
Run with: python3 -I -B lab87/qwen_backing.py PATH_TO_CLEAN_UPSTREAM
"""
from pathlib import Path
import hashlib
import subprocess
import sys
import tempfile


def source(path, expected):
    data = path.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"{path.name} drift")
    return data.decode()


def check(root):
    header = source(root/"src/ext/text.hpp", "96e1b928309a660192209ffb327e871679e7ccad95282b0587298bc9c144160c")
    parser = source(root/"src/ext/text.cpp", "2068c251b4dcbb15a84859477c894b9f5b4fd0289ce559c03d27b984dec71d5f")
    cache = source(root/"src/serving/text/component_text_cache.cpp",
                   "b0333295302edc80004f9f311a7ba4ee02d6c8268704afbf4868b43de60b0831")
    struct = header[header.index("struct TextRunnerRamCacheOptions {"):header.index("[[nodiscard]] std::optional<TextRunnerRamCacheOptions>")]
    parse = parser[parser.index("std::optional<TextRunnerRamCacheOptions> ParseRamCacheOption("):parser.index("void TextModelRunner::AdvanceBatch")]
    constant = next(line for line in cache.splitlines() if "static constexpr std::size_t kDiskOnlyBackingBytes =" in line)
    start = cache.index("    if (!ram_enabled) {", cache.index("    LenderGrantGuard lender_guard;"))
    off = cache[start:cache.index(" else if (resources->commit_backing) {", start)]
    code = r'''
#include <cassert>
#include <charconv>
#include <cstddef>
#include <functional>
#include <optional>
#include <string>
#include <string_view>

HEADER
PARSE
namespace cache { struct PayloadRequest {}; struct ResourceExhausted {}; }
struct ComponentCaptureBuffer {};
struct Hooks {
  std::function<std::size_t()> pinned_bytes = []{return 17;};
  std::function<void(std::size_t)> commit_backing;
  std::function<void()> prepare_prefill = []{}, prepare_capture = []{}, await_capture = []{}, can_capture = []{};
  std::function<ComponentCaptureBuffer(const cache::PayloadRequest&)> allocate =
      [](const cache::PayloadRequest&){return ComponentCaptureBuffer{};};
};
struct Grant { std::size_t bytes=0; void Add(std::size_t n) { bytes+=n; } };

int main() {
  std::string err;
  const auto zero=ParseRamCacheOption("0",&err);
  assert(zero && zero->enabled && zero->capacity_bytes==0);
  assert(!ParseRamCacheOption("OFF",&err));
  auto parsed=ParseRamCacheOption("off",&err);
  assert(parsed && !parsed->enabled);
  const bool ram_enabled=parsed->enabled;
  CONSTANT
  for (const bool options : {false,true}) {
    unsigned commits=0;
    std::size_t bytes=0, ram=1, disk_backing=1, slot_pinned_bytes=0, lender_grant=0;
    Grant lender_guard;
    Hooks hooks;
    auto* resources=&hooks;
    hooks.commit_backing=[&](std::size_t n){ ++commits; bytes+=n; };
    BRANCH
    assert(slot_pinned_bytes==17);
    assert(disk_backing==bytes && lender_guard.bytes==bytes && ram==bytes);
    if (options) {
      assert(commits==1 && bytes==(512ULL<<20));
      assert(hooks.prepare_prefill && hooks.prepare_capture && hooks.await_capture && hooks.can_capture);
    } else {
      assert(!commits && !bytes);
      assert(!hooks.prepare_prefill && !hooks.prepare_capture && !hooks.await_capture && !hooks.can_capture);
      bool rejected=false;
      try { hooks.allocate({}); } catch (const cache::ResourceExhausted&) { rejected=true; }
      assert(rejected);
    }
  }
}
'''
    for key, fragment in (("HEADER",struct),("PARSE",parse),("CONSTANT",constant),("BRANCH",off)):
        code=code.replace(key,fragment)
    with tempfile.TemporaryDirectory() as tmp:
        cpp=Path(tmp)/"backing.cpp"
        exe=Path(tmp)/"backing"
        cpp.write_text(code, encoding="utf-8")
        subprocess.run(["g++","-std=c++20","-O1","-Wall","-Wextra","-Werror","-no-pie",
                        "-fsanitize=address,undefined","-fno-sanitize-recover=all",cpp,"-o",exe],check=True)
        subprocess.run([exe],check=True)
    print("G82R1 native fragments PASS: 0=auto, off/no disk=0 backing calls, off/disk=1 call (512 MiB)")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
