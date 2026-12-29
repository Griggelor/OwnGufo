"""Offline route decisions, bounded transfer and failed unregister at the Gufo merge."""
from pathlib import Path
import hashlib
import runpy
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]


def pinned(path, digest):
    text = path.read_text(encoding="utf-8")
    if hashlib.sha256(text.encode()).hexdigest() != digest:
        raise ValueError(f"{path.name} drift")
    return text


def basalt():
    parts = pinned(HERE/"basalt.inc", "85ac0d5f4e0b5bd728d5afb3468c439857e26767580c152718068b819202655f")
    _, limits, reserve, save, restore, water = parts.split("\n// ---\n")
    src = (HERE/"routes.cpp.in").read_text(encoding="utf-8")
    for key, fragment in zip(("LIMITS","RESERVE","SAVE","RESTORE","WATER"),
                              (limits,reserve,save,restore,water),strict=True):
        src = src.replace("@"+key+"@",fragment)
    return src


def gufo():
    alias = BASE/"lab88/alias"
    src = pinned(alias/"harness.cpp.in", "c239abdac00472541b1880f264d27771d5114bc6a70977dccc8bf00ae260f7a0")
    code = pinned(alias/"pr2690.inc", "2aec3c4fcc51905eb67452a5b86364b7850841cda1e0ccc111ad66e94db7d9c4")
    overlay = runpy.run_path(str(BASE/"native82/apply.py"))
    body = overlay["transform"]("src/runtime/hip/committed_backing.cpp",code)
    body = body.replace('#include "src/runtime/hip/strict_vram.hpp"', '')
    once = overlay["once"]
    src = src[:src.index("void exercise(")]
    src = once(src,"G82_FRAGMENT",body)
    src = once(src,"bool strict,", "struct ReleaseRegistered {};\nbool fail_unregister;\nbool strict,")
    src = once(src,"  registered = false;", "  if (fail_unregister) return 1;\n  registered = false;")
    src = once(src,"  assert(!registered && owned", "  if (registered) throw ReleaseRegistered{};\n  assert(!registered && owned")
    return src + r"""
int main() {
  std::size_t unused=0;
  assert(HeapFree(unused));
  strict=true;
  committed=physical=(8ull<<30)+n;
  for(bool fallback:{false,true}) {
    occupied=fallback?alias:nullptr;
    fail_unregister=false;
    // Control reaches both registered and alternative allocation.
    auto ok=CommitPages(n);
    assert(ok.data==(fallback?alternative:cpu));
    ReleasePages(ok,n);
    assert(!held && !registered && !ledger && !pinned && !owned);
    fail_unregister=true;
    calls=0;
    bool caught=false;
    try {
      auto r=CommitPages(n);
      ReleasePages(r,n);
    } catch (const ReleaseRegistered&) {
      caught=true; // intercept BEFORE the simulated page release
    }
    assert(caught && !calls && registered && owned && !pinned);
    assert(ledger==(fallback?0:n) && bool(held)==!fallback);
    // Test harness only. Resolve the outstanding simulated registration.
    fail_unregister=false;
    assert(hipHostUnregister(cpu)==0);
    if(held)gufo::platform::ReleaseHeldAddresses(alias);
    gufo::platform::ReleaseCommittedPages(cpu,n);
    if(ledger)gufo::mem::ReleasableMemory::Process().Remove(n);
    assert(!held && !registered && !ledger && !owned);
  }
  puts("Gufo 2690 + G82: 2 controls, 2 unsafe release attempts intercepted");
}
"""


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work:
        for generate in (basalt, gufo):
            exe = Path(work)/generate.__name__
            subprocess.run(["g++", "-std=c++20", "-Wall", "-Wextra", "-Werror",
                            "-O1", "-pthread", "-fsanitize=undefined",
                            "-fno-sanitize-recover=all", "-x", "c++", "-", "-o", exe],
                           input=generate(), text=True, timeout=60, check=True)
            subprocess.run([exe], timeout=20, check=True)
