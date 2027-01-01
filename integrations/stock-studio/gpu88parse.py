"""Decode the fixed, content-free Nano GPU88 event. Reject partial records."""
import re

EVENT = "event=nano_gpu88"
LABELS = {
    "mixer": ("gdp", "mega", "all", "fused", "mqa"),
    "ffn": ("none", "dense", "moe"),
    "dsa": ("none", "dense", "scores", "filtered"),
}
FIELDS = (
    "rows prev keep replay settled pos block mixer ffn route hold e2 mx used dsa idx splits "
    "trunk_us head_us embed_us block_us read_us mix_us bridge_us ffn_us tail_us router_us "
    "latent_us up_us down_us wait_us fork_us side_us index_us iwait_us select_us attn_us valid"
).split()
ROW = re.compile(EVENT + "".join(
    " " + k + "=(" + ("|".join(LABELS[k]) if k in LABELS else r"-1|0|[1-9][0-9]{0,9}") + ")"
    for k in FIELDS))


class MarkerError(ValueError):
    """Fixed labels only. Never copy a decoder error or raw log into the report."""


def require(ok, category="shape"):
    if not ok:
        raise MarkerError(category)


def _decode(line: str) -> dict | None:
    marker = re.search(r"(?<!\S)event=nano_gpu88(?=\s|$)", line)
    if not marker:
        return None
    prefix = line[:marker.start()]
    require("event=" not in prefix and "\n" not in prefix and "\r" not in prefix, "prefix")
    record = ROW.fullmatch(line[marker.start():].removesuffix("\n").removesuffix("\r"))
    require(record is not None, "schema")
    v = {k: val if k in LABELS else int(val) for k, val in zip(FIELDS, record.groups())}
    rows, prev, keep = v["rows"], v["prev"], v["keep"]
    require(1 <= rows <= 8 and 0 <= keep <= prev <= 8 and bool(prev) == bool(keep))
    require(0 <= v["pos"] <= 2147483647 - rows and 0 <= v["block"] < 256)
    require(0 <= v["replay"] <= 8 and 0 <= v["settled"] <= 8)
    require(not (v["replay"] and v["settled"]), "transition")
    if prev:
        require(v["replay"] + v["settled"] == (keep if prev > 1 else 0), "transition")
    else:
        require(not v["settled"], "transition")  # Untraced producers may supply a replay.
    require(all(v[k] in (0, 1) for k in ("route", "hold", "idx", "e2", "valid")))
    route = v["route"]
    require(not route or v["ffn"] == "moe")
    require(not v["hold"] or (route and rows == 1))
    require(not v["e2"] or route)
    require(0 <= v["mx"] <= 63)
    require(v["used"] == (v["mx"] & (51 if rows == 1 else 60) if route else 0))
    require(v["mixer"] != "all" or rows == 1)
    require(v["mixer"] != "mega" or rows <= 7)
    mqa = v["mixer"] == "mqa"
    if mqa:
        require(v["splits"] in (0, 32))
        if v["pos"] + rows <= 2048:
            require(v["dsa"] == "dense" and not v["idx"])
        else:
            require(v["dsa"] in ("scores", "filtered"))
            require(v["dsa"] != "filtered" or (rows >= 3 and v["pos"] >= 65536))
    else:
        require(v["splits"] == -1 and v["dsa"] == "none" and not v["idx"])

    for field, expected in _intervals(v):
        value = v[field + "_us"]
        require(-1 <= value <= 1000000000, "time_range")
        if not expected:
            require(value == -1, "unexpected_time")
        elif v["valid"]:
            require(value >= 0, "missing_time")
    return v


def _intervals(v):
    for expected, fields in (
        (True, "trunk head embed block read mix bridge ffn tail"),
        (v["route"], "router latent up down wait fork side"),
        (v["idx"], "index iwait select"),
        (v["mixer"] == "mqa", "attn"),
    ):
        for field in fields.split():
            yield field, expected


