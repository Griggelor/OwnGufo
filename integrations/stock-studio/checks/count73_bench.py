"""Memory cost of producing the private Studio length response, no network or model."""
import gc
from pathlib import Path
import platform
import statistics
import sys
import tracemalloc

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bridge


def original(count, write):
    # G72 Handler.paired_count followed by Handler.reply.
    write(bridge.encode({"tokens": [None] * count, "input_tokens": count, "studio_count_only": True}))


def streaming(count, write):
    bridge.StudioCount(count).send(write)


def discard(chunk):
    pass


def measure(fn, count):
    gc.collect()
    tracemalloc.start()
    try:
        fn(count, discard)
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def main():
    print(platform.python_implementation(), platform.python_version(),
          "shared bytes", len(bridge.StudioCount.block))
    for count in (6001, 130000, 262144, 1048576):
        baseline = bytearray()
        current = bytearray()
        original(count, baseline.extend)
        streaming(count, current.extend)
        if current != baseline or len(current) != len(bridge.StudioCount(count)):
            raise ValueError("Wire mismatch")
        del baseline, current
        peaks = {original: [], streaming: []}
        for i in range(5):
            for fn in (peaks if i % 2 else reversed(peaks)):
                peaks[fn].append(measure(fn, count))
        print(count, "peak bytes, median of five", *(statistics.median(v) for v in peaks.values()))


if __name__ == "__main__":
    main()
