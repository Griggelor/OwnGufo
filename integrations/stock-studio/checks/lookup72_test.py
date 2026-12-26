"""Differential and independent golden tests on the production C++ lookup, CPU only."""
from pathlib import Path
import argparse
import os
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
start = r"""
#include <algorithm>
#include <cassert>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <random>
#include <span>
#include <vector>
namespace sampling { using TokenId = std::uint32_t; }
using History = std::span<const std::int32_t>;
using Tokens = std::vector<sampling::TokenId>;
"""
main = r"""
[[gnu::noinline]] Tokens before(History hist, sampling::TokenId current, std::size_t d, std::size_t l) {
  Tokens ctx(hist.begin(), hist.end());
  ctx.push_back(current);
  return upstream::LookupDrafts(ctx, d, l);
}
[[gnu::noinline]] Tokens after(History hist, sampling::TokenId current, std::size_t d, std::size_t l) {
  return LookupDrafts(hist, current, d, l);
}
using Context=std::vector<std::int32_t>;
Tokens golden(Context c, unsigned d=3, unsigned l=7) {
  auto last=c.back(); c.pop_back();
  return after(c,last,d,l);
}

int main(int argc, char**) {
  // 8 is the shortest match. Newest wins a tie. A 16-token match gets 7 drafts.
  assert(golden({1,2,3,4,5,6,7,10,11,12,1,2,3,4,5,6,7}).empty());
  assert((golden({1,2,3,4,5,6,7,8,90,91,92,1,2,3,4,5,6,7,8,10,11,12,1,2,3,4,5,6,7,8})
          == Tokens{10,11,12}));
  assert((golden({1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,30,31,32,33,34,35,36,
                  1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16}) == Tokens{30,31,32,33,34,35,36}));
  // A repetition may extend into the current token itself.
  assert(golden(Context(40,9))==Tokens(3,9));
  Context edge(16384, -1);
  for(int j=0;j<8;++j) edge[j]=edge[edge.size()-8+j]=j;
  edge[8]=42;edge[9]=43;edge[10]=44;
  assert((golden(edge)==Tokens{42,43,44}));
  edge.insert(edge.begin()+11, -1);
  assert(golden(edge).empty());
  std::mt19937 rng(72);
  std::size_t total=0, hits=0;
  auto exercise=[&](std::size_t length, int mode) {
    Context c(length+1);
    for(auto &t:c) t=mode==0?1:mode==1?static_cast<int>(rng()%2):
        mode==2?static_cast<int>(rng()%8)-3:static_cast<int>(rng()%130000);
    if(c.size()>90 && mode>=4) {
      const auto len=std::size_t{7}+rng()%31;
      auto pos=rng()%(c.size()-len-40);
      std::copy_n(c.end()-len,len,c.begin()+pos);
    }
    const auto current=static_cast<sampling::TokenId>(c.back());c.pop_back();
    auto original=c;
    for(unsigned d=0;d<=7;++d) for(unsigned l:{d,7u}) {
      auto a=before(c,current,d,l), b=after(c,current,d,l);
      assert(a==b);
      ++total;
      hits+=!a.empty();
    }
    assert(c==original);
  };
  for(int mode=0;mode<7;++mode) {
    for(unsigned i=0;i<130;++i) exercise(i,mode);
    for(unsigned i:{4096,16382,16383,16384,16385,16387,65536,131072,262143}) exercise(i,mode);
    for(int i=0;i<200;++i) exercise(rng()%2048,mode);
  }
  std::printf("PASS lookup %zu equivalent cases, %zu nonempty\n",total,hits);
  if(argc==1) return 0;
  for(unsigned n:{8192,131072,262144}) {
    Context hist(n-1);
    for(auto &t:hist)t=static_cast<int>(rng()%99991);
    for(int kind=0;kind<2;++kind) {
      if(kind) std::fill(hist.end()-100,hist.end(),7);
      auto measure=[&](auto fn) {
        const auto start=std::chrono::steady_clock::now();
        std::size_t sum=0;
        for(int i=0;i<200;++i) {
          auto v=fn(hist,kind?7:100000+i,3,7);
          sum+=v.size();
        }
        assert(sum==(kind?600u:0u));
        return std::chrono::duration<double,std::micro>(std::chrono::steady_clock::now()-start).count()/200;
      };
      std::vector<double> a,b;
      for(int i=0;i<10;++i) {
        double old_time=0,new_time=0;
        if(i%2==0){old_time=measure(before);new_time=measure(after);}
        else {new_time=measure(after);old_time=measure(before);}
        if(i){a.push_back(old_time);b.push_back(new_time);}
      }
      std::sort(a.begin(),a.end());std::sort(b.begin(),b.end());
      std::printf("ctx=%u %s us/call G71 %.3f [%.3f,%.3f] G72 %.3f [%.3f,%.3f]\n",
                  n,kind?"hit":"miss",a[4],a.front(),a.back(),b[4],b.front(),b.back());
    }
  }
}
"""
if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("clean", type=Path)
    cli.add_argument("--bench", action="store_true")
    cli.add_argument("--sanitize", action="store_true")
    args = cli.parse_args()
    src = (args.clean / "src/models/nemochonk_nano/nemochonk_speculative.cpp").read_text()
    i = src.index("constexpr std::size_t kLookupMinMatch")
    j = src.index("std::vector<sampling::TokenId> LookupDrafts(", i)
    k = src.index("\n}  // namespace", j)
    test = start + src[i:j] + "namespace upstream {\n" + src[j:k] + "\n}\n"
    test += (root / "native72/lookup.inc").read_text() + main
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "lookup.cpp"
        f.write_text(test)
        exe = f.with_suffix("")
        flags = ["-O1","-fsanitize=address,undefined","-fno-sanitize-recover=all","-fno-omit-frame-pointer"] if args.sanitize else ["-O3"]
        subprocess.run([os.environ.get("CXX","c++"), "-std=c++20", "-Wall", "-Wextra", "-Werror",
                        *flags, f, "-o", exe], check=True, timeout=60)
        subprocess.run([exe, *(["bench"] if args.bench else [])], check=True, timeout=90)
