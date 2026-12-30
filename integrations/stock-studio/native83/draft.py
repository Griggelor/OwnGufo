"""Two-stage Nano MTP on top of the original engine, after memory.py.

draft.patch adapts gufo-org/gufo #2704 at 9b20e2b6915db2b305389d35e0cc267d7c6b5812.
Copyright (c) 2026 gufo contributors, MIT, see repository LICENSE.
Apply exact LF-normalized hunks without offsets or fuzz, including on Windows.
"""
import hashlib
from pathlib import Path
import re
import sys

MODEL = Path("src/models/nemochonk_nano")
PINS = {
    "hip/nemochonk_mega_batch.hip": (
        "6e2768ef04d5b7fd54cb6e6403b55b1a906ca81c02d67db058fbd50e4177b456",
        "0f048e3f56a9415a8b86badcbf03837050783881ad6ddb588de437f3e188c0f9"),
    "hip/nemochonk_draft_head.hip": (
        "123feaad7353121da7d0248e7d5727d727e013d11594876c5a8b0e1833e2ecfc",
        "8f9a0db56d5e4ab81e5faf4a55d05e682086c3400e8e40a0da73104d413e4329"),
    "hip/nemochonk_draft_head.hpp": (
        "80f61971ec9a4afc70bf812a5d5bef60ceac7ea5f535f444ec0c039846fafd40",
        "05b41ee45fc61afb9713c9930913b3d17e50d091a8b6e83cc5ec58efd42be98f"),
    "hip/nemochonk_sign_keep.hpp": (
        "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        "2f673d1ff2650b1b6501b41d384ac18758779b961aef9a42946d07276d663003"),
    "nemochonk_engine.hpp": (
        "2cdf46ae3d4f6efeb4455dfd23f377b0fabf227174e647610cd9cd4fd58f1c49",
        "05a7fb56b55058499c088742e246fd44b9217f144e01e7531e0bf216695d5096"),
    "nemochonk_engine.cpp": (
        "6e07e58c50bde856a3b76d573ece094a07f45ef9d061f02fb9f9cc7f5e1a96c6",
        "d022e097ac11124412271f082c766a6b63dc67e1487268c688bd0aca03022556"),
}


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def apply(root):
    base = root / MODEL
    parts = Path(__file__).with_suffix(".patch").read_text(encoding="utf-8").split("--- a/")
    if len(parts) != len(PINS) + 1 or parts[0]:
        raise ValueError("invalid patch")
    prepared = {}
    for part in parts[1:]:
        name, rest = part.split("\n", 1)
        before, after = PINS[name]
        path = base / name
        source = path.read_text(encoding="utf-8") if path.exists() else ""
        if digest(source) != before or (not source and path.exists()):
            raise ValueError("G83 draft input drift " + name)
        lines = source.splitlines(keepends=True)
        result = []
        cursor = 0
        for line in rest.splitlines(keepends=True)[1:]:
            if line.startswith("@@"):
                at = re.match(r"@@ -(\d+)(?:,(\d+))? ", line)
                start = int(at[1]) - int(at[2] != "0")
                if start < cursor:
                    raise ValueError("overlapping edits")
                result.extend(lines[cursor:start])
                cursor = start
                continue
            if line[0] in " -":
                if lines[cursor] != line[1:]:
                    raise ValueError("context mismatch")
                cursor += 1
            if line[0] in " +":
                result.append(line[1:])
        result.extend(lines[cursor:])
        updated = "".join(result)
        if digest(updated) != after:
            raise ValueError("G83 draft output drift " + name)
        prepared[path] = updated
    if len(prepared) != len(PINS):
        raise ValueError("incomplete draft changes")
    for path, output in prepared.items():
        path.write_bytes(output.encode())
    print("G83 signed draft shortlist: 512 + 1024, single and batch")


if __name__ == "__main__":
    apply(Path(sys.argv[1]))
