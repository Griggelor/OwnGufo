"""Measure bridge.translate including JSON validation, without network or GPU.

Run python -B checks/transport80_bench.py --runs 9 from stock-studio.
G79 writer is injected only after normal translation and unchanged-byte checks.
The synthetic data URI stresses transport only. No image decoder is invoked.
"""
import argparse
from io import BytesIO
import json
from pathlib import Path
import platform
from statistics import median
import sys
import time
import tracemalloc
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bridge
import transport80


def fixtures():
    image = {"type": "image_url", "image_url": {"url": "data:image/png;base64," + "A" * (8 << 20)}}
    for label, text, visual, rewrite, escaped in (
            ("small", "Hallo", False, True, False),
            ("text", "Großer Text. " * 90000, False, True, False),
            ("raw_image", "🙂", True, False, False),
            ("ascii_image", "hello", True, True, False),
            ("unicode_image", "Hallo 🙂", True, True, False),
            ("escaped_image", "Hallo 🙂", True, True, True),
            ("mixed", 'Liste "1"\n' * 48000 + "🙂", True, True, False)):
        content = [{"type": "text", "text": text}]
        if visual:
            content.append(image)
        original = {"messages": [{"role": "user", "content": content}]}
        expected = dict(original)
        if rewrite:
            original["enable_thinking"] = False
            expected["chat_template_kwargs"] = {"enable_thinking": False}
        raw = json.dumps(original, ensure_ascii=escaped, separators=(",", ":")).encode()
        yield label, raw, bridge.encode(expected), visual and rewrite

    for label, extra in (("numbers", list(range(180000))),
                         ("fields", dict.fromkeys(map(str, range(120000)), 1))):
        body = {"image": "data:image/png;base64,AA==", "extra": extra}
        yield label, bridge.encode(dict(body, verbose=False)), bridge.encode(body), True


def measure(raw, expected, should_rewrite, runs):
    calls = 0
    choices = []
    predicate = transport80._eligible

    def observed(payload):
        choice = predicate(payload)
        choices.append(choice)
        return choice

    def previous(payload, raw, traced=None, *, literals=None):
        assert traced is None and literals is None
        nonlocal calls
        calls += 1
        # The exact G79 decision at the large UTF-8 data-URI branch.
        if not raw.isascii() or b"\\u" in raw:
            encoder = json.JSONEncoder(ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            with BytesIO() as data:
                for fragment in encoder.iterencode(payload):
                    data.write(fragment.encode())
                return data.getvalue()
        return bridge.encode(payload)

    writers = [("g79", previous), ("g80", transport80.encode_large)]
    result = {name: {"cpu_ms": [], "wall_ms": []} for name, _ in writers}
    for iteration in range(runs + 1):
        for name, writer in writers:
            row = result[name]
            # Keep both historical writer measurements on the original reader.
            with (patch.object(transport80, "read_media", lambda *args, **kwargs: None),
                  patch.object(transport80, "encode_large", writer),
                  patch.object(transport80, "_eligible", observed)):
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
            if actual != expected:
                raise RuntimeError(f"{name} translation mismatch")
            del actual
        writers.reverse()
    if calls != (runs + 1) * int(should_rewrite):
        raise RuntimeError("Unexpected writer selection")
    if len(choices) != calls or len(set(choices)) > 1:
        raise RuntimeError("Inconsistent writer selection")
    for row in result.values():
        for key in ("wall_ms", "cpu_ms"):
            row["median_" + key] = median(row[key])
    result["writer"] = ("chunked" if choices[0] else "fallback") if choices else "unchanged_path"
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=9)
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be positive")
    print(json.dumps({"system": platform.system(), "python": platform.python_version(),
                      "runs": args.runs, "cases": {
                          label: {"input_bytes": len(raw), **measure(raw, expected, changed, args.runs)}
                          for label, raw, expected, changed in fixtures()}}, indent=2))
