"""G81 vs current sender preparation. No GPU or network, fixture inputs already resident."""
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


def load(root, name, sha):
    path = root / (name + ".py")
    if hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != sha:
        raise ValueError(f"{name} must be G81")
    spec = importlib.util.spec_from_file_location(name + "_base", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def digest(body):
    h = hashlib.sha256()
    for part in ((body,) if type(body) is bytes else body):
        h.update(part)
    return h.digest()


def run(before, size, rewrite):
    content = [{"type":"text", "text":"汉🙂" + " agent" * 80000},
               {"type":"image_url", "image_url":{"url":"data:image/png;base64," + "ABCD" * (size << 18)}}]
    data = {"messages":[{"role":"user", "content":content}]}
    raw = bridge.encode(dict(data, verbose=True) if rewrite else data)
    expected = digest(bridge.encode(data))
    del data, content
    paths = {"base":lambda:before.translate(bridge.CHAT,raw),
             "wire":lambda:bridge.translate(bridge.CHAT,raw,_wire=True)}
    row = dict(image_mib=size, rewrite=rewrite, input_bytes=len(raw))
    for k,fn in paths.items():
        gc.collect()
        tracemalloc.start()
        out = fn()
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        assert digest(out)==expected and (out is raw)==(not rewrite)
        row[k]=dict(peak_bytes=peak,ms=[],cpu_ms=[])
        del out
    for i in range(10):
        for k in (list(paths) if not i%2 else list(reversed(paths))):
            start_cpu = time.process_time_ns()
            start = time.perf_counter_ns()
            out = paths[k]()
            row[k]["ms"].append(round((time.perf_counter_ns()-start)/1e6,3))
            row[k]["cpu_ms"].append(round((time.process_time_ns()-start_cpu)/1e6,3))
            assert digest(out)==expected and (out is raw)==(not rewrite)
            del out
    for k in paths:
        for unit in ("ms","cpu_ms"):
            row[k]["median_"+unit] = round(statistics.median(row[k][unit]),3)
    print(json.dumps(row),flush=True)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("g81",type=Path)
    folder=cli.parse_args().g81
    base=load(folder,"bridge","2643f5c76ba71cd4e8fed020a29f9ea003fa9f7d10ef2d8e4954e5d6739af41c")
    base.transport80=load(folder,"transport80","10b040c56c0c5685eeb61367bb2bc8707a31719b1ffd7106c248284eab76bfba")
    print(json.dumps(dict(system=platform.system(),python=platform.python_version())))
    for mib in (1,8,32):
        for rewrite in (False,True):
            run(base,mib,rewrite)