def _timing_reason(v):
    """First failed invariant. Native checks mirror Gpu88::Read in native88/gpu.py."""
    if not v["valid"]:
        for field, expected in _intervals(v):
            if expected and v[field + "_us"] < 0:
                return "missing_" + field
    if v["block_us"] > v["trunk_us"] + 1:
        return "block_gt_trunk"
    if v["side_us"] > v["fork_us"] + 1:
        return "side_gt_fork"
    if v["fork_us"] > v["block_us"] + 1:
        return "fork_gt_block"
    if v["index_us"] > v["mix_us"] + 1:
        return "index_gt_mix"
    if v["embed_us"] + v["block_us"] > v["trunk_us"] + 2:
        return "embed_block_gt_trunk"
    if not v["valid"]:
        return "native_unspecified"
    # Extra cross-checks. Keep independent rounding bounds, even for the
    # diagnostic path. Never add side-stream durations to the main stream.
    if v["attn_us"] > v["mix_us"] + 1:
        return "attention_gt_mix"
    if v["select_us"] + v["iwait_us"] + v["attn_us"] > v["mix_us"] + 2:
        return "index_join_attention_gt_mix"
    parts = sum(v[k + "_us"] for k in ("read", "mix", "bridge", "ffn", "tail"))
    if not v["route"]:
        return "main_span" if abs(parts - v["block_us"]) > 3 else None
    if sum(v[k + "_us"] for k in ("router", "latent", "up", "down")) > v["side_us"] + 3:
        return "experts_gt_side"
    if v["wait_us"] > v["fork_us"] + 1:
        return "wait_gt_fork"
    if parts + v["wait_us"] > v["block_us"] + 4:
        return "main_wait_gt_block"
    # HC -> Mixed -> FFN -> Join -> Joined are consecutive on stream_.
    # HIP returns float milliseconds. Allow extra quantization for long blocks.
    span = v["mix_us"] + v["bridge_us"] + v["ffn_us"] + v["wait_us"]
    slack = v["block_us"] // (1 << 21)
    if abs(span - v["fork_us"]) > 3 + slack:
        return "fork_span"
    if v["read_us"] + v["fork_us"] + v["tail_us"] > v["block_us"] + 2 + slack:
        return "read_fork_tail_gt_block"
    return None


def parse(line: str) -> dict | None:
    """Strict standalone reader, including all temporal cross-checks."""
    v = _decode(line)
    if v and v["valid"]:
        require(_timing_reason(v) is None, "timing")
    return v


def observe(stats, line):
    """Only structurally complete GPU events may account for a step."""
    try:
        v = _decode(line)
        require(v is not None, "schema")
        require(stats.setdefault("mx", v["mx"]) == v["mx"], "mx_mode")
    except MarkerError as exc:
        _sum(stats.setdefault("gpu_rejected", {}), **{str(exc): 1})
        raise
    stats["used"] = stats.get("used", 0) | v["used"]
    add(stats.setdefault("gpu", {}), v)
    return v["rows"], v["trunk_us"], v["head_us"]


def _sum(dest, **amounts):
    for k, value in amounts.items():
        dest[k] = dest.get(k, 0) + value


def _bucket(result, name, key, v, times):
    bucket = result.setdefault(name, {}).setdefault(key, {})
    _sum(bucket, n=1)
    for token in times.split():
        field = token + "_us"
        if v[field] >= 0:
            _sum(bucket, **{field: v[field]})


def add(result: dict, v: dict):
    """Separate aggregates per run. Never retain positions or individual events."""
    reason = _timing_reason(v)
    _sum(result, events=1, valid=int(reason is None), invalid=int(reason is not None))
    if reason:
        _sum(result, timing_rejected=v["valid"], native_invalid=1-v["valid"])
        _sum(result.setdefault("reasons", {}), **{reason: 1})
        # The outer pair is independently reported in nano_step87. Keep
        # rejected sums separate, exclusively for coverage reconciliation.
        _bucket(result, "excluded_width", str(v["rows"]), v, "trunk head")
        path = f'{v["mixer"]}.{v["ffn"]}.side{v["route"]}.idx{v["idx"]}'
        _sum(result.setdefault("excluded_paths", {}), **{path: 1})
        return
    n, pos = v["rows"], v["pos"]
    context = ("dense" if pos+n <= 2048 else "lt16k" if pos < 16384 else
               "lt64k" if pos < 65536 else "lt128000" if pos < 128000 else "ge128000")
    shape = f"{context}.r{n}"
    _sum(result, trunk_us=v["trunk_us"], head_us=v["head_us"], embed_us=v["embed_us"])
    _bucket(result, "width", shape, v, "trunk head embed")
    _bucket(result, "blocks", str(v["block"]), v, "block")
    _bucket(result, "mx", f'{v["mx"]}.{v["used"]}', v, "")
    prior = f'p{v["prev"]}.k{v["keep"]}.replay{v["replay"]}.settled{v["settled"]}'
    _bucket(result, "transitions", f"{shape}.{prior}", v, "trunk head")
    _bucket(result, "main", f'{shape}.{v["mixer"]}.{v["ffn"]}.side{v["route"]}', v,
            "block read mix bridge ffn tail")
    if v["route"]:
        key = f'{shape}.{v["mixer"]}.hold{v["hold"]}.e2_{v["e2"]}.used{v["used"]}'
        _bucket(result, "experts", key, v, "block router latent up down side wait fork")
    if v["mixer"] == "mqa":
        key = f'{shape}.{v["dsa"]}.idx{v["idx"]}.splits{v["splits"]}'
        _bucket(result, "attention", key, v, "mix index iwait select attn")
    else:
        _bucket(result, "gdp", f'{shape}.{v["mixer"]}.{prior}', v, "mix")
