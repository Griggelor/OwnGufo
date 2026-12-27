"""Differential test for the short existence check and full G81 dictionary."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import lookup73_test as ref

sys.path.insert(0, str(ref.ROOT))
from native81 import apply

def exercise(clean, sanitize, bench):
    unit = apply.BASE + "nemochonk_speculative.cpp"
    raw = (clean / unit).read_text(encoding="utf-8")
    src = apply.transform(unit, raw)
    constants = src[src.index("constexpr std::size_t kLookupMinMatch"):src.index("struct Match81")]
    old = (ref.ROOT / "native73/lookup.inc").read_text()
    assert apply.lookup() in src
    check = ref.MAIN[:ref.MAIN.index("  if(argc==1)")]
    check = check.replace("    assert(expected == got);", """    assert(expected == got);
    if (d == 3 && l == 7) {
      auto probe = Find81<kLookupMinMatch>(history, pending, d);
      assert((probe.length != 0) == !expected.empty());
      assert(probe.length == 0 || probe.length == 8);
    }""")
    # Retain the old harness's histories. Compare booleans for both
    # algorithms through an indirect call to prevent loop hoisting.
    check += ref.MAIN[ref.MAIN.index("  if(argc==1)"):]
    check = check.replace("return LookupDrafts(h,t,d,l);", """(void)l;
    return Find81<kLookupMinMatch>(h,t,d).length != 0;
  };
  auto previous=+[](History h,sampling::TokenId t,std::size_t d,std::size_t l){
    return !baseline::LookupDrafts(h,t,d,l).empty();""")
    check = check.replace("regular:baseline::LookupDrafts","regular:previous")
    check = check.replace("baseline::LookupDrafts:regular","previous:regular")
    check = check.replace("total+=fn(h,token,3,7).size()", "total+=fn(h,token,3,7)")
    check = check.replace("300*expected.size()", "300u*(!expected.empty())")
    check = check.replace("G72 ", "G80 ").replace("G73 ", "G81 ")
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "probe"
        for scalar in (False, True):
            hdr = ref.HEADER + constants + "namespace baseline {\n" + old + "\n}\n"
            if scalar:
                hdr += "#undef __SSE2__\n#undef _M_X64\n"
            flags = (["-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie"]
                     if sanitize else ["-O3"])
            subprocess.run([os.environ.get("CXX","c++"), "-std=c++20", "-Wall", "-Wextra",
                            "-Werror", *flags, "-x", "c++", "-", "-o", str(exe)], text=True,
                           input=hdr + apply.lookup() + check, check=True, timeout=90)
            subprocess.run([exe, *(["bench"] if bench and not scalar else [])], check=True, timeout=90)

if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("clean", type=Path)
    cli.add_argument("--bench", action="store_true")
    cli.add_argument("--sanitize", action="store_true")
    args = cli.parse_args()
    exercise(args.clean, args.sanitize, args.bench)
