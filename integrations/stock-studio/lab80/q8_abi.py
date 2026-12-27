"""Offline Windows gfx1151 Nano Q8 kernarg gate (Python 3.11+, msgpack, zstandard).

python -B lab80/q8_abi.py engine80.zip --sha256 G80_ZIP_SHA256 [--g79 engine79.zip]
Validates the outer GemmArgs ABI, not member order, host marshalling or execution.
"""
import argparse
import json
from pathlib import Path
import struct
from zipfile import BadZipFile

import msgpack

import q8_binary as binary
import resources as r
from resources import get, part, require

# gufo-org/gufo 4da5cd873eee8af0baa9ff267770fa9ea1119518
# nemochonk_prefill.hip: GemmArgs, nemochonk_kernels.hpp: RowCaptures::kMax = 8.
# 64-bit addresses, 32-bit ints, explicit padding before pointers. native80/epilogue.py
# adds a template parameter only. Neither compiler metadata nor .kd exposes members.
GEMM_BYTES = struct.calcsize(
    "<4Q5i4x"       # wq, ws, we2, wtable, n, k, ldq, s_row, s_chunk
    "Qi4xQ3i4x"     # x, ldx, y, ldy, rows, ep
    "4Q3i4x"        # bucket, tiles, ntiles, claims, in_div, panel, xh
    "2Q4i8i"        # cw, cout, cch, cnorm, row0, ncap, cap_rows
)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate metadata key")
        result[key] = value
    return result


def metadata(notes):
    offset = 0
    while offset < len(notes):
        n, m, tag = get(notes, "III", offset)
        offset += 12
        key = part(notes, offset, n)
        offset += (n + 3) & ~3
        value = part(notes, offset, m)
        offset += (m + 3) & ~3
        if tag == 32 and key.rstrip(b"\0") == b"AMDGPU":
            yield msgpack.unpackb(value, object_pairs_hook=unique)
    require(offset == len(notes), "note padding")


def check_elf(elf, case):
    # Reuse target, .text, symbol and resource checks on the same bytes.
    _, rows = r.kernels(elf)
    code = binary.symbols(elf)
    expected = binary.names(case)
    names = [name for name, _ in rows if name.startswith(binary.PREFIX)]
    require(len(names) == len(code) and set(names) == code.keys(), "Q8 metadata coverage")
    full = {k for k in code if k.startswith(("Lb0ELb0ELb0E", "Lb1ELb0ELb0E"), len(binary.PREFIX))}
    require(full == expected.keys(), "unexpected full-tile Q8 kernels")
    start, = get(elf, "Q", 40)
    count, = get(elf, "H", 60)
    headers = list(struct.iter_unpack("<IIQQQQIIQQ", part(elf, start, 64 * count)))

    def content(h):
        return part(elf, h[4], h[5])

    note, = (m for h in headers if h[1] == 7 for m in metadata(content(h)))
    require(note["amdhsa.version"] == [1, 2], "unreviewed AMDHSA metadata version")
    records = {row[".name"]: row for row in note["amdhsa.kernels"]}
    dyn, = (h for h in headers if h[1] == 11)
    strings = content(headers[dyn[6]])
    descriptors = {}
    entries = {}
    for idx, info, _, sec, va, size in struct.iter_unpack("<IBBHQQ", content(dyn)):
        name = binary.cstring(strings, idx)
        if name in expected:
            entries[name] = va
        if not name.endswith(".kd") or name[:-3] not in expected:
            continue
        require(name not in descriptors and info == 0x11 and size == 64 and va % 64 == 0
                and 0 < sec < count, "invalid Q8 descriptor")
        h = headers[sec]
        require(h[1] == 1 and h[2] & 2 and not h[2] & 4, "invalid descriptor section")
        data = part(content(h), va - h[3], size)
        # AMDHSA kernel_descriptor_t: kernarg_size at +8, relative entry at +16.
        group, private, kernarg, relative = get(data, "III4xq", 0)
        descriptors[name] = (group, private, kernarg, va + relative)

    result = {}
    for name, label in expected.items():
        row = records[name]
        symbol = name + ".kd"
        require(row[".symbol"] == symbol and symbol in descriptors, label + ": descriptor binding")
        args = row[".args"]
        require(type(args) is list and len(args) == 1 and type(args[0]) is dict
                and type(args[0][".offset"]) is int and type(args[0][".size"]) is int
                and args[0] == {".value_kind": "by_value", ".offset": 0, ".size": GEMM_BYTES},
                f"{label}: expected one {GEMM_BYTES}-byte by_value argument at 0, got {args}")
        size, align = row[".kernarg_segment_size"], row[".kernarg_segment_align"]
        require(type(size) is int and type(align) is int and (size, align) == (GEMM_BYTES, 8),
                f"{label}: invalid kernarg size/alignment {size}/{align}")
        group, private, kd_size, entry = descriptors[symbol]
        require(kd_size == size, f"{label}: descriptor size {kd_size} != {size}")
        require(entry == entries[name], label + ": descriptor entry mismatch")
        require((group, private) == (row[".group_segment_fixed_size"], row[".private_segment_fixed_size"]),
                label + ": descriptor resource mismatch")
        result[label] = dict(descriptor_bytes=kd_size, entry_va=entry)
    return result


def inspect(path, digest, case):
    image, = binary.load(path, digest, "gufo.exe")
    objects = (elf for section in r.sections(image) for elf in r.bundles(section)
               if binary.PREFIX.encode() in elf)
    elf = next(objects, None)
    require(elf is not None and next(objects, None) is None, "expected one Nano Q8 object")
    return dict(archive_sha256=digest.lower(), exe_sha256=r.sha(image), elf_sha256=r.sha(elf),
                kernels=check_elf(elf, case))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine80", type=Path)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--g79", type=Path)
    args = parser.parse_args()
    try:
        result = dict(scope="gfx1151_static_outer_kernarg_and_descriptor",
                      argument=dict(kind="by_value", offset=0, size=GEMM_BYTES, alignment=8),
                      g80=inspect(args.engine80, args.sha256, "g80"))
        if args.g79:
            result["g79"] = inspect(args.g79, binary.G79, "base")
    except (OSError, BadZipFile, ValueError, KeyError, TypeError, IndexError,
            msgpack.UnpackException, r.zstandard.ZstdError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
