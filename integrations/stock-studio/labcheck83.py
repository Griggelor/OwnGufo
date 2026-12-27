"""Fixed lab83 identities and bounded, content-free result validation."""
import json
import re

SOURCE = "08a082cab147667f3cba5f23b721f6732afb62c2"
PINS = {
    "mtp": "6080ee1bb95328fba891c4fdfaa095eeec770a83880462ce88a867770a3c3f47",
    "compact": "e2fbf25d5826d25ce55f05bc657982e17b906d920b3a539a1b2000bee4a3e32a",
}
HOST = dict(schema="mtp83.v1", ok=True, backend="host", cases=32000, heads=51790,
            single=51790, chained=30040, extra=0, errors_checked=10, fallbacks=3)
DEVICE = dict(HOST, backend="gfx1151", wave=32, gpu_cases=2560, gpu_heads=4150,
              gpu_single=4150, gpu_chained=2440, gpu_errors_checked=10, gpu_fallbacks=3)


def _require(ok):
    if not ok:
        raise ValueError("invalid lab83 result")


def _unique(items):
    result = dict(items)
    _require(len(result) == len(items))
    return result


def _pairs(times):
    a, b = times["A"], times["B"]
    return dict(a_us=a, b_us=b, change_pct=round(100*(sum(b)/sum(a)-1), 3),
                shorter_in_both_pairs=all(y < x for x, y in zip(a, b, strict=True)))


def _mtp(text, host):
    _require(text.count("\n") == 1)
    result = json.loads(text, object_pairs_hook=_unique)
    _require(type(result) is dict)
    expected = HOST if host else DEVICE
    runs = result.pop("runs", None)
    _require(type(runs) is list and len(runs) == (0 if host else 4))
    _require(result == expected and all(type(result[k]) is type(v) for k,v in expected.items()))
    if host:
        return {}
    times = {"A": [], "B": []}
    for arm, run in zip("ABBA", runs, strict=True):
        _require(type(run) is dict)
        us = run.pop("us", None)
        _require(type(us) is int and 0 < us <= 180_000_000)
        policy, count, size = ("single",4150,348600) if arm == "A" else ("chained",2440,444320)
        _require(run == dict(policy=policy, heads=4150, handoffs=count, bytes=size))
        _require(all(type(run[k]) is int for k in ("heads","handoffs","bytes")))
        times[arm].append(us)
    return dict(DEVICE, single_bytes=348600, chained_bytes=444320, **_pairs(times))


def _compact(text, host):
    if host:
        _require(text == "COMPACT83 READY\n")
        return {}
    lines = text.split("\n")
    _require(len(lines) == 10 and lines[-2] ==
             "PASS compact83 mode=gfx1151 rows=545 failed=6 ids=1116160 density=6 invalid=2")
    cases = []
    for case, (end, rows, failed) in enumerate(((65536, 512, 1), (130000, 33, 5))):
        times = {"A": [], "B": []}
        for j, arm in enumerate("ABBA", 4*case):
            prefix = (f"CASE end={end} rows={rows} arm={arm} work={failed} "
                      f"read_bytes={rows*4 if arm == 'A' else 0} us=")
            _require(lines[j].startswith(prefix))
            us = lines[j][len(prefix):]
            _require(re.fullmatch(r"(?:0|[1-9][0-9]{0,8})[.][0-9]{3}", us)
                     and 0 < float(us) <= 180_000_000)
            times[arm].append(float(us))
        cases.append(dict(end=end, rows=rows, failed=failed, a_read_bytes=rows*4,
                          b_read_bytes=0, **_pairs(times)))
    return dict(arch="gfx1151", wave=32, rows=545, failed=6, ids=1116160, cases=cases)


def parse(kind, data, host=False):
    _require(kind in PINS and type(data) is bytes and 0 < len(data) <= 8192)
    text = data.decode("ascii").replace("\r\n","\n")
    _require(text.endswith("\n") and "\r" not in text)
    return (_mtp if kind == "mtp" else _compact)(text, host)
