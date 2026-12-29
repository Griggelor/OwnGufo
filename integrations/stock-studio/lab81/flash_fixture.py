"""Model-free Flash G82 CLI regression. Run with Python 3.12+ from the checkout.

python -I -B lab81/flash_fixture.py [path/to/unpacked/Adapter/runtime] [--g81]
The current revision must be G82R1. Use --g81 only for the historical G81 build.
Compare stdout against flash_fixture.csv. All amounts in bytes. Empty cells
mean unavailable or inapplicable. These synthetic subsets are not measurements.
"""
from contextlib import redirect_stdout
import csv
from io import StringIO
import json
import mmap
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

REVISION = "G82R1"
if sys.argv[-1] == "--g81":
    sys.argv.pop()
    REVISION = "G81"

if not __debug__ or len(sys.argv) > 2:
    raise SystemExit("Use python -I -B flash_fixture.py [Adapter/runtime] without -O")

SOURCE = Path(__file__).resolve().parents[1]
runtime = Path(sys.argv[1]).resolve(strict=True) if len(sys.argv) == 2 else SOURCE
# Import the runtime before exposing test helpers. An incomplete package
# cannot silently resolve a missing production module from the checkout.
sys.path.insert(0, str(runtime))
import budget67
import flash70
import gufo_model as g
import probe70
import vision

for module in (probe70, probe70.config, budget67, g, flash70, vision):
    assert Path(module.__file__).resolve().parent == runtime
sys.path.insert(1, str(SOURCE))
import test_flash72 as fx

GIB = 1 << 30
COLUMNS = (
    "device_conversion_subset_bytes", "device_mtp_split_subset_bytes",
    "device_workspace_subset_bytes", "device_vision_upload_subset_bytes",
    "device_ready_subset_bytes", "device_prefill_subset_bytes",
    "device_prefill_vision_subset_bytes", "reference_device_prefill_excess_bytes",
    "reference_device_prefill_vision_excess_bytes", "host_weight_upload_subset_bytes",
    "host_vision_upload_subset_bytes", "host_promotion_subset_bytes",
    "reference_host_promotion_excess_bytes", "host_prefill_disk_subset_bytes",
    "host_prefill_resident_subset_bytes", "host_prefill_resident_if_cache_kept_subset_bytes",
)


class Header(fx.Virtual):
    def read(self, n=-1):
        assert n >= 0, "unbounded read"
        return super().read(n)

    def seek(self, offset, whence=0):
        pos = super().seek(offset, whence)
        assert pos <= len(self.getbuffer()), "seek into tensor payload"
        return pos


def run(root, case):
    fixture = fx.Inventory()
    fixture.setUp()
    meta, tensors = fx.target()
    if case == "unknown":
        # Incompatible PLE width. Still a complete, readable GGUF directory.
        meta["qwen4exp.embedding_length_per_layer_input"] = 159
    elif case.startswith("q8_"):
        # Change only the first five/six expert triplets. The smaller PLE
        # table keeps the host comparison independent of the device breach.
        tensors["per_layer_token_embd.weight"] = (20, 160, 1_000_000)
        for i in range(int(case[-1])):
            for part in ("gate", "up", "down"):
                name = f"blk.{i}.ffn_{part}_exps.weight"
                tensors[name] = (8, *tensors[name][1:])
    fixture.install_target(meta, tensors)
    assert len(fixture.paths) == 4
    profile = fixture.parts.profile
    first = root / profile.first
    files = {root / key.name: value for key, value in fixture.files.items()}
    files[root / g.MMPROJ] = files.pop(root / "vision")
    files[root / profile.mtp] = fx.directory(*fx.target(True))
    if case.startswith("q8_"):
        del files[root / profile.dflash]
    for path, (header, _) in files.items():
        path.write_bytes(header)

    opening, stat, fstat = Path.open, Path.stat, os.fstat

    def read(path, *args, **kwargs):
        if path not in files:
            return opening(path, *args, **kwargs)
        assert args == ("rb",)
        # fx.Virtual rejects reads crossing the exact directory boundary.
        stream = Header(files[path][0])
        stream.st_size = files[path][1]
        return stream

    def info(path, *args, **kwargs):
        actual = stat(path, *args, **kwargs)
        if path not in files:
            return actual
        return SimpleNamespace(st_mode=actual.st_mode, st_dev=actual.st_dev,
                               st_ino=actual.st_ino, st_mtime_ns=actual.st_mtime_ns,
                               st_size=files[path][1])

    with (patch.object(probe70, "child", side_effect=AssertionError) as child,
          patch.object(subprocess, "Popen", side_effect=AssertionError) as process,
          patch.object(mmap, "mmap", side_effect=AssertionError) as mapping,
          patch.object(budget67, "_snapshot", side_effect=AssertionError) as snapshot,
          patch.object(budget67, "_gpu", side_effect=AssertionError) as gpu,
          patch.object(probe70, "ADAPTER", root), patch.object(Path, "open", read),
          patch.object(Path, "stat", info),
          patch.object(os, "fstat", lambda fd: fd if isinstance(fd, fx.Virtual) else fstat(fd)),
          patch.object(sys, "argv", ["probe70.py", "--flash-plan", "--model", str(first)]),
          redirect_stdout(StringIO()) as output):
        assert probe70.main() == 0
    for forbidden in (child, process, mapping, snapshot, gpu):
        forbidden.assert_not_called()
    report, = root.glob(f"Flash-{REVISION.split('R')[0]}-*.json")
    raw = report.read_text(encoding="utf-8")
    console = output.getvalue()
    assert root.name not in raw + console and all(path.name not in raw + console for path in files)
    data = json.loads(raw)
    assert data["adapter_revision"] == REVISION and data["offline_only"] == 1
    assert data["flash_hold"] is True and data["launch_allowed"] is False and data["plan_complete"] == 0
    assert data["reference_device_after_reserve_bytes"] == 92*GIB
    assert data["reference_host_after_reserve_bytes"] == 24*GIB
    for key in ("gpu_est_bytes", "host_load_peak_bytes", "device_load_peak_bytes",
                "host_prefill_peak_bytes", "device_prefill_peak_bytes", "ngram_resident",
                "host_idle_peak_bytes", "device_idle_peak_bytes", "host_prompt_cache_bytes"):
        assert data[key] is None, key
    assert data["inventory_complete"] == int(case != "unknown")
    assert data["verdict"] == ("unknown" if case == "unknown" else "offline")
    assert data["optional_mtp"] == {"dual":"included", "unknown":"unverified"}.get(case, "primary")
    expected = {"dual":["dflash2", "mtp"], "unknown":["dflash2"]}.get(case, ["mtp"])
    assert data["draft"] == expected[0] and list(data["context_scenarios"]) == expected
    for mode, rows in data["context_scenarios"].items():
        assert [x["context"] for x in rows] == [8192, 65536, 131072, 262000, 262144]
        assert console.count(mode + " ") == 5
        for row in rows:
            if case == "unknown":
                assert row["phase_status"] == row["status"] == "unknown"
                assert not set(COLUMNS).intersection(row)
                assert not set(COLUMNS).intersection(data)
                assert console.count("unbekannt unknown") == 5
            else:
                check(row, case, mode)
                if mode == data["draft"] and row["context"] == 131072:
                    assert all(row.get(key) == data.get(key) for key in COLUMNS)
                amount = row["device_prefill_vision_subset_bytes"] / GIB
                excess = row["reference_host_promotion_excess_bytes"] / GIB
                line, = [s for s in console.splitlines() if s.startswith(f"{mode} {row['context']} ")]
                assert f"{amount:.2f} GiB {row['phase_status']}" in line and line.endswith(f"{excess:.2f} GiB")
            yield [case, mode, row["context"], row["phase_status"], *(row.get(k) for k in COLUMNS)]


