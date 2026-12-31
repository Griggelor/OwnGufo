"""A06 controlled replay evaluator. Never infer common state from telemetry."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Trial:
    # Opaque in-memory equality labels from an external controlled replay.
    # No raw prefix, inputs, expert IDs, logits or cache state are exported.
    state: object
    prefix: object
    routes: object
    settings: object
    outcome: object
    head: dict
    following: dict


def check(ok):
    if not ok:
        raise ValueError("unmatched GPU88 replay")


def compare(short: Trial, wide: Trial, restored: Trial):
    """Compare R to R+1, including the next pass and a restored R control.

    Accept only previously parsed events from the same controlled experiment.
    The wider trial keeps the same number of rows. A different final state or
    more accepted outputs requires a separate end-to-end comparison.
    """
    for t in (short, wide, restored):
        for name in ("state", "prefix", "routes", "settings", "outcome"):
            check(getattr(t, name) is not None and getattr(t, name) == getattr(short, name))
        a, b = t.head, t.following
        check(a["valid"] == b["valid"] == 1)
        check(a["rows"] == b["prev"] and 1 <= b["keep"] <= a["rows"])
        check(b["pos"] == a["pos"] + b["keep"])
        check(b["replay"] == (b["keep"] if a["rows"] > 1 else 0) and not b["settled"])
        check(a["mx"] == b["mx"] == 0)
        for k in ("block", "pos", "ffn", "route", "e2"):
            check(a[k] == short.head[k] and b[k] == short.following[k])
        for k in ("prev", "keep", "replay", "settled"):
            check(a[k] == short.head[k])
        for k in ("rows", "keep", "mixer", "dsa", "hold", "idx", "splits"):
            check(b[k] == short.following[k])
    for k in ("rows", "mixer", "hold", "dsa", "idx", "splits"):
        check(short.head[k] == restored.head[k])
    check(wide.head["rows"] == short.head["rows"] + 1)

    def cost(row):
        return row["trunk_us"] + row["head_us"]

    now = cost(wide.head) - cost(short.head)
    then = cost(wide.following) - cost(short.following)
    drift = (cost(restored.head) + cost(restored.following)
             - cost(short.head) - cost(short.following))
    return dict(rows=short.head["rows"], keep=wide.following["keep"],
                current_us=now, following_us=then, combined_us=now + then,
                restore_delta_us=drift)


def validate(example):
    from dataclasses import replace
    controls = [object() for _ in range(5)]
    n = 0

    def trial(width, keep, delta):
        a = dict(example, rows=width, prev=0, keep=0, replay=0, settled=0, mx=0, used=0,
                 mixer="mega" if width < 8 else "fused", trunk_us=1000+delta)
        b = dict(a, rows=3, prev=width, keep=keep, replay=keep if width > 1 else 0,
                 block=1, pos=a["pos"]+keep, mixer="mega", trunk_us=1000-delta//2)
        return Trial(*controls, a, b)

    for width in range(1, 8):
        for keep in range(1, width+1):
            a = trial(width, keep, 0)
            b = trial(width+1, keep, 40)
            c = trial(width, keep, 2)
            v = compare(a, b, c)
            assert v["combined_us"] == 20 and v["following_us"] == -20 and v["restore_delta_us"] == 1
            n += 1
            for bad in (replace(b, state=None), replace(b, prefix=object()), replace(b, routes=object()),
                        replace(b, outcome=object()), replace(b, settings=object()),
                        replace(b, following=dict(b.following, prev=width)),
                        replace(b, head=dict(b.head, valid=0)), replace(b, head=dict(b.head, mx=4))):
                try:
                    compare(a, bad, c)
                except ValueError:
                    continue
                raise AssertionError("unmatched GPU88 control accepted")
    print(f"A06 host: {n} synthetic width pairs and {n*8} mismatched controls")
