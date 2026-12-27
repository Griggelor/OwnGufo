"""Paired G80/current translation. Excludes HTTP, image decoding and inference."""
import argparse
import json
import platform
from statistics import median
import time
import tracemalloc
from unittest.mock import patch

from transport80_bench import bridge, transport80, fixtures


def measure(label, raw, expected, runs):
    seen = []
    read = transport80.read_media

    def observe(*args, **kwargs):
        result = read(*args, **kwargs)
        if result is not None:
            seen.append(result[1:])
        return result

    with patch.object(transport80, "read_media", observe):
        if bridge.translate(bridge.CHAT, raw) != expected:
            raise RuntimeError("Bad translation")
    if bool(seen) != (label in ("ascii_image", "unicode_image", "escaped_image", "mixed", "raw_image")):
        raise RuntimeError("Unexpected reader selection " + label)
    readers = [("g80", lambda *args, **kwargs: None), (bridge.ADAPTER_REVISION.lower(), read)]
    result = {key: {"cpu_ms": [], "wall_ms": []} for key, _ in readers}
    for iteration in range(runs + 1):
        for name, reader in readers:
            row = result[name]
            with patch.object(transport80, "read_media", reader):
                if not iteration:
                    tracemalloc.start()
                    try:
                        actual = bridge.translate(bridge.CHAT, raw)
                        row["peak_mib"] = round(tracemalloc.get_traced_memory()[1] / (1 << 20), 3)
                    finally:
                        tracemalloc.stop()
                else:
                    start = time.perf_counter_ns()
                    cpu = time.process_time_ns()
                    actual = bridge.translate(bridge.CHAT, raw)
                    row["cpu_ms"].append(round((time.process_time_ns() - cpu) / 1e6, 3))
                    row["wall_ms"].append(round((time.perf_counter_ns() - start) / 1e6, 3))
            if actual != expected or (label == "raw_image" and actual is not raw):
                raise RuntimeError(f"{label} {name} translation mismatch")
            del actual
        readers.reverse()
    for row in result.values():
        for key in ("wall_ms", "cpu_ms"):
            row["median_" + key] = median(row[key])
    return dict(result, selected=bool(seen), input_bytes=len(raw))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=10)
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be positive")
    print(json.dumps({"system": platform.system(), "python": platform.python_version(),
                      "runs": args.runs, "cases": {
                          label: measure(label, raw, expected, args.runs)
                          for label, raw, expected, _ in fixtures()}}, indent=2))
