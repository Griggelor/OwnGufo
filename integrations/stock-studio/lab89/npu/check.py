"""Offline sizes and inventory, never opens a device or loads executable code."""
import hashlib
from pathlib import Path
import struct
import sys
import zipfile

M = 1 << 20


def inventory(path):
    # G82R2 native input. Never trust a later, mutable engine67.json here.
    with path.open("rb") as src:
        assert hashlib.file_digest(src, "sha256").hexdigest() == (
            "ee8d3dfcbd6df0374f7dbf50ca075003ef35e305f661fd64aba6d4b1aa2bd770")
        with zipfile.ZipFile(src) as z:
            names = z.namelist()
            assert len(set(names)) == len(names)
            manifest = z.read("npu/npu-artifacts.txt").decode("ascii").splitlines()
            assert len(manifest) == len(set(manifest))
            assert {"npu/" + name for name in manifest} == {
                name for name in names if name.startswith("npu/")
                and name != "npu/npu-artifacts.txt"}
            assert all(z.getinfo("npu/" + name).file_size for name in manifest)
            for service in ("q8gemm", "bfpgemm", "bfpgemm_s"):
                base = service.split("_")[0] + "/" + service
                assert base + ".xclbin" in manifest and base + "_dispatch.dll" in manifest
            exe = z.read("gufo.exe")
            assert exe[:2] == b"MZ"
            header, = struct.unpack_from("<I", exe, 60)
            assert exe[header:header+6] == b"PE\x00\x00\x64\x86"
            assert all(marker in exe for marker in (b"GUFO_NPU_DESIGNS", b"xrt_coreutil.dll"))
            assert not any(marker in exe for marker in (b"GUFO_TWO_BANK", b"GUFO_NPU_WHOLE"))
            assert not any(name.lower().endswith(("xrt_coreutil.dll",
                "final_4096xkx1024_128x64x128.xclbin", "final_4096x2048x1024_128x64x128.xclbin"))
                           for name in names)
            print("native files", len(names), "NPU manifest", len(manifest),
                  "designs", sum(name.endswith(".xclbin") for name in manifest))


def qwen(batch):
    # Fork NpuGemm::ABytes/BBytes/CBytes and device_model.cpp. Assumes every
    # documented Q8_0 projection is eligible, succeeds and stays resident.
    rows, k, n = 4096, 2048, 1024
    a, b, c = (x // 8 * 9 for x in (rows*k, k*n, rows*n))
    groups = min(4, max(1, batch // rows))
    whole = min(3, batch // 2 // rows)
    # Whole mode keeps the ordinary z projection too. No extra gate slices.
    return dict(projections=(30*12 + 10*9) * b, z=30*6*b, shared=40*2*b,
                buffers=2*groups*(2*a + 12*c), whole=2*whole*(a + 16*c),
                heartbeat=a + b + c)


def coverage(length, cuts=()):
    """Proposed conservative equal-bank pairs, never span a snapshot/image fence."""
    cursor = 0
    for limit in (*cuts, length):
        if not cursor <= limit <= length:
            raise ValueError("boundaries")
        while cursor < limit:
            available = limit - cursor
            span = min((available // 8192)*8192, 16384)
            if span:
                yield (cursor, cursor + span//2, cursor + span)
            else:
                span = available
                yield (cursor, None, limit)  # all remaining positions on the GPU
            cursor += span


def test():
    assert qwen(16384) == dict(projections=1061683200, z=424673280, shared=188743680,
        buffers=603979776, whole=339738624, heartbeat=16515072)
    assert sum(qwen(8192).values()) == sum(qwen(16384).values()) - 450*M
    for batch in (8192, 16384):
        print("Qwen", batch, {key: value/M for key, value in qwen(batch).items()},
              "total MiB", sum(qwen(batch).values())/M)
    # Nano, independent of the Qwen shapes. Packed weights fit inside the arena.
    assert 32*16384*3072*9//8 == 1728*M < 1900*M
    assert 32*16384*3072*2 == 3072*M
    assert (136 + 256)*M + 4608*16384*2 == 536*M
    for name, k, n in (("Nano MQA", 3072, 4736), ("Qwen attention", 2048, 9216)):
        print(name, "Q8_0 bytes", k*n//32*34, "512 FP32 rows in+out", 512*(k+n)*4)
    for length in (*range(16386), 123644, 130000, 131072, 262112):
        for cuts in ((), (length//2,), (0, length//3, length//3, 2*length//3, length)):
            pos = gpu = 0
            for first, mid, stop in coverage(length, cuts):
                assert first == pos < stop <= length and not any(first < x < stop for x in cuts)
                if mid is None:
                    assert stop-first < 8192
                    gpu += stop-first
                else:
                    assert stop-mid == mid-first and mid-first in (4096, 8192)
                pos = stop
            assert pos == length
            assert gpu == sum((b-a) % 8192 for a, b in zip((0, *cuts), (*cuts, length)))
            if not cuts and length in (123644, 130000, 131072):
                print("single span", length, "paired", length-gpu, "GPU tail", gpu)
    for cuts in ((8, 7), (-1,), (11,)):
        try:
            list(coverage(10, cuts))
        except ValueError:
            continue
        raise AssertionError(cuts)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("python3 -I -B check.py engine.zip (without -O)")
    test()
    inventory(Path(sys.argv[1]))
