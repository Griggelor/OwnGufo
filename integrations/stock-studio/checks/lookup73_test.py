"""Compile the actual Nano lookup fragments and compare G73 against G72."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
HEADER = r"""
#include <algorithm>
#include <bit>
#include <cassert>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <random>
#include <span>
#include <vector>
#if defined(__SSE2__) || defined(_M_X64)
#include <emmintrin.h>
#endif
namespace sampling { using TokenId = std::uint32_t; }
using History = std::span<const std::int32_t>;
using Context = std::vector<std::int32_t>;
using Tokens = std::vector<sampling::TokenId>;
"""
MAIN = r"""
int main(int argc, char**) {
  std::size_t cases = 0, hits = 0;
  auto check = [&](History history, sampling::TokenId pending, unsigned d=3, unsigned l=7) {
    auto expected = baseline::LookupDrafts(history, pending, d, l);
    auto got = LookupDrafts(history, pending, d, l);
    assert(expected == got);
    ++cases;
    hits += !got.empty();
    return got;
  };
  // Same backing store and length, change only an old interior token.
  // Exercise every mask bit, an unaligned base, and the scalar remainder.
  Context c(256, -1);
  c[248] = -2;
  for (int j=0; j<7; ++j) c[249+j] = j;
  for (int end=9; end<=240; ++end) {
    for (int j=0; j<8; ++j) c[end-8+j] = j;
    c[end]=91; c[end+1]=92; c[end+2]=93;
    auto h = History(c).subspan(1);
    assert((check(h,7)==Tokens{91,92,93}));
    assert(check(h,8).empty());
    c[end-4] = -1;
    assert(check(h,7).empty());
    c[end-4] = 4;
    assert((check(h,7)==Tokens{91,92,93}));
    std::fill_n(c.begin()+end-8,11,-1);
  }
  // 16K inclusive, then roll back; a hidden older match must never win.
  c.assign(16384,-1);
  for(int j=0; j<8; ++j) c[j]=c[16376+j]=j;
  c[8]=42;c[9]=43;c[10]=44;
  assert((check(History(c).first(16383),7)==Tokens{42,43,44}));
  for(int j=0;j<7;++j) c[16377+j]=j;
  assert(check(c,7).empty());
  for(int j=0;j<7;++j) c[16376+j]=j;
  assert((check(History(c).first(16383),7)==Tokens{42,43,44}));
  assert(check(Context(128,9),9)==Tokens(3,9));
  // Older longer match wins until capped at 32; a tie picks the newest.
  for(int len : {7,8,15,16,31,32,33}) {
    c.assign(192,-1);
    for(int j=1;j<=len;++j) c[48-j]=j;
    for(int j=2;j<=len;++j) c[193-j]=j;
    c[192-len]=-2;
    for(int j=1;j<=len-1;++j) c[111-j]=j;
    std::fill_n(c.begin()+48,7,90);
    std::fill_n(c.begin()+111,7,91);
    assert(check(c,1)==Tokens(len<8?0:len<16?3:7,len==33?91:90));
  }
  std::mt19937 rng(73);
  for (int alphabet : {1,2,8,130000}) {
    auto exercise = [&](int n) {
      Context h(n);
      for(auto& t : h) t = static_cast<int>(rng()%alphabet)-3;
      if(n>100 && alphabet>1) {
        int count=7+rng()%30;
        int pos=rng()%(n-count-40);
        std::copy_n(h.end()-count,count,h.begin()+pos);
      }
      auto saved=h;
      for(unsigned d=0;d<=7;++d) for(unsigned l:{0u,d,7u})
        check(History(h).first(n-1),h.back(),d,l);
      assert(h==saved);
    };
    for(int n=1;n<256;++n) exercise(n);
    for(int n : {4096,16382,16383,16384,16385,16386,65536,131072,262144}) exercise(n);
    for(int i=0;i<200;++i) exercise(1+rng()%4096);
  }
  std::printf("PASS %zu cases (%zu hits)\n",cases,hits);
  Context sample={1,2,3,4,5,6,7,8,90,91,92,93,94,95,96,0,1,2,3,4,5,6,7};
  bool expanded = false;
  assert((LookupDrafts(sample,8,3,7,&expanded)==Tokens{90,91,92,93,94,95,96}) && expanded);
  assert(LookupDrafts(sample,8,3,3,&expanded).size()==3 && !expanded);
  assert(LookupDrafts(sample,8,3,7).size()==3);
  assert(LookupDrafts(sample,11,3,7,&expanded).empty() && !expanded);
  if(argc==1) return 0;
  auto regular=+[](History h,sampling::TokenId t,std::size_t d,std::size_t l){
    return LookupDrafts(h,t,d,l);
  };
  for(unsigned n : {8192,131072,262144}) {
    for(int mode=0;mode<4;++mode) {
      Context h(n-1);
      for(auto& t:h) t=rng()%(mode==3?8:99991);
      if(mode==1) std::fill(h.end()-100,h.end(),7);
      if(mode==2) {
        std::copy_n(h.end()-15,15,h.end()-4100);
        h[h.size()-4085]=100000;
      }
      const unsigned token=mode==0?100001:mode==2?100000:7;
      auto expected=check(h,token);
      if(mode!=3) assert(expected.size()==(mode==0?0:mode==1?3:7));
      auto measure=[&](auto fn) {
        auto start=std::chrono::steady_clock::now();
        std::size_t total=0;
        for(int i=0;i<300;++i) total+=fn(h,token,3,7).size();
        assert(total==300*expected.size());
        return std::chrono::duration<double,std::micro>(
            std::chrono::steady_clock::now()-start).count()/300;
      };
      std::vector<double> a,b;
      for(int rep=0;rep<12;++rep) {
        auto x=measure(rep%2?regular:baseline::LookupDrafts);
        auto y=measure(rep%2?baseline::LookupDrafts:regular);
        if(rep) { a.push_back(rep%2?y:x); b.push_back(rep%2?x:y); }
      }
      std::sort(a.begin(),a.end());std::sort(b.begin(),b.end());
      const char* names[]={"miss","near32","far16","dense"};
      std::printf("%u %s us/call G72 %.3f [%.3f,%.3f] G73 %.3f [%.3f,%.3f]\n",
                  n,names[mode],a[5],a.front(),a.back(),b[5],b.front(),b.back());
    }
  }
}
"""


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("clean", type=Path)
    cli.add_argument("--bench", action="store_true")
    cli.add_argument("--sanitize", action="store_true")
    args = cli.parse_args()
    src = (args.clean / "src/models/nemochonk_nano/nemochonk_speculative.cpp").read_text()
    i = src.index("constexpr std::size_t kLookupMinMatch")
    j = src.index("std::vector<sampling::TokenId> LookupDrafts(", i)
    baseline = (ROOT / "native72/lookup.inc").read_text()
    candidate = (ROOT / "native73/lookup.inc").read_text()
    flags = (["-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
              "-fno-omit-frame-pointer"] if args.sanitize else ["-O3"])
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "lookup.cpp"
        exe = f.with_suffix(".exe" if os.name == "nt" else "")
        for scalar in (False, True):
            print("scalar fallback" if scalar else "native", flush=True)
            test = HEADER + src[i:j] + "namespace baseline {\n" + baseline + "\n}\n"
            if scalar:
                test += "#undef __SSE2__\n#undef _M_X64\n"
            f.write_text(test + candidate + MAIN)
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++20", "-Wall", "-Wextra",
                            "-Werror", *flags, f, "-o", exe], check=True, timeout=60)
            bench = args.bench and not scalar
            subprocess.run([exe, *(["bench"] if bench else [])], check=True, timeout=90)


if __name__ == "__main__":
    main()
