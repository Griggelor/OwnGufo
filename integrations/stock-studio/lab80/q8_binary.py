"""Offline gfx1151 Nano full-tile Q8 comparison. No runtime or timing evidence.

python -B lab80/q8_binary.py engine79.zip engine80.zip epilogue.zip --sha256 G80_ZIP_SHA256
Exit 0 for exact code and resource matches, 1 for a measured difference,
2 for invalid or ambiguous inputs. Requires the dependencies of resources.py.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from zipfile import BadZipFile, ZipFile

import resources as r
from resources import get, part, require

G79 = "c643c88829dcf0c8ee9f5c31d919617a096974d2786c41bd4bad3c69cf87d6ef"
LAB = "e1b8429cabace69e6764aca27d6928e4d75ca06e554e27aee7b246ebb2c490c1"
PREFIX = "_ZN4gufo6models9nemochonk4hipk12_GLOBAL__N_116GemmQ8RegWKernelILi8ELi8ELi8ELb1E"
MODES = {"base": {"control": ""}, "split": {"add": "Li1E", "other": "Li0E"},
         "g80": {"control": "Lin1E", "add": "Li1E", "other": "Li0E"}}


def names(case):
    # Itanium template arguments XH, Conv=false, YH=false, optional Add.
    return {f"{PREFIX}Lb{xh}ELb0ELb0E{arg}EEvNS3_8GemmArgsE": f"{dtype}_{mode}"
            for xh, dtype in enumerate(("f32", "f16"))
            for mode, arg in MODES[case].items()}


def load(path, digest, *members):
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
        require(actual == digest.lower(), f"{path.name}: archive SHA-256 mismatch")
        stream.seek(0)
        with ZipFile(stream) as archive:
            return [r.read(archive, member) for member in members]


def cstring(table, start):
    end = table.find(b"\0", start, start + 4096)
    require(end >= start, "invalid ELF name")
    return table[start:end].decode("ascii")


def symbols(elf):
    """ELF64 little endian AMDGPU shared objects. st_value is a VA, not a file offset."""
    require(elf.startswith(b"\x7fELF\x02\x01") and get(elf, "HH", 16) == (3, 224),
            "expected AMDGPU ET_DYN")
    offset, = get(elf, "Q", 40)
    stride, count, string_index = get(elf, "HHH", 58)
    require(stride == 64 and 0 < string_index < count <= 4096, "section table")
    table = part(elf, offset, count * stride)
    headers = list(struct.iter_unpack("<IIQQQQIIQQ", table))

    def content(index):
        return part(elf, headers[index][4], headers[index][5])

    require(headers[string_index][1] == 3, "section strings")
    strings = content(string_index)
    indices = {}
    for i, header in enumerate(headers):
        name = cstring(strings, header[0])
        if name in (".dynsym", ".dynstr", ".text"):
            require(name not in indices, "duplicate " + name)
            indices[name] = i
    require(len(indices) == 3, "missing ELF section")
    dyn, strs, text = (indices[key] for key in (".dynsym", ".dynstr", ".text"))
    h = headers[dyn]
    require(h[1] == 11 and h[6] == strs and headers[strs][1] == 3 and h[9] == 24
            and 0 < h[5] <= 65536 * 24 and h[5] % 24 == 0, "invalid .dynsym")
    require(headers[text][1] == 1 and headers[text][2] & 4, "non-executable .text")
    strings, code = content(strs), content(text)
    found = {}
    for idx, info, _, section, va, size in struct.iter_unpack("<IBBHQQ", content(dyn)):
        name = cstring(strings, idx)
        if not name.startswith(PREFIX) or name.endswith(".kd"):
            continue
        require(name not in found, "duplicate Q8 function")
        require(info == 0x12 and section == text and size > 0 and (size | va) % 4 == 0,
                "invalid Q8 function")
        start = va - headers[text][3]
        data = part(code, start, size)
        found[name] = dict(text_offset=start, size=size, sha256=r.sha(data))
    end = 0
    for item in sorted(found.values(), key=lambda row: row["text_offset"]):
        require(item["text_offset"] >= end, "overlapping Q8 functions")
        end = item["text_offset"] + item["size"]
    return found


def inspect(data, case):
    expected = names(case)
    result = None
    for section in r.sections(data):
        for elf in r.bundles(section):
            if PREFIX.encode() not in elf:
                continue
            require(result is None, "duplicate Nano Q8 object")
            text_hash, metadata = r.kernels(elf)
            rows = [(k, v) for k, v in metadata if k.startswith(PREFIX)]
            code = symbols(elf)
            require(len(rows) == len(dict(rows)) and dict(rows).keys() == code.keys(),
                    "duplicate or inconsistent Q8 metadata")
            full = {k for k in code if k.startswith(("Lb0ELb0ELb0E", "Lb1ELb0ELb0E"), len(PREFIX))}
            require(full == expected.keys(), f"{case}: missing or unexpected Q8 kernel")
            values = dict(rows)
            result = dict(image_sha256=r.sha(data), text_sha256=text_hash,
                          kernels={label: dict(symbol=k, **code[k], resources=dict(zip(r.FIELDS, values[k])))
                                   for k, label in expected.items()})
    require(result is not None, "missing Nano Q8 object")
    return result


def compare(left, right):
    a, b = left["resources"], right["resources"]
    return dict(same_code=(left["sha256"], left["size"]) == (right["sha256"], right["size"]),
                same_resources=a == b,
                resource_delta={k: b[k] - a[k] for k in r.FIELDS if a[k] != b[k]})


def report(g79, base, split, g80):
    controls = g79["kernels"]
    checks = {key: compare(base["kernels"][key], row) for key, row in controls.items()}
    require(set(g80["kernels"]) == set(controls) | set(split["kernels"]), "comparison coverage")
    production = {}
    for key, row in g80["kernels"].items():
        original = controls[key[:3] + "_control"]
        ref = "base" if key in controls else "split"
        lab = base if key in controls else split
        production[key] = dict(lab_case=ref, vs_lab=compare(lab["kernels"][key], row),
                               vs_g79=compare(original, row))
    # Specialized kernels are expected to differ from the original dynamic epilogue.
    exact = list(checks.values()) + [v["vs_lab"] for v in production.values()]
    return dict(scope="gfx1151_static_symbol_bytes_and_compiler_metadata",
                all_reference_matches=all(v["same_code"] and v["same_resources"] for v in exact),
                g79_vs_base=checks, g80_comparison=production,
                images=dict(g79=g79, lab_base=base, lab_split=split, g80=g80))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("engine79", "engine80", "epilogue"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--sha256", required=True, help="published G80 archive SHA-256")
    args = parser.parse_args()
    try:
        base, split = load(args.epilogue, LAB, "base/prefill.obj", "split/prefill.obj")
        g79 = inspect(load(args.engine79, G79, "gufo.exe")[0], "base")
        g80 = inspect(load(args.engine80, args.sha256, "gufo.exe")[0], "g80")
        result = report(g79, inspect(base, "base"), inspect(split, "split"), g80)
    except (OSError, BadZipFile, ValueError, KeyError, TypeError, r.zstandard.ZstdError) as exc:
        parser.error(str(exc))
    result["archive_sha256"] = dict(g79=G79, g80=args.sha256.lower(), epilogue=LAB)
    print(json.dumps(result, indent=2, sort_keys=True))
    return int(not result["all_reference_matches"])


if __name__ == "__main__":
    raise SystemExit(main())
