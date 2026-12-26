"""Measure bridge.translate only, without Studio, model inference or network traffic.

From integrations/stock-studio in the source tree:
    python -B checks/adapter_bench72.py
    python -B checks/adapter_bench72.py --g71 /path/to/trusted/G71 --runs 7

The optional G71 checkout or adapter source directory supplies bridge.py.
Both versions share the current imports. The fixtures exercise translation only.
Peak traced Python allocations exclude input creation and are measured separately.
"""
import argparse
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
from test_bridge72 import tool


def fixtures():
    image = {"image_url": {"url": "data:image/png;base64," + "A" * 8388608}}
    body = {"messages": [{"role": "user", "content": ["Hallo 🙂", image]}]}
    yield "plain", bridge.encode(body), bridge.encode(body)
    yield ("rewrite", bridge.encode(dict(body, enable_thinking=True)),
           bridge.encode(dict(body, chat_template_kwargs={"enable_thinking": True})))
    yield ("escaped_rewrite", json.dumps(dict(body, enable_thinking=True)).encode(),
           bridge.encode(dict(body, chat_template_kwargs={"enable_thinking": True})))
    tools = [tool(str(i), i) for i in range(1000)]
    visible = tools[::-1]
    yield ("tools", bridge.encode({"tools": tools, "chat_template_kwargs": {"tools": visible}}),
           bridge.encode({"tools": visible, "chat_template_kwargs": {}}))


def baseline(root):
    path = root / "bridge.py"
    if not path.is_file():
        path = root / "integrations/stock-studio/bridge.py"
    if not path.is_file() or path.samefile(bridge.__file__):
        raise SystemExit("Supply a separate G71 source checkout or adapter directory.")
    spec = importlib.util.spec_from_file_location("bridge71", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def measure(versions, runs, raw, expected):
    results = {}
    for key, module in versions.items():
        tracemalloc.start()
        try:
            actual = module.translate(module.CHAT, raw)
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        if actual != expected:
            raise RuntimeError(f"{key} warmup returned different bytes")
        results[key] = {"peak_mib": round(peak / (1 << 20), 2), "ms": []}
    order = list(versions.items())
    for _ in range(runs):
        for key, module in order:
            start = time.perf_counter()
            actual = module.translate(module.CHAT, raw)
            elapsed = (time.perf_counter() - start) * 1000
            if actual != expected:
                raise RuntimeError(f"{key} returned different bytes")
            results[key]["ms"].append(round(elapsed, 2))
        order.reverse()
    for row in results.values():
        times = row["ms"]
        row.update(median_ms=statistics.median(times), min_ms=min(times), max_ms=max(times))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--g71", type=Path)
    parser.add_argument("--runs", type=int, default=7)
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be positive")
    versions = {"G71": baseline(args.g71)} if args.g71 else {}
    versions["current"] = bridge
    print(json.dumps({"python": platform.python_version(), "system": platform.system(), "runs": args.runs,
                      "translate": {name: {"bytes": len(raw), **measure(versions, args.runs, raw, expected)}
                                    for name, raw, expected in fixtures()}}, indent=2))


if __name__ == "__main__":
    main()
