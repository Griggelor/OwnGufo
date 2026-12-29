"""Measure translate() with G81R4 fallback and G81R5 on identical immutable input."""
import ctypes
import hashlib
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time
import tracemalloc
from unittest.mock import patch

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(Path(sys.argv[1]).resolve(strict=True) if len(sys.argv)>1 else root))
import bridge
import transport80 as wire
if not __debug__ or Path(wire.__file__).parent != Path(sys.path[0]):
    raise SystemExit("use without -O and with the extracted runtime or source tree")


def bench(mib, last):
    image = {"role":"user","content":[{"image_url":{"url":"data:image/png;base64,"+"A"*(mib<<20)}}]}
    text = [{"role":"user","content":("Werkzeug 🙂漢 "+str(i)+" ")*25} for i in range(400)]
    raw = bridge.encode(dict(messages=text+[image] if last else [image]+text))
    del image, text
    times, peaks = [[],[]], [[],[]]
    digest = None
    for i in range(12):
        for active in ((1,0) if i%2 else (0,1)):
            with patch.object(wire,"_history86",wire._history86 if active else lambda *_:False):
                if i>=9:
                    tracemalloc.start()
                start = time.perf_counter_ns()
                body = bridge.translate(bridge.CHAT,raw,budget=2,_wire=True)
                ns = time.perf_counter_ns()-start
                if i>=9:
                    peaks[active].append(tracemalloc.get_traced_memory()[1]/(1<<20))
                    tracemalloc.stop()
                elif i>0:
                    times[active].append(ns/1e6)
            assert type(body) is (wire.WireBody if active else bytes)
            if active:
                assert len(body.parts)==3 and body.parts[1].obj is raw
            h = hashlib.sha256()
            for item in (body if active else [body]):
                h.update(item)
            assert digest in (None,h.digest())
            digest = h.digest()
            del body, item
    result = [statistics.median(v) for v in times+peaks]
    print(mib,"last" if last else "first",*(f"{v:.2f}" for v in result),flush=True)


with tempfile.TemporaryDirectory() as work:
    lib = Path(work)/"scan.so"
    snippet = (root/"host.cpp").read_text().split("// @span84 begin")[1].split("// @span84 end")[0]
    subprocess.run(["g++","-x","c++","-std=c++17","-Wall","-Wextra","-Werror","-O2","-msse2",
                    "-fPIC","-shared","-","-o",lib],input=snippet,text=True,check=True)
    with patch.object(wire,"_SCAN84",wire._bind84(ctypes.CDLL(str(lib)))):
        print("MiB location R4_ms R5_ms R4_peak_MiB R5_peak_MiB")
        for size in (1,8,32):
            for last in (False,True):
                bench(size,last)
