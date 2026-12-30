"""Validate the complete stdout of the isolated Windows path qualification."""
import re

SOURCE = "e3774fe396cd16de54c84f1aa175d5c8e391c412"
EXE_SHA = "f82750b93353e02d6207492fd20ca169f976a1e729227aab85ca97ac0c8ba93c"
DEVICE = re.compile(
    rb"GATHER checked=1 wall_us=([1-9][0-9]{0,8})\r?\n"
    rb"STAGE checked=1 wall_us=([1-9][0-9]{0,8})\r?\n"
    rb"REGISTER bytes=2097152 result=(same|held|denied_register|denied_address)\r?\n"
    rb"END paths90 gfx1151 wave=32\r?\n"
)


def parse(data, host=False):
    if type(data) is not bytes or len(data) > 256:
        raise ValueError("invalid paths90 output")
    if host:
        if data not in (b"PATHS90 READY\n", b"PATHS90 READY\r\n"):
            raise ValueError("invalid paths90 host check")
        return {}
    match = DEVICE.fullmatch(data)
    if not match:
        raise ValueError("invalid paths90 transcript")
    gather, stage = int(match[1]), int(match[2])
    if gather + stage > 180_000_000:
        raise ValueError("invalid paths90 duration")
    registration = match[3].decode("ascii")
    return dict(arch="gfx1151", wave=32, gather_checked=True, stage_checked=True,
                gather_wall_us=gather, stage_wall_us=stage, registration=registration,
                requested_bytes=2 << 20, roundtrip_verified=registration in ("same", "held"))