def check(row, case, mode):
    n = row["context"]
    mtp = mode == "mtp"
    assert ("device_mtp_split_subset_bytes" in row) == mtp
    assert ("device_dflash2_workspace_request_bytes" in row) == (not mtp)
    assert row["device_workspace_subset_bytes"] == 1376441344 + (0 if mtp else 87029760)
    # Independent reference at 131072 plus 13 KV/pool regions, rounded
    # indices constant at all five tested capacities. Q8 replaces 1506 MiB
    # by 2556 MiB per changed layer. No size change from the host table.
    extra = 0 if case == "dual" else int(case[-1])*1050*(1 << 20)
    full = (88599880448 if mtp else 87975881472) + extra + (n-131072)*13*2112
    image = full + n*10252 + 64
    assert row["device_prefill_subset_bytes"] == full
    assert row["device_prefill_vision_subset_bytes"] == image
    assert row["reference_device_prefill_excess_bytes"] == max(0, full-92*GIB)
    assert row["reference_device_prefill_vision_excess_bytes"] == max(0, image-92*GIB)
    assert row["device_vision_upload_subset_bytes"] == row["device_ready_subset_bytes"] + 42467328
    assert row["device_conversion_subset_bytes"] == (82904221184 if mtp else 81208724992) + extra
    if mtp:
        assert row["device_mtp_split_subset_bytes"] == 82910467584 + extra
    status = "partial_only"
    if n >= 262000 and case != "dual":
        status = "over_reference" if case == "q8_6" else "over_with_vision_growth"
    assert row["phase_status"] == status
    # The promotion holds both row stores without a prefetch. The later
    # prefetch may still overlap the cleared vector's retained capacity.
    table = 27_000_000_000 if case == "dual" else 90_000_000
    disk = 156291592 if mtp else 156300616
    assert row["host_weight_upload_subset_bytes"] == 375455744
    assert row["host_vision_upload_subset_bytes"] == disk + 16777216 + 769*1152*4
    assert row["host_promotion_subset_bytes"] == disk + table
    assert row["reference_host_promotion_excess_bytes"] == max(0, disk+table-24*GIB)
    assert row["host_prefill_disk_subset_bytes"] == disk + 4224*10244 + (0 if mtp else 4096)
    assert row["host_prefill_resident_if_cache_kept_subset_bytes"] == (
        row["host_prefill_resident_subset_bytes"] + 90*(1 << 20))


if __name__ == "__main__":
    results = []
    for case in ("dual", "q8_5", "q8_6", "unknown"):
        with tempfile.TemporaryDirectory() as tmp:
            results.extend(run(Path(tmp).resolve(), case))
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["case", "mode", "context", "phase_status", *COLUMNS])
    writer.writerows(results)
