"""G89, on top of the verified G88 tree. Keep the existing event schema."""
from pathlib import Path
import hashlib
import json
import sys

NANO = "src/models/nemochonk_nano/"
RUNNER = NANO+"nemochonk_runner.cpp"
QWEN = "src/families/qwen/qwen4exp_engine/engine.cpp"
CACHE = "src/runtime/hip/component_cache_resources.cpp"
ENGINE = NANO+"nemochonk_engine.cpp"
SPEC = NANO+"nemochonk_speculative.hpp"
FILES = (RUNNER,QWEN,CACHE,ENGINE,SPEC)


def once(src, a, b):
    if src.count(a)!=1:
        raise ValueError("G89 input mismatch: "+a[:48])
    return src.replace(a,b)


def edit(name, src):
    if name in (RUNNER,QWEN,CACHE):
        # The inline Parse definition must be identical across all three TUs.
        src=once(src, "if (mib > 2048) return full;",
                 'if (mib > 2048 && value != "4096") return full;')
        if name==CACHE:
            src=once(src,'      if (budget > policy82.cap)', '''      if (policy82.cap == (4ull << 30))
        std::fprintf(stderr, "G89 Nano extended checkpoint admission\\n");
      if (budget > policy82.cap)''')
            src=once(src, "    backing->pool->GrowAhead(cache::kPreparedBackingBytes);",
                     """    // G89. The isolated two-prefix trial must charge all host pages
    // before the ready snapshot. A partial reserve is not a valid Plus run.
    backing->pool->GrowAhead(policy82.active && policy82.cap == (4ull << 30)
        ? allocation.blocks * allocation.block_bytes : cache::kPreparedBackingBytes);""")
        return src
    if name==ENGINE:
        src=once(src, "  auto us = [&](hipEvent_t a, hipEvent_t b) {",
                 "  auto us = [&](hipEvent_t a, hipEvent_t b, float* raw = nullptr) {")
        src=once(src, "    if (!(ms >= 0 && ms < 1000000)) {",
                 "    if (raw) *raw = ms;\n    if (!(ms >= 0 && ms < 1000000)) {")
        return once(src, """  auto interval = [&](Point a, Point b, bool expected = true) {
    return expected ? us(at(a), at(b)) : -1;
  };""", """  // G89. Measure each boundary once, from one origin on its own
  // stream. Adjacent spans telescope, including very short empty spans.
  // Never subtract timestamps across streams or repair reversed events.
  float raw89[Count]{};
  int offset89[Count]{};
  bool read89[Count]{};
  auto offset = [&](Point p) {
    if (!read89[p]) {
      read89[p] = true;
      const Point base = p == Index || p == Indexed ? Index :
                         (p == Router || (p >= Routed && p <= Done)) ? Router : Begin;
      if (!at(p) || !at(base)) {
        valid = false;
        offset89[p] = -1;
      } else {
        offset89[p] = p == base ? 0 : us(at(base), at(p), &raw89[p]);
      }
    }
    return offset89[p];
  };
  auto interval = [&](Point a, Point b, bool expected = true) {
    if (!expected) return -1;
    const int lo = offset(a);
    const int hi = offset(b);
    if (lo < 0 || hi < lo || raw89[b] < raw89[a]) {
      valid = false;
      return -1;
    }
    return hi - lo;
  };""")
    if name==SPEC:
        # Only the 12..15 trial. Force both arms to get the same number
        # of measured observations before letting the discounted cost decide.
        return once(src,"    p.via_mtp = p.trial && band.UseMtp();", """    // G89: try MTP first for the weak band. Preserve both strong bands.
    // Order MTP, copy, copy, MTP. Only completed samples advance the policy.
    p.via_mtp = p.trial && (band.mtp.count == 0 ||
        (band.copy.count >= 2 && (band.mtp.count < 2 || band.UseMtp())));""")
    raise ValueError(name)


def apply(root):
    pins=json.loads(Path(__file__).with_name("sources.json").read_bytes())
    staged={}
    for name in FILES:
        path=root/name
        before=path.read_bytes().replace(b"\r\n",b"\n")
        after=edit(name,before.decode()).encode()
        if path.is_symlink() or [hashlib.sha256(b).hexdigest() for b in (before,after)] != pins[name]:
            raise ValueError("G89 source drift: "+name)
        staged[path]=after
    for p,b in staged.items():
        p.write_bytes(b)
    print("G89 applied",len(staged))


if __name__=="__main__":
    apply(Path(sys.argv[1]))
