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


def require(ok):
    if not ok:
        raise ValueError("invalid nano_gpu88 event")


def parse(line: str) -> dict | None:
    marker = re.search(r"(?<!\S)event=nano_gpu88(?=\s|$)", line)
    if not marker:
        return None
    prefix = line[:marker.start()]
    require("event=" not in prefix and "\n" not in prefix and "\r" not in prefix)
    record = ROW.fullmatch(line[marker.start():].removesuffix("\n").removesuffix("\r"))
    require(record is not None)
    v = {k: val if k in LABELS else int(val) for k, val in zip(FIELDS, record.groups())}
    rows, prev, keep = v["rows"], v["prev"], v["keep"]
    require(1 <= rows <= 8 and 0 <= keep <= prev <= 8 and bool(prev) == bool(keep))
    require(0 <= v["pos"] <= 2147483647 - rows and 0 <= v["block"] < 256)
    require(0 <= v["replay"] <= 8 and 0 <= v["settled"] <= 8)
    require(not (v["replay"] and v["settled"]))
    if prev:
        require(v["replay"] + v["settled"] == (keep if prev > 1 else 0))
    else:
        require(not v["settled"])  # Untraced producers may supply a replay.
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

    def timings(keys, expected):
        for key in keys.split():
            value = v[key + "_us"]
            require(-1 <= value <= 1000000000)
            if not expected:
                require(value == -1)
            elif v["valid"]:
                require(value >= 0)

    timings("trunk head embed block read mix bridge ffn tail", True)
    timings("router latent up down wait fork side", route)
    timings("index iwait select", v["idx"])
    timings("attn", mqa)
    if v["valid"]:
        require(v["embed_us"] + v["block_us"] <= v["trunk_us"] + 2)
        require(v["side_us"] <= v["fork_us"] + 1 <= v["block_us"] + 2)
        require(v["index_us"] <= v["mix_us"] + 1)
        require(v["attn_us"] <= v["mix_us"] + 1)
        require(v["select_us"] + v["iwait_us"] + v["attn_us"] <= v["mix_us"] + 2)
        parts = sum(v[k + "_us"] for k in ("read", "mix", "bridge", "ffn", "tail"))
        if route:
            parts += v["wait_us"]
            require(sum(v[k + "_us"] for k in ("router", "latent", "up", "down")) <=
                    v["side_us"] + 3)
            require(v["wait_us"] <= v["fork_us"] + 1)
            require(parts <= v["block_us"] + 4)
            # HC -> Mixed -> FFN -> Join -> Joined are consecutive on
            # stream_, including held single-row experts. Joined -> Exit
            # can still do latent_up. Do not add side-stream durations.
            span = v["mix_us"] + v["bridge_us"] + v["ffn_us"] + v["wait_us"]
            # HIP returns float milliseconds. Allow extra quantization
            # for a block lasting several seconds.
            slack = v["block_us"] // (1 << 21)
            require(abs(span - v["fork_us"]) <= 3 + slack)
            require(v["read_us"] + v["fork_us"] + v["tail_us"] <= v["block_us"] + 2 + slack)
        else:
            require(abs(parts - v["block_us"]) <= 3)
    return v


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
    _sum(result, events=1, valid=v["valid"], invalid=1-v["valid"])
    if not v["valid"]:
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
