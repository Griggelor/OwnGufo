"""Read verified OwnGufo Windows PE/COFF inputs without loading any runtime.

Usage: python lab80/resources.py ENGINE79.zip ENGINE80.zip [--lab LAB.zip]
Check the ZIP digests against the intended Actions artifacts first. Requires
msgpack and zstandard, exclusively for this offline development check.
"""
import argparse
from collections import Counter
import hashlib
import json
import re
from pathlib import Path
import struct
from zipfile import ZipFile

import msgpack
import zstandard

FIELDS = ("vgpr_count", "sgpr_count", "wavefront_size", "private_segment_fixed_size",
          "vgpr_spill_count", "sgpr_spill_count", "group_segment_fixed_size")
TARGET = "amdgcn-amd-amdhsa--gfx1151"
PREFIX = b"__CLANG_OFFLOAD_BUNDLE__"
LIMIT = 128 << 20


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def part(data, offset, length):
    require(0 <= offset <= len(data) and 0 <= length <= len(data)-offset, "truncated input")
    return data[offset:offset+length]


def get(data, fmt, offset):
    fmt = "<" + fmt
    return struct.unpack(fmt, part(data, offset, struct.calcsize(fmt)))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def sections(data):
    """The executable has a DOS stub, ordinary x64 COFF .obj files have none."""
    base = 0
    if data.startswith(b"MZ"):
        base, = get(data, "I", 60)
        require(part(data, base, 4) == b"PE\0\0", "PE signature")
        base += 4
    machine, count, _, symbols, nsyms, optional, _ = get(data, "HHIIIHH", base)
    require(machine == 0x8664 and 0 < count <= 65535, "AMD64 COFF")
    for i in range(count):
        name, virtual, _, size, ptr = get(data, "8sIIII", base+20+optional+40*i)
        name = name.rstrip(b"\0")
        if name.startswith(b"/") and name[1:].isdigit():
            start = symbols+nsyms*18+int(name[1:])
            name = data[start:start+128].partition(b"\0")[0]
        if name.startswith(b".hip_fat"):
            yield part(data, ptr, virtual if optional else size)


def bundles(data):
    start = 0
    while start < len(data):
        if not data[start]:
            start += 1
            continue
        magic, version, method, size, raw = get(data, "4sHHQQ", start)
        require((magic,version,method) == (b"CCOB",3,1) and 32 < size <= LIMIT and 0 < raw <= LIMIT,
                "expected version 3 Zstandard CCOB")
        compressed = part(data, start+32, size-32)
        require(zstandard.frame_content_size(compressed) == raw, "Zstandard size")
        decoded = zstandard.ZstdDecompressor().decompress(compressed, max_output_size=raw,
                                                        allow_extra_data=False)
        require(len(decoded) == raw and decoded.startswith(PREFIX), "offload bundle")
        count, = get(decoded, "Q", len(PREFIX))
        require(count == 2, "expected host and gfx1151")
        cursor = len(PREFIX)+8
        device = None
        for _ in range(count):
            off, length, namesize = get(decoded, "QQQ", cursor)
            name = part(decoded, cursor+24, namesize)
            cursor += 24+namesize
            if name == ("hip-"+TARGET).encode():
                require(device is None, "duplicate GPU")
                device = part(decoded, off, length)
            else:
                require(name.startswith(b"host-") and not length, "unexpected target")
        require(device is not None, "gfx1151 missing")
        yield device
        start += size


def kernels(elf):
    require(elf.startswith(b"\x7fELF\x02\x01") and get(elf,"H",18) == (224,), "AMDGPU ELF64")
    shoff, = get(elf, "Q", 40)
    stride, count, names = get(elf, "HHH", 58)
    require(stride == 64 and 0 < names < count and shoff+stride*count <= len(elf), "ELF table")
    def section(i):
        addr, size = get(elf,"QQ",shoff+i*stride+24)
        return part(elf,addr,size)
    strings = section(names)
    text = metadata = None
    for i in range(count):
        idx, typ = get(elf, "II", shoff+i*stride)
        if strings[idx:idx+6] == b".text\x00":
            require(text is None, "duplicate .text")
            text = sha(section(i))
        if typ != 7:
            continue
        notes = section(i)
        ix = 0
        while ix < len(notes):
            n, m, tag = get(notes, "III", ix)
            ix += 12
            key = part(notes, ix, n)
            ix += (n+3) & ~3
            value = part(notes, ix, m)
            ix += (m+3) & ~3
            if key.rstrip(b"\0") == b"AMDGPU" and tag == 32:
                require(metadata is None, "duplicate metadata")
                metadata = msgpack.unpackb(value)
        require(ix == len(notes), "note padding")
    require(text and metadata and metadata["amdhsa.target"] in (TARGET, "amdgcn-amd-amdhsa-unknown-gfx1151"), "target or .text")
    rows = []
    for row in metadata["amdhsa.kernels"]:
        values = tuple(row["."+name] for name in FIELDS)
        require(all(type(x) is int and x >= 0 for x in values), "kernel resources")
        rows.append((row[".name"],values))
    return text, rows


