"""Isolated AVX2 lookup experiment on G81. No engine or model is started."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "checks"))
sys.path.insert(0, str(ROOT))
import lookup73_test as ref
from native81 import apply

HARNESS = r"""
using Fn = std::uint64_t (*)(History, sampling::TokenId);

template<bool candidate, bool probe>
std::uint64_t invoke(History h, sampling::TokenId t) {
  if constexpr (probe) {
    if constexpr (candidate) return Find81<8>(h,t,3).length != 0;
    return baseline::Find81<8>(h,t,3).length != 0;
  }
  Tokens v = candidate ? LookupDrafts(h,t,3,7) : baseline::LookupDrafts(h,t,3,7);
  std::uint64_t sum = v.size();
  for (auto id : v) sum = 31 * sum + id;
  return sum;
}

// Independent scalar reference, including overlap and the pending token.
std::pair<std::size_t,std::size_t> oracle(History h, sampling::TokenId t) {
  const std::size_t n = h.size()+1, lo = n > 16384 ? n-16384 : 0;
  std::size_t best = 0, pos = 0;
  for (std::size_t e = lo+8; e+3 <= n; ++e) {
    if (static_cast<sampling::TokenId>(h[e-1]) != t) continue;
    std::size_t k = 1;
    while (k < 32 && k < e-lo && h[e-1-k] == h[n-1-k]) ++k;
    if (k >= 8 && k >= best) { best = k; pos = e; }
  }
  return {best,pos};
}

double measure(Fn fn, const std::vector<Context>& inputs, std::uint64_t expected) {
  Fn volatile call = fn; // no hoisting of the repeated queries
  std::uint64_t total = 0;
  constexpr int repeats = 32;
  auto start = std::chrono::steady_clock::now();
  for (int i=0; i<repeats; ++i)
    for (const auto& c : inputs) total += call(History(c).first(c.size()-1),c.back());
  auto elapsed = std::chrono::steady_clock::now() - start;
  assert(total == expected * repeats);
  return std::chrono::duration<double,std::micro>(elapsed).count() / (inputs.size()*repeats);
}

void corpus(bool bench) {
  std::mt19937 rng(83);
  const char* names[] = {"miss","near32","far16","dense8","collision","edge8","tie32","binary","interior"};
  for (unsigned n : {8192,131072,262144}) for (int mode=0; mode<9; ++mode) {
    std::vector<Context> inputs;
    std::uint64_t checksums[2]{};
    unsigned hits = 0;
    for (unsigned k=0; k<16; ++k) {
      Context c(n);
      for (auto& x : c) x = rng() % (mode==3 ? 8 : mode==7 ? 2 : 99991);
      if (mode == 0) c.back() = -1;
      if (mode == 1) std::fill(c.end()-100,c.end(),7);
      if (mode == 2) {
        std::copy_n(c.end()-16,16,c.end()-4112-k);
        c[n-4113-k] = -1;
      }
      if (mode == 4) {
        std::fill(c.begin(),c.end(),7);
        c[n-2-k%6] = -1; // every head and almost every tail matches
      }
      if (mode == 5) {
        unsigned offset = (n>16384 ? n-16384 : 0)+k;
        std::copy_n(c.end()-8,8,c.begin()+offset);
        if (k) c[offset-1] = -1;
      }
      if (mode == 6) {
        std::copy_n(c.end()-32,32,c.begin()+n-6000);
        std::copy_n(c.end()-32,32,c.begin()+n-2000-k);
      }
      if (mode == 8) {
        std::fill(c.begin(),c.end(),7);
        for (unsigned i=6; i<n; i+=8) c[i] = 9;
        c[n-6] = 10; // pivot, head and tail match, but interior differs
      }
      History h = History(c).first(n-1);
      const auto t = static_cast<sampling::TokenId>(c.back());
      auto [len,end] = oracle(h,t);
      auto got = Find81<32>(h,t,3);
      assert(got.length == len && got.end == end);
      assert((Find81<8>(h,t,3).length != 0) == (len != 0));
      if (mode==0 || mode==4 || mode==8) assert(len==0);
      if (mode==1) assert(len==32 && end==n-3);
      if (mode==2) assert(len==16 && end==n-4096-k);
      if (mode==5) assert(len==8);
      if (mode==6) assert(len==32 && end==n-1968-k);
      hits += len!=0;
      for (bool expand : {false,true}) {
        bool a=false, b=false;
        auto v = LookupDrafts(h,t,3,7,expand ? &a : nullptr);
        auto w = baseline::LookupDrafts(h,t,3,7,expand ? &b : nullptr);
        assert(a==b && v==w);
      }
      checksums[0] += invoke<false,true>(h,t);
      checksums[1] += invoke<false,false>(h,t);
      inputs.push_back(std::move(c));
    }
    if (!bench) continue;
    for (int full : {0,1}) {
      Fn functions[] = {full ? invoke<false,false> : invoke<false,true>,
                        full ? invoke<true,false> : invoke<true,true>};
      std::vector<double> samples[2];
      for (int r=0; r<13; ++r) for (int j=0; j<2; ++j) {
        int arm = (j+r)%2;
        double us = measure(functions[arm],inputs,checksums[full]);
        if (r) samples[arm].push_back(us);
      }
      std::printf("%u %s %u/16 %s",n,names[mode],hits,full ? "full" : "probe");
      for (auto& data : samples) {
        std::sort(data.begin(),data.end());
        std::printf(" %.4f [%.4f,%.4f]",(data[5]+data[6])/2,data.front(),data.back());
      }
      std::puts("");
    }
  }
  std::puts("PASS 432 long histories");
}
"""


def source(clean):
    unit = apply.BASE + "nemochonk_speculative.cpp"
    raw = (clean / unit).read_text(encoding="utf-8")
    src = apply.transform(unit, raw)
    g81 = apply.lookup()
    if src.count(g81) != 1:
        raise ValueError("G81 lookup source drift")
    constants = src[src.index("constexpr std::size_t kLookupMinMatch"):src.index("struct Match81")]
    start = g81.index("  const auto mask16 =")
    end = g81.index("#endif", start)
    candidate = g81[:start] + (HERE / "lookup83.inc").read_text() + g81[end:]
    tests = ref.MAIN[:ref.MAIN.index("  if(argc==1)")]
    tests = apply.once(tests, "    assert(expected == got);", """    assert(expected == got);
    auto a = baseline::Find81<32>(history,pending,d);
    auto b = Find81<32>(history,pending,d);
    assert(a.length == b.length && a.end == b.end);
    auto p = Find81<8>(history,pending,d);
    assert(p.length == (a.length ? 8u : 0u));""")
    return (ref.HEADER + "#include <immintrin.h>\n" + constants + "namespace baseline {\n"
            + g81 + "\n}\n" + candidate + HARNESS + tests + "  corpus(argc>1);\n}\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("clean", type=Path)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--bench", action="store_true")
    mode.add_argument("--sanitize", action="store_true")
    args = cli.parse_args()
    flags = (["-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie"]
             if args.sanitize else ["-O3"])
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "lookup"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++20", "-mavx2", "-Wall", "-Wextra",
                        "-Werror", *flags, "-x", "c++", "-", "-o", str(exe)], text=True,
                       input=source(args.clean), check=True, timeout=90)
        subprocess.run([exe, *(["bench"] if args.bench else [])], check=True, timeout=90)
