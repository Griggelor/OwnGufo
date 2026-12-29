"""Repeat both real TCP paths in one process. Check handles after server_close."""
import os
from pathlib import Path
import runpy
import sys
import threading
import time

if not __debug__ or len(sys.argv) != 2 or not sys.platform.startswith("linux"):
    raise SystemExit("use Linux without -O and with extracted Adapter/runtime")
root = Path(__file__).resolve().parents[2]
runtime = Path(sys.argv[1]).resolve(strict=True)
sys.path.insert(0, str(runtime))
import bridge
assert Path(bridge.__file__).resolve().parent == runtime


def snapshot():
    return len(os.listdir("/proc/self/fd")), len(threading.enumerate())


start = snapshot()
for cycle in range(3):
    for test in ("lab81r1/loopback.py", "lab84/loopback84.py"):
        runpy.run_path(str(root/test), run_name="__main__")
        end = time.monotonic() + 3
        while snapshot() != start and time.monotonic() < end:
            time.sleep(.02)
        assert snapshot() == start, (cycle, test, start, snapshot())
        print(cycle, test, "after shutdown (handles, threads)", start)
