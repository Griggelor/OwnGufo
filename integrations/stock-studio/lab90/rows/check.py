"""Compile the actual n-gram reader, including workers, and use deterministic rows."""
import hashlib
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

if not __debug__ or len(sys.argv) not in (2, 3) or (len(sys.argv) == 3 and
        sys.argv[2] not in ("--stress", "--large", "--tsan")):
    raise SystemExit("use check.py R2 [--stress | --large | --tsan]")
mode = sys.argv[2] if len(sys.argv) == 3 else None
here = Path(__file__).resolve().parent
patch = runpy.run_path(str(here.parents[1] / "native82/rows3.py"))
path = Path(sys.argv[1]) / patch["SOURCE"]
src = path.read_text()
hdr = path.with_suffix(".hpp").read_text()
if (hashlib.sha256(src.encode()).hexdigest() != patch["PIN"] or
    hashlib.sha256(hdr.encode()).hexdigest() != "8a74316a5e287aaa58de240dc678f24aab1c89173e9313262c9def190c22568e"):
    raise ValueError("pinned n-gram source changed")


def run(directory, label, cpp, expected):
    prelude = hdr[hdr.index("#include <array>"):hdr.index('#include "src/families')]
    prelude += cpp[cpp.index("#include <algorithm>"):cpp.index("namespace gufo::models")]
    prelude = "\n".join(line for line in prelude.splitlines() if "<gufo/" not in line)
    # Omit only the unrelated hash, storage probe, default decoder and GGUF constructors.
    partial = (hdr[hdr.index("struct NgramTotals"):hdr.index("}  // namespace gufo::models")] +
               cpp[cpp.index("NgramTable::~"):cpp.index("std::unique_ptr<NgramTable> NgramTable::Open(")] +
               cpp[cpp.index("std::unique_ptr<NgramTable> NgramTable::OpenEncoded"):cpp.index("NgramPlacement Choose")] +
               cpp[cpp.index("std::uint64_t NgramTable::EncodedBytes"):cpp.index("NgramStorage NgramTable::Describe")] +
               cpp[cpp.index("bool NgramTable::ReadAllRows"):cpp.index("void NgramTable::DecodeRow")] +
               "void NgramTable::DecodeRow(const std::uint8_t* src, float* dst, std::uint32_t row) const { decode_(src,row,dst); }\n" +
               cpp[cpp.index("bool NgramTable::ReadCached"):cpp.index("}  // namespace gufo::models")])
    fixture = (here / "probe.cpp.in").read_text()
    if mode:
        fixture = fixture[:fixture.index("  for(int j=0;j<4096;")] + (here / "stress.inc").read_text()
        if mode == "--large":
            fixture = (fixture.replace("kWorkers=8", "kWorkers=128")
                       .replace("kCacheBytes=64*1024", "kCacheBytes=128*1024*1024")
                       .replace("slots=512", "slots=1048576")
                       .replace("50000,72", "10000000,72"))
    source = prelude + "\n" + fixture.replace("READER_CODE", partial)
    sanitizer = "thread" if mode == "--tsan" else "address,undefined"
    exe = directory/label
    subprocess.run(["g++","-x","c++","-std=c++20","-O1","-pthread","-Wall","-Wextra","-Werror",
                    "-fsanitize="+sanitizer,"-fno-sanitize-recover=all","-no-pie","-","-o",exe],
                   input=source, text=True, timeout=100, check=True)
    test = subprocess.run([exe], capture_output=True, timeout=45, text=True)
    if test.returncode or expected not in test.stdout or ("qwen_borrow82" in test.stderr) != (label=="R3"):
        raise AssertionError((label,test.returncode,test.stdout,test.stderr[-1000:]))
    print(label,test.stdout.strip())


with tempfile.TemporaryDirectory() as temp:
    if mode:
        workers = 128 if mode == "--large" else 8
        run(Path(temp), "R3", patch["transform"](src), f"workers={workers} ")
    else:
        run(Path(temp), "R2", src, "alternating=4096 overflow_accepted=1")
        run(Path(temp), "R3", patch["transform"](src), "alternating=2 overflow_accepted=0")
