"""Compile the pinned G84/G85 head paths with host memory instead of HIP."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from native85 import qwen


def cut(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


def probe(root, tmp, old):
    src = (root / qwen.BASE / qwen.MODEL).read_text(encoding="utf-8")
    attach = (root / qwen.BASE / qwen.ATTACH).read_text(encoding="utf-8")
    h = (tmp / "device_model.hpp").read_text(encoding="utf-8")
    code = (HERE / "probe.cpp").read_text(encoding="utf-8")
    sections = {
        "tensor": cut(h, "struct DeviceTensor {", "/// The stage-facing"),
        "draft": cut(h, "  const DeviceTensor& draft_source()", "  /// Bytes of one"),
        "bind": cut(src, "bool DeviceModel::UseDraftSource", "void WidenBF16"),
        "widen": cut(src, "void WidenBF16(", "void DeviceModel::PlanHead"),
        "plan": cut(src, "void DeviceModel::PlanHead", "std::unique_ptr<DeviceModel>"),
        "encode": cut(src, "  void EncodeRowsAsQ8", "  /// A tensor in a format"),
        "convert": cut(src, "  DeviceTensor CopyAsQ8_0(", "  /// BF16 projections"),
        "fields": cut(src, "  DeviceTensor token_embd;", "  DeviceMixer hc_head;"),
        "upload": cut(src, "    Uploaded u;", "    u.hc_head ="),
        "install": cut(src, "  m->token_embd_ = uploaded.token_embd;", "  // The head may be"),
        "open": cut(attach, "bool Model::OpenDflash2(", "}  // namespace gufo"),
    }
    for name, body in sections.items():
        assert code.count("// @" + name + "\n") == 1
        code = code.replace("// @" + name + "\n", body + "\n")
    (tmp / "head.cpp").write_text(code, encoding="utf-8")
    exe = tmp / "head"
    subprocess.run([os.environ.get("CXX", "g++"), "-std=c++20", "-pthread", "-O2",
                    "-Wall", "-Wextra", "-Werror", f"-DOLD={int(old)}", "head.cpp", "-o", str(exe)],
                   cwd=tmp, check=True, timeout=60)
    p = subprocess.run([str(exe)], capture_output=True, check=True, timeout=15)
    assert p.stderr.count(b"event=qwen_head85 target=bf16 draft=q8_0") == int(not old)
    print("G84 rejection confirmed" if old else "G85 BF16 target + Q8_0 draft confirmed")


def run(root, tmp):
    for k in qwen.PINS:
        p = tmp / qwen.BASE / k
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes((root / qwen.BASE / k).read_bytes())
    (tmp / "device_model.hpp").write_bytes((root / qwen.BASE / "rocm/device_model.hpp").read_bytes())
    probe(tmp, tmp, True)
    qwen.apply(tmp)
    probe(tmp, tmp, False)
    try:
        qwen.apply(tmp)
    except ValueError:
        return
    raise AssertionError("patch reapplied")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        run(Path(sys.argv[1]), Path(d))
