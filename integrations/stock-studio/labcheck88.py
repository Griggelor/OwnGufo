"""Check the closed transcript of the isolated device-row experiment."""
import re

SOURCE = "e15748f3bfdb070d1795fb8c80a10546d89c157c"
EXE_SHA = "af698ad5e09ce680567accbd42fb0831c8cfb0297954c2d3f8dd20c54ea070fc"
SIZE = 6 << 30
END = "PASS vram88 gfx1151 wave=32 d2d=1 host_payload=0"


def require(ok):
    if not ok:
        raise ValueError("invalid vram88 transcript")


def parse(data, host=False):
    require(type(data) is bytes and 0 < len(data) <= 2048)
    lines = data.decode("ascii").replace("\r\n", "\n").split("\n")
    if host:
        require(lines == ["VRAM88 READY", ""])
        return {}
    require(len(lines) == 10 and lines[-2:] == [END, ""])
    cases, totals, elapsed = [], {}, 0
    for start, family in ((0, "nano"), (4, "qwen")):
        previous = separate = 0
        for i, n in enumerate((61440, 123644, 130000), start):
            total = (10240*n + 1280*(n-1) if family == "nano"
                     else 20480*n + 2560*(n//4))
            delta = total - previous
            match = re.fullmatch(
                f"CASE family={family} n={n} delta={delta} rows={total} "
                r"capture_us=([1-9][0-9]{0,8}) restore_us=([1-9][0-9]{0,8})", lines[i])
            require(match)
            capture, restore = map(int, match.groups())
            elapsed += capture + restore
            require(elapsed <= 180_000_000)
            cases.append(dict(family=family, positions=n, delta_bytes=delta, row_bytes=total,
                              capture_us=capture, restore_us=restore))
            previous = total
            separate += total
        require(lines[start+3] == f"VERIFIED family={family} old=61440 branch=123644 epoch=43 mutations=1")
        # No assumption about copying done by the serving engine. This is
        # only the byte difference against three separate full-row copies.
        totals[family] = dict(append_capture_bytes=previous, three_full_copies_bytes=separate,
                              repeated_bytes=separate-previous)
    return dict(arch="gfx1151", wave=32, row_transport_only=True, residency_verified=False,
                device_to_device=True, host_payload_bytes=0, older_prefix=61440, branch_end=123644, mutations=2,
                cases=cases, linear_captures=totals)
