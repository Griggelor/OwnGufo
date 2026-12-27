"""Exact CPU bounds for 16K sampled prefill and in-place whole-block reuse.

Use --pass POS0 ROWS repeatedly for known engine passes, or --group POS0 END ROWS
for a single group. END is exclusive. No model, SDK or GPU is needed.
"""
import argparse
from collections import Counter

ARENA = 256 << 20
HEADER = 64 << 10
BLOCK = 512
SAMPLE = 16384
SPLITS = 16
LIMIT = 131072
FILTER_FROM = 49152


def require(ok, why):
    if not ok:
        raise ValueError(why)


def capacity(rows, total=ARENA):
    require(1 <= rows <= BLOCK and HEADER < total <= ARENA, "invalid arena")
    cap = (total - HEADER) // (rows * SPLITS * 8)
    stride = cap * SPLITS * 2  # floats
    require(stride >= SAMPLE and cap >= 512, "sample crosses candidate row")
    require(HEADER + rows * stride * 4 <= total, "arena overrun")
    return cap, stride


def windows(pos):
    # A full block must be a subset of a contiguous 4096-key sample window.
    end = pos // 16 * 16
    return tuple(range(8)) + tuple(range((end - 4096 + 511) // 512, end // 512))


def group(pos, end, rows, total=ARENA):
    require(FILTER_FROM <= pos < end <= LIMIT and end - pos == rows, "invalid group")
    cap, stride = capacity(rows, total)
    blocks = windows(pos)
    seeds = Counter(i % SPLITS for i in blocks)
    # Counts above cap remain meaningful. The device must drop excess stores.
    require(len(set(blocks)) == len(blocks) and (max(blocks) + 1) * BLOCK <= pos,
            "duplicate or future key")
    # Independent reference: materialize the sample in key-tile units.
    tiles = pos // 16
    sampled = [*range(256), *(256 + j * (tiles - 512) // 512 for j in range(512)),
               *range(tiles - 256, tiles)]
    require(len(set(sampled)) * 16 == SAMPLE and max(sampled) < tiles, "sample geometry")
    full = Counter(t // 32 for t in sampled)
    require(tuple(b for b, count in full.items() if count == 32) == blocks,
            "skipped block differs from actual sample")
    # Check every sampled key in the selected blocks, including the offset of
    # a shortened recent window. The other sampled keys are rescored normally.
    for b in blocks:
        offset = b * BLOCK if b < 8 else SAMPLE + b * BLOCK - 16 * tiles
        require(sampled[offset // 16:offset // 16 + 32] == list(range(32*b, 32*b+32)),
                "wrong sample offset")
    # Count logical query/key pairs, no padding, and executed WMMA tiles.
    # A wave scores two 16-key tiles even when the second tile is masked.
    logical = rows * (SAMPLE + pos) + rows * (rows + 1) // 2
    pairs = sum((SAMPLE + ((min(r + 32, end) + 31) // 32) * 32) * 32
                for r in range(pos, end, 32))
    saved = len(blocks) * BLOCK
    return dict(pos0=pos, end=end, rows=rows, cap=cap, ld_sample=stride,
                max_seeds=max(seeds.values()) * BLOCK, reused_per_row=saved,
                seed_overflow_possible=max(seeds.values()) * BLOCK > cap,
                logical=logical, saved=rows * saved, padded=pairs,
                padded_saved=((rows + 31) // 32) * 32 * saved)


def passes(plan):
    result = []
    previous = None
    for pos, rows in plan:
        require(0 <= pos and 1 <= rows <= 32768 and pos + rows <= LIMIT, "invalid pass")
        require(previous is None or pos == previous, "non-contiguous passes")
        previous = pos + rows
        # The gate is checked once at pass start, not again per 512-row group.
        if pos >= FILTER_FROM:
            for start in range(pos, previous, BLOCK):
                end = min(start + BLOCK, previous)
                result.append(group(start, end, end - start))
    return result


def selftest():
    require(HEADER // 4 - 128 >= 1024 + BLOCK * SPLITS, "overlapping flags")
    require(capacity(512) == (4095, 131040), "full group")
    require(capacity(464) == (4518, 144576), "130k tail")
    require(capacity(33, HEADER + 33*16*4095*8)[0] == 4095, "limited lab arena")
    require(capacity(1)[1] == 67092480, "single row")
    for rows in range(1, BLOCK + 1):
        cap, stride = capacity(rows)
        require(1024 <= cap and rows * stride <= (ARENA - HEADER) // 4,
                "insufficient split or arena")
        # A disjoint sample slab would reduce every split's capacity by 512.
        require(cap - (ARENA-HEADER-rows*SAMPLE*4)//(rows*128) == 512, "slab delta")
    # 16-way split index and 16-key rounding repeat after 8192 positions.
    for pos in range(FILTER_FROM, FILTER_FROM + 8192):
        blocks = windows(pos)
        require(len(blocks) == (16 if pos % 512 < 16 else 15), "alignment")
        require(max(Counter(b % 16 for b in blocks).values()) <= 2, "split alias")
    for pos in range(FILTER_FROM, FILTER_FROM + 8192, 16):
        group(pos, pos + 1, 1)
    require(group(65024, 65536, 512)["max_seeds"] == 1024, "overlapping splits")
    require(group(129967, 130000, 33)["reused_per_row"] == 7680, "ragged fixture")
    require(group(129536, 130000, 464)["reused_per_row"] == 8192, "aligned tail")
    require(group(65024, 65536, 512, HEADER + 512 * SAMPLE * 4)["seed_overflow_possible"],
            "small-buffer counterexample")
    require(group(129983, 130000, 17)["saved"] == 130560, "split wave")
    require(not passes([(49151, 512)]), "pass gate")
    require(group(49167, 49168, 1)["reused_per_row"] == 8192, "rounded recent end")
    require(group(49168, 49169, 1)["reused_per_row"] == 7680, "partial recent end")
    for fn, args in [(group, (65024, 65535, 512)), (group, (131072, 131073, 1)),
                     (capacity, (512, HEADER + 512 * SAMPLE * 4 - 1)),
                     (passes, ([(0, 4096), (4097, 1)],))]:
        try:
            fn(*args)
        except ValueError:
            continue
        raise AssertionError("invalid input accepted")


def report(name, groups):
    counts = Counter((x["rows"], x["reused_per_row"]) for x in groups)
    print(name, "groups/layer", len(groups), "rows,reuse:", dict(counts))
    print("  extra sample reads (bytes)", sum(x["rows"] for x in groups) * 8192 * 4)
    for k in ("logical", "padded"):
        base = sum(x[k] for x in groups)
        saved = sum(x["saved" if k == "logical" else "padded_saved"] for x in groups)
        if base:
            print(f"  {k} saved/base={saved}/{base} ({100*saved/base:.4f}%)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--pass", dest="plan", action="append", type=int, nargs=2)
    mode.add_argument("--group", nargs=3, type=int)
    parser.add_argument("--bytes", type=int, help="scratch including header for --group")
    args = parser.parse_args()
    if args.bytes is not None and not args.group:
        parser.error("--bytes requires --group")
    selftest()
    if args.group:
        print(group(*args.group, total=ARENA if args.bytes is None else args.bytes))
    elif args.plan:
        report("provided", passes(args.plan))
    else:
        for case in [(65024, 65536, 512), (129967, 130000, 33, HEADER + 33*16*4095*8),
                     (129536, 130000, 464), (129983, 130000, 17, HEADER + 17*16*4095*8)]:
            print(group(*case))
        for width in (4096, 32768):
            plan = [(p, min(width, 130000-p)) for p in range(0, 130000, width)]
            report(f"example width={width}", passes(plan))


if __name__ == "__main__":
    main()
