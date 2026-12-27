"""Differential replay. Supply G80 bridge.py and transport80.py in a directory.
Optional --limit also exercises large synthetic inputs (over 1 GiB transient).
"""
import argparse
from collections import Counter
import gc
import hashlib
import importlib.util
import json
from pathlib import Path
import random
import sys
import tracemalloc

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bridge


def load(source, stem, digest):
    path = source / (stem + ".py")
    if hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != digest:
        raise ValueError(f"unreviewed {stem} input")
    spec = importlib.util.spec_from_file_location(stem + "_g80", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def translate(module, raw, route, budget):
    try:
        out = module.translate(route, raw, budget=budget)
        return ("ok", out is raw, out)
    except (ValueError, TypeError, RecursionError) as exc:
        return (type(exc).__name__,)


def check(before):
    rng = random.Random(8781)
    counts = Counter()

    def compare(raw):
        route = rng.choice([bridge.CHAT, bridge.COUNT, "/apply-template", "/v1/responses", "/v1/responses/input_tokens"])
        budget = rng.choice([1, None])
        old = translate(before, raw, route, budget)
        new = translate(bridge, raw, route, budget)
        if old != new:
            raise ValueError(f"case {sum(counts.values()) + 1} differs")
        counts[old[0]] += 1

    uri = 'data:image/png;base64,' + 'A' * (1 << 20)
    for key in ['pre"url', '"image_url', 'url', 'image_url', 'prefix\\"url', '汉"image_url', 'urn', 'url\x00', '\x000']:
        for obj in [{key: uri}, {'url': uri, 'tools': [{key: uri}]},
                    {'messages': [{key: uri}], 'other': {'image_url': uri}}]:
            compare(bridge.encode(obj))
    wire = bridge.encode({'url': uri, 'input': [{'a': '🙂', 'url': 0, 'other': 'x'}]})
    for _ in range(250):
        i = rng.choice([rng.randrange(40), len(wire)-rng.randrange(1,63), rng.randrange(len(wire))])
        replace = rng.choice([b'"', b'\\', b'\0', b'\t', b'\r', b'\x7f', b'\xfe', b'\xef\xbb\xbf',
                              b'\\u00000', b'\\uD800', b'\\u0075', b'', b'{}', b'1e999', b'NaN', b']', b'\\/', b'\xff'])
        compare(wire[:i]+replace+wire[i+rng.randrange(0,3):])
    for key in [b'"url"', b'"image_url"', b'"\\u0075rl"', b'"u\\u0072l"', b'"url\\u0000"', b'"\\u00000"', b'"z"']:
        for val in [b'null', b'NaN', b'1e400', b'"\\u00000"', b'"\\u00001"', b'"\\uD800"', b'false',
                    b'{"url":"\\u00000"}', b'\0', b'[]']:
            compare(wire[:-1]+b','+key+b':'+val+b'}')
    print(sum(counts.values()), json.dumps(counts, sort_keys=True))


def peak(module, raw):
    gc.collect()
    tracemalloc.start()
    try:
        if module.translate(bridge.CHAT, raw) is not raw:
            raise ValueError("forwarding changed")
        return round(tracemalloc.get_traced_memory()[1] / (1 << 20), 2)
    finally:
        tracemalloc.stop()


def stress(before):
    for count, suffix in ((1, b''), (32, b''), (1, '🙂'.encode())):
        start = b'{"url":"data:image/png;base64,'
        end = suffix + '","text":"🙂"}'.encode()
        n = (bridge.LIMIT-11-(count-1))//count-len(start+end)
        raw = b'{"list":[' + b','.join([start+b'A'*n+end]*count) + b']}'
        print(len(raw), count, "fallback" if suffix else "ascii_uri", peak(before, raw), peak(bridge, raw))
        del raw


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("g80", type=Path)
    cli.add_argument("--limit", action="store_true")
    args = cli.parse_args()
    base = load(args.g80, "bridge", "4d4cf0b228a8e2451618213212b90e57f578735d468d89c7b1b5b625944eb3ba")
    base.transport80 = load(args.g80, "transport80", "be2d79786f4b96d464987a0db85dfeb854806882903e57beb1fe0d6599ab2352")
    check(base)
    if args.limit:
        stress(base)
