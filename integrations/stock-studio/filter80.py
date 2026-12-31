"""Validate G80–G88 adjacent Nano pass and filter records for the 131k field profile.

Keep one pending pass and an interval for its request's possible cache prefix.
Never retain log lines, prompts, arbitrary fields or user-controlled identifiers.
"""
import re

LAYERS = 8  # Nano 95B trunk. MtpFollow stores KV only, without an index scan.
WIDTH = 512  # G80 field contexts are below the 393216 switch to 256.
FILTER_START = 49152
LIMIT = 131072
COUNTERS = ("groups", "submitted", "checks", "overflows", "rejected")
RECOVERY = ("reads84", "selective84", "retained84")
PENDING = "_filter80_pending"
PREFIX = "_filter80_prefix"


def _number(fields, name):
    raw = fields.get(name)
    if not isinstance(raw, str) or not re.fullmatch(r"0|[1-9][0-9]{0,8}", raw):
        raise ValueError
    return int(raw)


def _recovery(v, current, overflow, fallback, filtered, passes):
    if not current:
        if any(k in v for k in RECOVERY):
            raise ValueError
        return 0, 0, 0
    reads, partial, retained = (_uint(v, k) for k in RECOVERY)
    if (not partial <= reads <= min(overflow, 4 * passes)
            or not partial <= retained <= partial * (WIDTH - 1)
            or retained > filtered or fallback < overflow
            or fallback + retained > WIDTH * overflow):
        raise ValueError
    return reads, partial, retained


def _read_mixes(chunks, full, tails, reads):
    """Yield full and short groups among the first eligible overflows."""
    if not tails:
        yield reads, 0
        return
    for short in range(max(0, reads-full), min(reads, tails)+1):
        large = reads - short
        # Earliest prefix containing enough full groups AND enough tails.
        # Every layer ends with a tail. Both remaining counts must fit
        # strictly after the prefix or this mix cannot occur.
        until_full = large + (large-1)//(chunks-1) if large else 0
        cut = max(until_full, short * chunks)
        past_tails = cut // chunks
        if (tails-short <= LAYERS-past_tails
                and full-large <= LAYERS*(chunks-1) - (cut-past_tails)):
            yield large, short


