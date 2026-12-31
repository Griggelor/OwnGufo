"""Exercise G88 lab setup from a real Windows package without executing a model.

Run with python3 -IB lab83/packed88.py /path/to/clean/extracted/G88.
Each destructive test uses an independent temporary tree. The original bundle
is read-only. Windows additionally exercises PE loading in checks/installed67.
"""
import json
from pathlib import Path
import shutil
import sys
import tempfile


def verify(folder):
    root = folder.resolve(strict=True)
    rt = root / "Adapter/runtime"
    sys.path.insert(0, str(rt))
    import prefill82 as op
    if op.ROOT != root or op.hip79.__file__ is None or Path(op.hip79.__file__).parent != rt:
        raise AssertionError("not using the extracted adapter")
    manifest = root / "manifest.json"
    original = manifest.read_bytes()
    info = json.loads(original)
    if info["adapter"] != "G88":
        raise ValueError("G88 required")

    def exercise(trial, source=root, expected=None):
        with tempfile.TemporaryDirectory(prefix="G88 staged operator ") as dest:
            try:
                result = op.stage(source, Path(dest), trial)
            except op.Stop as exc:
                if expected is None or str(exc) != expected:
                    raise
                return
            if expected is not None:
                raise AssertionError("unexpected setup success for " + expected)
            files = list(Path(dest).glob("*.exe"))
            if len(files) != 1 or op.hip79._digest(files[0]) != result["exe"]:
                raise AssertionError("wrong staged executable")
            if result["hip"] != info["hip_runtime_sha256"]:
                raise AssertionError("wrong HIP")
            if trial == "qwen" and files[0].name != "qwen92.exe":
                raise AssertionError("wrong qwen operator")

    for name in (None, "mtp", "compact", "reuse", "held", "short", "vram", "paths", "qwen", "head"):
        exercise(name)
    with tempfile.TemporaryDirectory(prefix="G88 incomplete package ") as tmp:
        broken = Path(tmp)
        local = broken / manifest.name
        exercise("qwen", broken, "manifest_missing")
        local.write_text(json.dumps(dict(info, native_generation=87)))
        exercise("qwen", broken, "manifest_generation")
        local.write_bytes(original)
        exercise("qwen", broken, "manifest_engine_identity")
        # Keep the actual engine and HIP contents, remove only the optional program.
        for rel in (op.hip79.ENGINE, op.hip79.DEFAULT, op.hip79.PIN):
            (broken / rel).parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(root / rel, broken / rel)
        probe = broken / "lab92/qwen92.exe"
        probe.parent.mkdir()
        exercise("qwen", broken, "program_missing")
        probe.write_bytes(b"broken")
        exercise("qwen", broken, "program_binding")
        shutil.copyfile(root / "lab92/qwen92.exe", probe)
        (broken / op.hip79.PIN).write_text("0" * 64)
        exercise("qwen", broken, "hip_pin")
    exercise("qwen")
    if manifest.read_bytes() != original:
        raise AssertionError("original manifest changed")
    print("G88 packaged staging PASS: 10 operators, 6 rejected packages and clean Qwen retry")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
