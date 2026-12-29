"""Synthetic Studio body replay. Compare the same bridge with two transport modules."""
import importlib.util
import json
from pathlib import Path
import statistics
import sys
import time
import tracemalloc
from unittest.mock import patch


def fixture(sizes=(144, 176, 196, 228, 432, 468, 536), total=3036383, *, last=True, history=400):
    """Sizes in KiB of base64. Neither image contents nor token counts are inferred."""
    parts = [{"type": "image_url", "image_url": {"url": "data:image/png;base64," +
              ("AQ/+","AQAA","AQBB","AQCC")[i % 4]*(size*256)}} for i, size in enumerate(sizes)]
    media = {"role": "user", "content": parts}
    messages = [{"role": "user", "content": "Übung 🙂\n"} for _ in range(history)]
    text = {"type": "text", "text": ""}
    parts.insert(0 if last else len(parts), text)
    body = {"messages": messages+[media] if last else [media]+messages}
    encode = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":")).encode()
    controls = dict(verbose=True, timings_per_token=True, response_fields=["id_slot"])
    more = total - len(encode(dict(body, **controls)))
    if more < 0:
        raise ValueError("Synthetic body too small")
    text["text"] = ("abcdef " * (1+more//7))[:more]
    return encode(dict(body, **controls)), encode(body)


def compare(bridge, before, after, label, pair):
    raw, expected = pair
    times, peaks, paths = [[], []], [[], []], ["", ""]
    for i in range(18):
        for slot in ((1, 0) if i % 2 else (0, 1)):
            module = (before, after)[slot]
            with patch.object(bridge, "transport80", module):
                if i >= 15:
                    tracemalloc.start()
                start = time.perf_counter_ns()
                body = bridge.translate(bridge.CHAT, raw, _wire=True)
                ns = time.perf_counter_ns() - start
                if i >= 15:
                    peaks[slot].append(tracemalloc.get_traced_memory()[1]/1048576)
                    tracemalloc.stop()
                elif i > 0:
                    times[slot].append(ns/1e6)
            parts = (body,) if isinstance(body, bytes) else body.parts
            if len(body) != len(expected) or b"".join(parts) != expected:
                raise RuntimeError("Transport mismatch")
            paths[slot] = "bytes" if isinstance(body, bytes) else f"views={body.images}"
            del parts, body
    print(label, len(raw), len(expected), *paths, *(f"{statistics.median(v):.3f}" for v in times+peaks), flush=True)


def main(baseline):
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    import bridge
    import transport80
    spec = importlib.util.spec_from_file_location("prior_transport", baseline)
    old = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)
    if Path(old.__file__).resolve() == Path(transport80.__file__).resolve():
        raise ValueError("Provide the original transport80.py")
    print("case input output before after before_ms after_ms before_peak_MiB after_peak_MiB")
    for mode in ("python", "sse2"):
        if mode == "sse2":
            import ctypes
            import subprocess
            import tempfile
            snippet = (root/"host.cpp").read_text().split("// @span84 begin")[1].split("// @span84 end")[0]
            with tempfile.TemporaryDirectory() as work:
                lib = Path(work)/"scan.so"
                subprocess.run(["g++", "-x", "c++", "-std=c++17", "-O2", "-msse2", "-fPIC",
                                "-shared", "-", "-o", lib], input=snippet, text=True, check=True)
                old._SCAN84 = transport80._SCAN84 = transport80._bind84(ctypes.CDLL(str(lib)))
        else:
            old._SCAN84 = transport80._SCAN84 = None
        for label, kwargs in (("small", dict(sizes=(32,), total=150000, history=1)),
                              ("mixed_first", dict(last=False)), ("mixed_last", {}),
                              ("medium_first", dict(sizes=(220,)*7, last=False)),
                              ("medium_last", dict(sizes=(220,)*7)),
                              ("large", dict(sizes=(16384,), total=17 << 20))):
            compare(bridge, old, transport80, mode+"_"+label, fixture(**kwargs))


if __name__ == "__main__":
    main(sys.argv[1])
