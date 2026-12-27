"""Run with the G80R1 stock-studio directory as argument. Adapter CPU only."""
import argparse
import gc
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import statistics
import sys
import time
import tracemalloc

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bridge


def load(root, name, expected):
    path = root / (name + ".py")
    if hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != expected:
        raise ValueError(f"{name} must be G80R1")
    spec = importlib.util.spec_from_file_location(name + "_r1", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def compare(before, size, budget, suffix):
    image = "data:image/png;base64," + "ABCD" * (size << 18) + suffix
    content = [{"type": "text", "text": "汉🙂" + " agent" * 80000},
               {"type": "image_url", "image_url": {"url": image}}]
    body = {"messages": [{"role": "user", "content": content}]}
    raw = bridge.encode(body)
    expected = raw if budget is None else bridge.encode(dict(body, reasoning_budget_tokens=budget))
    del image, body, content
    modules = {"r1": before, "current": bridge}
    row = dict(image_mib=size, rewrite=budget is not None, suffix=repr(suffix), input_bytes=len(raw))
    for label, module in modules.items():
        gc.collect()
        tracemalloc.start()
        out = module.translate(bridge.CHAT, raw, budget=budget)
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        if out != expected or (out is raw) != (budget is None):
            raise ValueError("incorrect warmup")
        del out
        row[label] = dict(peak_bytes=peak, ms=[], cpu_ms=[])
    for i in range(10):
        for label in (list(modules) if i % 2 == 0 else list(reversed(modules))):
            cpu = time.process_time_ns()
            start = time.perf_counter_ns()
            out = modules[label].translate(bridge.CHAT, raw, budget=budget)
            elapsed = time.perf_counter_ns() - start
            cpu = time.process_time_ns() - cpu
            if out != expected or (out is raw) != (budget is None):
                raise ValueError("incorrect replay")
            del out
            row[label]["cpu_ms"].append(round(cpu / 1e6, 3))
            row[label]["ms"].append(round(elapsed / 1e6, 3))
    for label in modules:
        row[label]["median_cpu_ms"] = statistics.median(row[label]["cpu_ms"])
        row[label]["median_ms"] = statistics.median(row[label]["ms"])
    print(json.dumps(row), flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("g80r1", type=Path)
    args = cli.parse_args()
    base = load(args.g80r1, "bridge", "3fc0e120fb34531b9f163fd7e31dd95da2b5efd72adaf7dca79433849ae32dce")
    base.transport80 = load(args.g80r1, "transport80", "f4e658a4197433886e9ff7ab604e4414196217dc54d6ae081cf486ec44aea769")
    print(json.dumps(dict(system=platform.system(), python=platform.python_version())))
    for mib in (1, 8, 32):
        for budget in (7, None):
            compare(base, mib, budget, "")
    for suffix in ("汉", "\\"):
        compare(base, 1, 7, suffix)
