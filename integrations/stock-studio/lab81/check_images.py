"""Static G80/G81 comparison of gfx1151 images in gufo.exe, plus the optional operator lab.

python -I -B lab81/check_images.py engine80.zip engine81.zip [--lab gfx1151-prefill81.zip]
Uses lab80/resources.py and its dependencies. Validates the input pins before extraction.
Exit 1 reports a static difference. Review the JSON before interpreting it.
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lab80"))
import resources as r
import q8_binary
import q8_abi

G80 = "b7dc4cf94e9b48441c0f787065bb6eaf9fad1c27a8fa1e7cba4bec9c3fbd6eb4"
G80_EXE = "ee612231d5820c9e642ae509024ee3f42cf4af42e4426b93e633680cab0ec2e7"
LAB = "58d3f34feb5877ff57ebcf8843e0458cd39d243e7e6c1bb4038e7afb040fafa6"
LAB_EXE = "22ad8f40286f9ddad956cf1adc518e366db0ea8fe400d2ee05521df1d7f6f87c"


def kernel_map(elf, rows):
    """Match executable ranges to each AMDHSA entry, retaining repeated names across units."""
    import struct
    offset, = r.get(elf, "Q", 40)
    stride, count, string_index = r.get(elf, "HHH", 58)
    r.require(stride == 64 and 0 < string_index < count <= 4096, "section table")
    headers = list(struct.iter_unpack("<IIQQQQIIQQ",r.part(elf, offset, count * stride)))

    def data(i):
        return r.part(elf, headers[i][4], headers[i][5])

    names = data(string_index)
    text, = [i for i,h in enumerate(headers) if q8_binary.cstring(names, h[0]) == ".text"]
    dynamic, = [i for i,h in enumerate(headers) if h[1]==11]
    r.require(headers[text][2] & 4 and headers[dynamic][9] == 24, "expected text and dynamic symbols")
    strings = data(headers[dynamic][6])
    code = data(text)
    result = {}
    wanted = {name for name,_ in rows}
    for idx, info, _, sec, addr, size in struct.iter_unpack("<IBBHQQ",data(dynamic)):
        if sec != text:
            continue
        name = q8_binary.cstring(strings,idx)
        if name in wanted:
            r.require(name not in result and info & 15 == 2 and size > 0, "invalid function")
            start = addr-headers[text][3]
            result[name] = (r.sha(r.part(code,start,size)),size,start,r.part(code,start,size),addr)
    r.require(result.keys() == wanted and len(rows)==len(result), "kernel symbol coverage")
    return result


def compare_units(before, after):
    """Compare by symbols and resource tuples, even when linker order changed."""
    import struct
    r.require(before.keys() == after.keys(), "unit coverage changed")
    result = []
    nano_units = 0
    equal_nano = True
    for signature in sorted(before):
        x, y = sorted(before[signature]), sorted(after[signature])
        r.require(len(x)==len(y), "unit multiplicity")
        nano = any("nemochonk" in k for k,_ in signature)
        if nano:
            nano_units += len(x)
            equal_nano &= x == y
        if x == y:
            continue
        r.require(len(x)==1, "ambiguous unit pairing")
        a, b = x[0], y[0]
        left, right = kernel_map(a,signature), kernel_map(b,signature)
        differing = []
        for name in sorted(left):
            s1,n1,o1,d1,va1 = left[name]
            s2,n2,o2,d2,va2 = right[name]
            if s1 == s2:
                continue
            # Evidence of an offset pattern only. This is not a disassembler.
            delta = va2-va1
            adjusted = False
            if n1==n2 and delta:
                values = [v[0]-u[0] for u,v in zip(struct.iter_unpack("<I",d1),struct.iter_unpack("<I",d2))
                          if u!=v]
                adjusted = bool(values) and all(v == -delta for v in values)
            differing.append(dict(symbol=name, before_bytes=n1, after_bytes=n2, va_shift=delta,
                                   only_opposite_dword_shift=adjusted))
        result.append(dict(kernels=len(signature), nano=nano, text_equal=r.kernels(a)[0]==r.kernels(b)[0],
                           changed_offset_count=sum(left[k][2]!=right[k][2] for k in left),
                           changed_symbol_count=len(differing), symbols=differing))
    return dict(nano_units=nano_units, same_nano_objects=equal_nano, changed_units=result)


def image(path, archive_sha, exe_sha):
    data, runtime = q8_binary.load(path, archive_sha, "gufo.exe", "amdhip64_7.dll")
    r.require(r.sha(data) == exe_sha, "native binary pin")
    text, metadata, units = [], [], {}
    for section in r.sections(data):
        for elf in r.bundles(section):
            fingerprint, records = r.kernels(elf)
            text.append(fingerprint)
            metadata.extend(records)
            units.setdefault(tuple(sorted(records)), []).append(elf)
    text.sort()
    metadata.sort()
    nano = [row for row in metadata if "nemochonk" in row[0]]
    r.require(nano, "Nano kernels missing")
    objects = sorted(r.sha(elf) for group in units.values() for elf in group)
    full = q8_binary.inspect(data, "g80")
    abi = q8_abi.inspect(path, archive_sha, "g80")
    r.require(len(full["kernels"]) == len(abi["kernels"]) == 6, "Q8 count")
    row = dict(archive_sha256=archive_sha, exe_sha256=exe_sha, hip_sha256=r.sha(runtime),
               objects=len(objects), kernels=len(metadata), nano_kernels=len(nano),
               text_set_sha256=r.sha("".join(text).encode()),
               object_set_sha256=r.sha("".join(objects).encode()),
               q8_object_sha256=abi["elf_sha256"])
    return row, (text, metadata, objects, full["kernels"], abi["kernels"], units)


def compare(a, b):
    results = {k:q8_binary.compare(a[3][k], b[3][k]) for k in sorted(a[3])}
    return dict(same_elf_objects=a[2] == b[2], same_code=a[0] == b[0],
                same_resources=a[1] == b[1], same_q8_abi=a[4] == b[4],
                q8_full_tiles=results, **compare_units(a[5],b[5]))


def lab_image(path):
    data, = q8_binary.load(path, LAB, "prefill81.exe")
    r.require(r.sha(data) == LAB_EXE, "lab executable pin")
    text, rows = r.extract(data)
    labels = ("IndexerScoreMmaFilterKernel", "IndexerScoreMmaSampleKernel",
              "TopKCandKernel", "TopKThresholdKernel")
    result = {}
    for symbol, counts in rows:
        names = [name for name in labels if name in symbol]
        r.require(len(names)==1 and names[0] not in result, "unexpected or repeated operator")
        result[names[0]] = dict(zip(r.FIELDS, counts))
    r.require(len(text)==1 and len(rows)==len(labels), "operator coverage")
    return dict(archive_sha256=LAB, exe_sha256=LAB_EXE, text_sha256=text[0], kernels=result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline",type=Path)
    parser.add_argument("current",type=Path)
    parser.add_argument("--lab",type=Path)
    args = parser.parse_args()
    pin = json.loads((ROOT / "engine67.json").read_text(encoding="utf-8"))
    r.require(pin["generation"]==81 and pin["exe_sha256"] != G80_EXE, "expected G81")
    base, a = image(args.baseline, G80, G80_EXE)
    current, b = image(args.current, pin["sha256"], pin["exe_sha256"])
    r.require(base["hip_sha256"] == current["hip_sha256"] == pin["hip_sha256"], "production HIP pin")
    findings = compare(a,b)
    result = dict(scope="static_gfx1151_in_gufo_exe", g80=base, g81=current, comparison=findings)
    if args.lab:
        result.update(isolated_prefill_lab=lab_image(args.lab))
    print(json.dumps(result, indent=2, sort_keys=True))
    return int(not (findings["same_code"] and findings["same_resources"] and findings["same_q8_abi"]
                    and all(x["same_code"] and x["same_resources"] for x in findings["q8_full_tiles"].values())))


if __name__ == "__main__":
    sys.exit(main())
