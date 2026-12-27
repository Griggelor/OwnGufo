"""Exercise the actual Flash CLI against synthetic GGUF directories, never a GPU."""
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SOURCE))
runtime = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else SOURCE
sys.path.insert(0, str(runtime))
import probe70
import budget67
import gufo_model as g
import flash70
import test_flash72 as fx
for module in (probe70, budget67, g, flash70):
    assert Path(module.__file__).parent == runtime

fixture = fx.Inventory()
fixture.setUp()
fixture.install_target(*fx.target())
p = fixture.parts.profile
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    first = root / p.first
    files = {root / key.name: value for key, value in fixture.files.items()}
    files[root / g.MMPROJ] = files.pop(root / "vision")
    files[root / p.mtp] = fx.directory(*fx.target(True))
    # Header-only disk files allow real discovery and duplicate checks.
    # Only the length is virtual. Virtual.read fails on any payload access.
    for path, (header, _) in files.items():
        path.write_bytes(header)
    opening, stat, fstat = Path.open, Path.stat, os.fstat

    def read(path, *args, **kwargs):
        if path not in files:
            return opening(path, *args, **kwargs)
        assert args == ("rb",)
        stream = fx.Virtual(files[path][0])
        stream.st_size = files[path][1]
        return stream

    def info(path, *args, **kwargs):
        actual = stat(path, *args, **kwargs)
        if path not in files:
            return actual
        return SimpleNamespace(st_mode=actual.st_mode, st_dev=actual.st_dev,
                               st_ino=actual.st_ino, st_mtime_ns=actual.st_mtime_ns,
                               st_size=files[path][1])

    with (patch.object(probe70, "child", side_effect=AssertionError),
          patch.object(budget67, "_snapshot", side_effect=AssertionError),
          patch.object(probe70, "ADAPTER", root), patch.object(Path, "open", read),
          patch.object(Path, "stat", info),
          patch.object(os, "fstat", lambda fd: fd if isinstance(fd, fx.Virtual) else fstat(fd)),
          patch.object(sys, "argv", ["probe70.py", "--flash-plan", "--model", str(first)]),
          redirect_stdout(StringIO()) as output):
        assert probe70.main() == 0
    report, = root.glob("Flash-G80-*.json")
    raw = report.read_text(encoding="utf-8")
    assert str(root.name) not in raw + output.getvalue() and p.first not in raw
    data = json.loads(raw)
    assert data["adapter_revision"] == "G80R2" and data["optional_mtp"] == "included"
    assert data["flash_hold"] and not data["launch_allowed"] and data["plan_complete"] == 0
    assert data["inventory_complete"] == 1 and data["gpu_est_bytes"] is None
    assert set(data["context_scenarios"]) == {"dflash2", "mtp"}
    print("mode,context,persistent,subset,subset_with_vision_growth,status")
    for mode, rows in data["context_scenarios"].items():
        assert [x["context"] for x in rows] == [8192,65536,131072,262000,262144]
        assert output.getvalue().count(mode + " ") == 5
        for row in rows:
            assert row["status"] == "partial_only"
            print(mode, row["context"], row["device_persistent_subset_bytes"],
                  row["device_full_context_subset_bytes"],
                  row["device_subset_with_vision_growth_bytes"], row["status"], sep=",")
