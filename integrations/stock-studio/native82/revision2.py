"""G82R2. Apply after the pinned G82 overlay, never to a live installation."""
from pathlib import Path
import hashlib
import sys

LINES = "src/runtime/speculative/numbered_lines.hpp"
QWEN = "src/families/qwen/qwen4exp_engine/engine.cpp"
DFLASH = "src/families/qwen/qwen4exp_engine/dflash2.cpp"
PINS = {
    LINES: "6fa7db5e351826930b823a527a98838b6f6d90384a35ecb2c74637663876f7cb",
    QWEN: "2774e4d95319eca0c564dea7ffde4d1f8e38553bb9ccb68ea75bb2a79e08af42",
    DFLASH: "9dc4b47bb6cafc4853fff80397fcb20b2020f78f4b326bd9460c6b806e6f29fb",
}


def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError(f"unexpected anchor {old!r}")
    return s.replace(old, new)


def transform(name, s):
    if name == LINES:
        # #2686. Normalize the auxiliary copy index only. Preserve an actual
        # trailing CR without LF and all indentation after the separator.
        s = once(s, "#include <cstddef>", "#include <cstddef>\n#include <cstdio>")
        s = once(s, "  std::size_t lines = 0;", """  std::size_t lines = 0;
  bool crlf = false;
  bool reported = false;""")
        s = once(s, """    if (lines >= kMinNumberedLines)
      blocks.push_back(std::move(block));""", r'''    if (lines >= kMinNumberedLines) {
      blocks.push_back(std::move(block));
      if (crlf && !reported) {
        std::fprintf(stderr, "event=qwen_view82 crlf=1\n");
        reported = true;
      }
    }
    crlf = false;''')
        return once(s, "      block += line.substr(parsed.text);", r"""      auto body = line.substr(parsed.text);
      if (end < text.size() && !body.empty() && body.back() == '\r') {
        body.remove_suffix(1);
        crlf = true;
      }
      block += body;""")
    if name == QWEN:
        # #2688. The counted load already uses DeviceHeapBytes. Match the
        # session size used in the subsequent n-gram placement decision.
        s = once(s, "              ? dflash_->StateBytes()",
                 "              ? ::gufo::hip::DeviceHeapBytes(dflash_->StateBytes())")
        return once(s, "    (void)drafter_state.Take<std::byte>(counted->StateBytes());",
                    r'''    (void)drafter_state.Take<std::byte>(counted->StateBytes());
    std::fprintf(stderr, "event=qwen_dflash82 state_bytes=%llu heap_bytes=%llu\n",
                 static_cast<unsigned long long>(counted->StateBytes()),
                 static_cast<unsigned long long>(::gufo::hip::DeviceHeapBytes(counted->StateBytes())));''')
    if name == DFLASH:
        # Register ownership before returning p. A failed vector expansion
        # must not strand the last allocation during failed initialization.
        return once(s, "    allocs.push_back(p);", """    try {
      allocs.push_back(p);
    } catch (...) {
      (void)hipFree(p);
      throw;
    }""")
    raise ValueError(name)


def apply(root):
    root = root.resolve(strict=True)
    changes = {}
    for name, digest in PINS.items():
        path = root / name
        raw = path.read_bytes()
        lf = raw.replace(b"\r\n", b"\n")
        if path.resolve() != path or hashlib.sha256(lf).hexdigest() != digest:
            raise ValueError(f"G82R2 input mismatch {name}")
        out = transform(name, lf.decode()).encode()
        changes[path] = out if raw == lf else out.replace(b"\n", b"\r\n")
    for path, data in changes.items():
        path.write_bytes(data)
    print("G82R2 numbered CRLF view, DFlash allocation ownership and session rounding applied")


if __name__ == "__main__":
    apply(Path(sys.argv[1]))
