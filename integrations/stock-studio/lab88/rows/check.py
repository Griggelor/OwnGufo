"""Differential Qwen4 row transfer test. Does not modify or run the engine."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def once(text, key, value):
    if text.count(key) != 1:
        raise ValueError(f"source drift {key}")
    return text.replace(key, value)


def generate(src, split):
    def part(start, end):
        a = src.index(start)
        return src[a:src.index(end, a)]
    # Retain Gufo's choice of source, conversion call, stream, ranges,
    # destination backing and restore coverage. Host HIP shims below fail on
    # every accidental request to treat simulated device memory as host.
    out = part("cache::Completion ContinuationAdapter::CopyRowsOut(",
               "std::span<const std::byte> ContinuationAdapter::BorrowRowsView(")
    restore = part("cache::Completion ContinuationAdapter::CopyRowsIn(",
                   "bool ContinuationAdapter::Validate(")
    code = part("bool Draft(ContinuationPart part)", "struct Metadata {") + out + restore
    if split:
        # Keep the location an explicit per-transfer property. There is no
        # global flag and a model call cannot infer it from a pointer value.
        code = once(code, "  void* mapped{};", """  if (transfer.device_rows) {
    copy(reinterpret_cast<__half*>(bytes.data()));
    Check(hipGetLastError());
    return;
  }
  void* mapped{};""")
        code = once(code, "        else if (!bytes.empty())\n          Check(hip::CopySnapshotToHost",
                    """        else if (!bytes.empty() && transfer.device_rows)
          Check(hipMemcpyAsync(bytes.data(), source, bytes.size(),
                               hipMemcpyDeviceToDevice, transfer.Native()));
        else if (!bytes.empty())
          Check(hip::CopySnapshotToHost""")
        code = once(code, "          else if (!bytes.empty())\n            Check(hip::CopySnapshotToDevice",
                    """          else if (!bytes.empty() && transfer.device_rows)
            Check(hipMemcpyAsync(destination, bytes.data(), bytes.size(),
                                 hipMemcpyDeviceToDevice, transfer.Native()));
          else if (!bytes.empty())
            Check(hip::CopySnapshotToDevice""")
        token_guard = """  if (component.part == ContinuationPart::kTokens && DeviceRows(stream))
    throw std::invalid_argument("device token vector");
"""
        code = once(code, "  const auto& native = state.CaptureState();",
                    token_guard + "  const auto& native = state.CaptureState();")
        code = once(code, "    const auto row = component.descriptor.row_bytes;",
                    token_guard + "    const auto row = component.descriptor.row_bytes;")
    template = (HERE / "rows.cpp.in").read_text(encoding="utf-8")
    return once(template, "@METHODS@", code)


def run(root):
    path = root / "src/families/qwen/qwen4exp_engine/continuation_adapter.cpp"
    src = path.read_text(encoding="utf-8")
    if hashlib.sha256(src.encode()).hexdigest() != "e2f650ca4dfde751c5960c2882e10eef53ae3a633cebb652942eddf94eaba7dc":
        raise ValueError("unexpected Gufo version")
    with tempfile.TemporaryDirectory() as work:
        for split in (False, True):
            exe = Path(work) / ("split" if split else "original")
            subprocess.run(["g++", "-std=c++20", "-Wall", "-Wextra", "-Werror",
                            f"-DSPLIT={int(split)}", "-O1", "-no-pie", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", "-x", "c++", "-", "-o", exe],
                           input=generate(src, split), text=True, timeout=60, check=True)
            subprocess.run([exe], check=True, timeout=10)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
