"""Qwen-Quellrechnung für kalte RGB-Raster. Keine Allokation und keine GPU."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Rows:
    images: int
    patches: int
    padded: int
    part: int
    qkv: int
    wide: int
    scratch: int


def tile(n):
    return (n + 63) // 64 * 64


def plan(images):
    # The first image always fits a fresh group, even above kBatchPatches.
    group = []
    patches = 0
    for w, h in images:
        if not (type(w) is type(h) is int and min(w, h) > 0 and
                w % 32 == h % 32 == 0 and w*h <= 16777216):
            raise ValueError("RGB32 grid")
        count = (w//16)*(h//16)
        if group and patches + count > 8192:
            yield scratch(group)
            group, patches = [], 0
        group.append((count, max(w, h)//16))
        patches += count
    if group:
        yield scratch(group)


def scratch(group):
    patches = sum(n for n, _ in group)
    total = sum(tile(n) for n, _ in group)
    longest = max(side for _, side in group)
    merged = tile(total//4)
    parts = max(1, (total + 1024)//2048)
    part = tile((total + parts - 1)//parts)
    qkv = 3*16*(total*80*2)
    wide = max(qkv, part*tile(4304)*2, merged*4608*2)
    sizes = [patches*16*16*3, total*4, longest*72*4,
             total*1152*4, max(total, merged*4)*1152*2, wide]
    # The allocator adds a guard page after each rounded slice.
    size = sum(((n + 4095)//4096 + 1)*4096 for n in sizes)
    return Rows(len(group), patches, total, part, qkv, wide, size)


if __name__ == "__main__":
    def check(ok):
        if not ok:
            raise AssertionError("Qwen geometry")
    single, = plan([(1024, 1024)])
    six = list(plan([(1024, 1024)]*6))
    check(len(six) == 3 and all(row == six[0] for row in six))
    check(six[0].images == 2 and six[0].qkv == 60 << 20 and single.qkv == 30 << 20)
    big, = plan([(4096, 4096)])
    check(big.patches == 65536 and big.part == 2048 and big.wide == big.qkv == 480 << 20)
    check(list(plan([(32, 32)]*2))[0].padded == 128)
    # 8,188 = 4,096 + 4,092. One more four-patch image still fits.
    edge = [(1024, 1024), (1056, 992)]
    for extra, expected in ((0, [8188]), (1, [8192]), (2, [8192, 4])):
        check([r.patches for r in plan(edge + [(32, 32)]*extra)] == expected)
    for row in (single, six[0], big):
        print(row)