def _bounds(pass_data, v):
    """Return possible start positions for this pass, or reject inconsistent work."""
    rows, dense, filtered, fallback, identity = pass_data
    groups, sent, checks, overflow, rejected = (v[k] for k in COUNTERS)
    enabled = v["enabled"]
    reads, partial, retained = _recovery(v, "reads84" in v, overflow, fallback,
                                         filtered, 1)
    # G80 IndexerTopKFiltered has 256 MiB scratch and 128 flag slots.
    # Up to 131072 positions, 512 rows need at most 16384 samples each
    # and at most 64 slots per layer. Capacity always fits. Launch errors
    # abort the pass, only device overflows may fall back to dense.
    if (enabled > 1 or rejected or groups != sent or overflow > sent
            or checks != (LAYERS if enabled and groups else sent)):
        raise ValueError
    if not groups:
        if filtered or fallback or identity % LAYERS:
            raise ValueError
        if not dense and not identity:
            return 0, 2048 - rows
        skip = identity // LAYERS
        if dense != rows * LAYERS or skip >= rows or skip > 2048:
            raise ValueError
        return (2048 - skip, 2048 - skip) if skip else (2048, FILTER_START - 1)

    chunks = (rows + WIDTH - 1) // WIDTH
    if (groups != chunks * LAYERS or dense != fallback or identity
            or filtered + fallback != rows * LAYERS):
        raise ValueError
    # Every layer has chunks-1 full groups and one terminal group, whose
    # length may equal WIDTH. All fallback rows must be partitionable that way.
    gap = chunks * WIDTH - rows
    deficit = overflow * WIDTH - fallback - retained
    tails = 0
    if gap:
        tails, remainder = divmod(deficit, gap)
        if (remainder or not 0 <= tails <= LAYERS
                or not 0 <= overflow - tails <= LAYERS * (chunks-1)):
            raise ValueError
    elif deficit:
        raise ValueError
    if "reads84" in v:
        # Only the last group can have fewer than WIDTH rows. A one-row
        # tail cannot be split. Selective replays retain at least half.
        full, tail_size = overflow - tails, WIDTH - gap
        eligible = full + (tails if tail_size > 1 else 0)
        if reads != min(4, eligible):
            raise ValueError
        # At most four groups are selective. Check exact mixtures because
        # e.g. one split of size two or 512 cannot retain ten rows.
        for wide, narrow in _read_mixes(chunks, full, eligible-full, reads):
            for short in range(max(0, partial-wide), min(partial, narrow)+1):
                large = partial - short
                minimum = large * (WIDTH // 2) + short * ((tail_size + 1) // 2)
                maximum = large * (WIDTH - 1) + short * (tail_size - 1)
                if minimum <= retained <= maximum:
                    return FILTER_START, LIMIT - rows
        raise ValueError
    return FILTER_START, LIMIT - rows


def record(event, f, chat, counts, failed):
    """Call on every native event inside the active G80–G88 request."""
    pending = chat.pop(PENDING, None)
    if pending is not None and event != "nano_filter80":
        failed.add("filter80_order")
    try:
        if event == "nano_prefill":
            values = tuple(_number(f, k) for k in
                           ("rows", "dense_rows", "filtered_rows", "fallback_rows", "identity_rows"))
            if f.get("stage") != "submitted" or not 1 <= values[0] <= 32768:
                raise ValueError
            chat[PENDING] = values
            return
        if event != "nano_filter80":
            return
        if pending is None:
            failed.add("filter80_order")
            return
        rows = _number(f, "rows")
        if f.get("stage") != "checked" or rows != pending[0]:
            raise ValueError
        v = {k: _number(f, k) for k in ("enabled", *COUNTERS)}
        if counts.get("generation") in (84, 85, 86, 87, 88):
            v.update({k: _number(f, k) for k in RECOVERY})
        elif any(k in f for k in RECOVERY):
            raise ValueError
        lo, hi = _bounds(pending, v)
        offset, low, high = chat.get(PREFIX, (0, 0, LIMIT))
        low, high = max(low, lo-offset), min(high, hi-offset, LIMIT-offset-rows)
        if low > high:
            raise ValueError
        mode = v.pop("enabled")
        if any(scope.get("filter80", {}).get("enabled", mode) != mode for scope in (counts, chat)):
            raise ValueError
        v.update(saved_checks=v["submitted"]-v["checks"], passes=1)
        chat[PREFIX] = (offset+rows, low, high)
        for scope in (counts, chat):
            bucket = scope.setdefault("filter80", dict(enabled=mode))
            for key, value in v.items():
                bucket[key] = bucket.get(key, 0) + value
    except ValueError:
        failed.add("filter80_marker")


def finish(chat, row, failed):
    """Close each request, including controlled disconnections."""
    if chat.pop(PENDING, None) is not None:
        failed.add("filter80_missing")
    rows, low, high = chat.pop(PREFIX, (0, 0, LIMIT))
    if "filter80" in chat:
        row["filter80"] = dict(chat["filter80"])
    if row.get("finish") != "cancelled":
        if rows != row.get("prefill_tokens", rows):
            failed.add("filter80_rows")
        if not low <= row.get("cached_tokens", low) <= high:
            failed.add("filter80_position")


def close(chats, failed):
    """A truncated log can end without a completion callback."""
    if any(PENDING in chat for chat in chats):
        failed.add("filter80_missing")


def _uint(obj, key):
    value = obj[key]
    if type(value) is not int or not 0 <= value < 2**64:
        raise ValueError
    return value


def _summary(scope, mode, current=False):
    """Bounds still provable after individual passes have been aggregated."""
    f, widths = scope["filter80"], scope["prefill_passes"]
    if _uint(f, "enabled") != mode or not isinstance(widths, dict) or not widths:
        raise ValueError
    stats = tuple(_uint(f, k) for k in (*COUNTERS, "saved_checks", "passes"))
    groups, sent, checks, overflow, rejected, saved, passes = stats
    if (not passes or groups % LAYERS or rejected or groups != sent or overflow > sent
            or checks + saved != sent or (not mode and saved)):
        raise ValueError

    # A pass beginning at/after 49152 contributes all its rows to the
    # filtered route, including any groups re-run densely. Infer an interval
    # for the number of such passes, since their order is no longer stored.
    by_width = {}
    low = high = 0
    for width, bucket in widths.items():
        minimum, maximum = {"narrow": (1, 5632), "wide": (5633, 32768)}[width]
        n, rows, filtered, fallback = (_uint(bucket, k) for k in
                                       ("passes", "rows", "filtered_rows", "fallback_rows"))
        work, remainder = divmod(filtered + fallback, LAYERS)
        if not n or remainder or work > rows or not n*minimum <= rows <= n*maximum:
            raise ValueError
        other = rows-work
        least = max((work+maximum-1)//maximum, n-other//minimum)
        most = min(work//minimum, n-(other+maximum-1)//maximum)
        if least > most:
            raise ValueError
        low += least
        high += most
        by_width[width] = (n, rows, filtered, fallback)

    n, rows, filtered, fallback = map(sum, zip(*by_width.values()))
    recovery = _recovery(f, current, overflow, fallback, filtered, passes)
    if current and passes == n == 1:
        bucket = next(iter(widths.values()))
        dense = _uint(bucket, "dense_rows") if "dense_rows" in bucket else fallback
        identity = _uint(bucket, "identity_rows") if "identity_rows" in bucket else 0
        if groups or "dense_rows" in bucket:
            _bounds((rows, dense, filtered, fallback, identity), f)
    filtered -= recovery[2]
    fallback += recovery[2]
    if (n != passes or not overflow <= fallback <= WIDTH*overflow
            or not groups-overflow <= filtered <= WIDTH*(groups-overflow)):
        raise ValueError
    # All eight layers submit every group, one check per layer in grouped mode.
    if mode:
        active, remainder = divmod(checks, LAYERS)
        if remainder or not low <= active <= high or sent > checks * (32768//WIDTH):
            raise ValueError
        low = high = active
    if (low > high or groups < low*LAYERS
            or WIDTH*groups-filtered-fallback > high*LAYERS*(WIDTH-1)):
        raise ValueError
    return stats + recovery, by_width, rows, passes - high


def _position(row, buckets, rows, min_unfiltered_passes):
    """Bound the unfiltered prefix even though the pass order was discarded."""
    cached = _uint(row, "cached_tokens")
    if cached + rows > LIMIT:
        return False
    gap = max(0, FILTER_START - cached)
    routed = sum(filtered + fallback for _, _, filtered, fallback in buckets.values()) // LAYERS
    # The last pass starting before the threshold may cross it. Only
    # subsequent passes must use the filter, including dense retries.
    if gap:
        width = 32768 if "wide" in buckets else 5632
        return min_unfiltered_passes <= gap and min(rows, gap) <= rows - routed <= gap + width - 1
    if routed != rows:
        return False
    for key, (_, _, _, fallback) in buckets.items():
        bucket = row["prefill_passes"][key]
        if (("dense_rows" in bucket and _uint(bucket, "dense_rows") != fallback)
                or ("identity_rows" in bucket and _uint(bucket, "identity_rows"))):
            return False
    return True


def validate_run(run, mode):
    """Validate persisted G80–G88 filter evidence, without trusting the verdict."""
    try:
        if type(mode) is not int or mode not in (0, 1) or _uint(run, "generation") not in (80, 81, 82, 83, 84, 85, 86, 87, 88):
            return False
        current = run["generation"] in (84, 85, 86, 87, 88)
        requests = run["requests"]
        if not isinstance(requests, list) or not requests or _uint(run, "chats") != len(requests):
            return False
        reference, widths, _, _ = _summary(run, mode, current)
        sums, totals = (0,) * len(reference), {}
        for row in requests:
            cancelled = row.get("finish") == "cancelled"
            if "filter80" not in row:
                if row.get("prefill_passes") or _uint(row, "prefill_tokens") != 0:
                    return False
                continue
            stats, buckets, rows, minimum = _summary(row, mode, current)
            if rows > LIMIT or (not cancelled and (
                    _uint(row, "prefill_tokens") != rows or not _position(row, buckets, rows, minimum))):
                return False
            sums = tuple(a+b for a,b in zip(sums, stats))
            for key, values in buckets.items():
                previous = totals.get(key, (0,) * len(values))
                totals[key] = tuple(a+b for a,b in zip(previous, values))
        return sums == reference and totals == widths
    except (KeyError, TypeError, IndexError, AttributeError, ValueError, OverflowError):
        return False
