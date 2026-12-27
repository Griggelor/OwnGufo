"""Time the Studio pairing work only. Response serialization included, native count excluded."""
import hashlib
import json
from pathlib import Path
import statistics
import sys
import time
import tracemalloc

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bridge


def work(text, request, use_wire):
    pair = (hashlib.sha256(text.encode()).digest(), b"opaque", time.monotonic()+5)
    response = bridge.encode(dict(prompt=text))
    if use_wire:
        pair = bridge.bind85(pair, response)
    size = len(response)
    del response
    if use_wire and bridge.exact85(pair, request):
        return size, "wire"
    body = json.loads(request, object_pairs_hook=bridge.unique)
    if (time.monotonic() >= pair[2] or not isinstance(body, dict)
            or set(body) != {"content", "add_special"} or body["add_special"] is not True
            or not isinstance(body["content"], str)
            or hashlib.sha256(body["content"].encode()).digest() != pair[0]):
        raise AssertionError("mismatch")
    return size, "parsed"


def bench(text, canonical):
    request = json.dumps(dict(content=text, add_special=True), ensure_ascii=False,
                         separators=(",",":") if canonical else None, allow_nan=False).encode()
    expected = len(bridge.encode(dict(prompt=text)))
    def once(new):
        size, route = work(text, request, new)
        if size!=expected or route!=("wire" if new and canonical else "parsed"):
            raise AssertionError("route")
    for new in (False,True):
        once(new)
    times = ([],[])
    for _ in range(10):
        for new in (False,True,True,False):
            begin = time.perf_counter_ns()
            once(new)
            times[new].append((time.perf_counter_ns()-begin)/1e6)
    result = dict(input_bytes=len(request),canonical=canonical)
    for new,label in enumerate(("before","after")):
        tracemalloc.start()
        once(new)
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        result[label] = dict(median_ms=round(statistics.median(times[new]),3),peak_bytes=peak,
                             faster_samples=sum(x<y for x,y in zip(times[new],times[1-new])))
    return result


if __name__=="__main__":
    sample = 'Werkzeug {"x": 1, "id": "Köln"}\n<image> ☀ 🧰\t'
    print(json.dumps([bench(s,mode) for s,mode in
                      (("short",True), ("a"*(512*1024),True),
                       (sample * 10000,True),(sample * 10000,False))],indent=2))
