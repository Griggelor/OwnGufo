"""Time the G73 file verification against the same executable with and without its index.

Take an extracted, trusted complete G73 directory. No package writes or native launches.
Output excludes file paths. This does not measure OS process startup or model loading.
"""
import argparse
from pathlib import Path
from statistics import median
import sys
import time
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adapter_config as config


def bench(root, repeats):
    installed = root / "Adapter/runtime"
    home = root / "gufo"
    digest = (installed/"native68.sha256").read_text(encoding="ascii").strip()
    if not (installed/"native73.index").is_file() or repeats < 1:
        raise ValueError("Need a G73 index and a positive number of pairs")
    if Path(config.__file__).read_text(encoding="utf-8") != (installed/"adapter_config.py").read_text(encoding="utf-8"):
        raise ValueError("Use the matching source checkout")
    times = {key: [] for key in ("scan", "index")}
    with patch.object(config, "__file__", str(installed/"adapter_config.py")):
        indexed = config.matches73
        for i in range(repeats+1):
            for key in (times if i%2 else reversed(times)):
                with patch.object(config, "matches73", indexed if key == "index" else lambda *args: False):
                    start = time.perf_counter_ns()
                    identity = config.identity(home)
                    elapsed = (time.perf_counter_ns() - start) / 1e6
                if identity != (config.NATIVE73, digest):
                    raise ValueError("Unexpected identity")
                if i:
                    times[key].append(elapsed)
    for key, values in times.items():
        print(f"{key} n={repeats} median_ms={median(values):.3f} [{min(values):.3f},{max(values):.3f}]")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("--runs", type=int, default=9)
    args = cli.parse_args()
    bench(args.root, args.runs)