def extract(data):
    objects, rows = [], []
    for section in sections(data):
        for elf in bundles(section):
            fingerprint, records = kernels(elf)
            objects.append(fingerprint)
            rows.extend(records)
    require(objects and rows, "no code objects")
    return sorted(objects), sorted(rows)


def read(z, member):
    require(z.namelist().count(member) == 1 and z.getinfo(member).file_size <= LIMIT, "archive member")
    return z.read(member)


def image(path):
    with ZipFile(path) as z:
        data = read(z, "gufo.exe")
    objects, rows = extract(data)
    nano = [r for r in rows if "nemochonk" in r[0]]
    require(nano, "no Nano")
    summary = dict(exe_sha256=sha(data), objects=len(objects), kernels=len(rows), nano=len(nano),
                   text_set_sha256=sha("".join(objects).encode()),
                   nano_vgpr_spills=sum(v[4] > 0 for _,v in nano),
                   nano_sgpr_spills=sum(v[5] > 0 for _,v in nano),
                   nano_private_segments=sum(v[3] > 0 for _,v in nano),
                   focus=[r for r in nano if r[1][4] or "IndexerScore" in r[0]])
    return summary, objects, rows


def delta(a,b):
    # A multiset preserves identically named entries from separate objects.
    x,y = Counter(a),Counter(b)
    return dict(same=sum((x & y).values()), left=sum((x-y).values()), right=sum((y-x).values()))


def lab(path, release, code):
    results = {}
    with ZipFile(path) as z:
        for unit in ("kernels", "prefill", "mega_gdp", "mega_batch"):
            base = None
            for case in ("base","noslp","opt2"):
                texts, rows = extract(read(z, case+"/"+unit+".obj"))
                require(len(texts)==1 and len(dict(rows))==len(rows),"ambiguous lab input")
                current = dict(rows)
                if base is None:
                    base = current
                    results[unit] = dict(total=len(rows), common=delta(rows,release)["same"],
                                         baseline_in_exe=texts[0] in code)
                require(base.keys() == current.keys(), "different instantiations")
                changes = [(k,base[k],v) for k,v in current.items() if v != base[k]]
                results[unit][case] = dict(text=texts[0], differences=len(changes),
                    vgpr_spill_kernels=sum(v[4]>0 for _,v in rows),
                    vgpr_spill_sum=sum(v[4] for _,v in rows),
                    private_growth=sum(b[3]>a[3] for _,a,b in changes),
                    focus=[r for r in changes if case == "noslp" or r[1][4] or r[2][4] or "IndexerScore" in r[0]])
    return results


def epilogue(path, code):
    from epilogue import CASES
    results = {}
    pattern = re.compile(r"GemmQ8RegWKernelILi8ELi8ELi8ELb1ELb([01])ELb0ELb0E(?:Li([01])E)?E")
    with ZipFile(path) as z:
        for case in CASES:
            objects, rows = extract(read(z, case+"/prefill.obj"))
            require(len(objects)==1 and len(dict(rows))==len(rows),"ambiguous lab input")
            full = {}
            for k, v in rows:
                m = pattern.search(k)
                if m:
                    label = ("f16" if m[1]=="1" else "f32") + {"1":"_add","0":"_other",None:"_both"}[m[2]]
                    require(label not in full,"duplicate epilogue")
                    full[label] = v
            require(len(full) == (4 if case.startswith("split") else 2), "missing epilogue")
            results[case] = dict(text=objects[0], found_in_exe=objects[0] in code,
                                 total=len(rows), with_vgpr_spills=sum(v[4]>0 for _,v in rows), full=full)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before",type=Path)
    parser.add_argument("after",type=Path)
    parser.add_argument("--lab",type=Path)
    parser.add_argument("--epilogue",type=Path)
    args = parser.parse_args()
    before, a, r = image(args.before)
    after, b, s = image(args.after)
    report = dict(fields=FIELDS,before=before,after=after,code_objects=delta(a,b),metadata=delta(r,s))
    if args.lab:
        report["lab"] = lab(args.lab, s, b)
    if args.epilogue:
        report["epilogue"] = epilogue(args.epilogue,b)
    print(json.dumps(report,indent=2))


if __name__ == "__main__":
    main()
