"""Differential test of both pinned GuidedDraftPick implementations.

python3 -B checks/guided81_test.py CLEAN_GUFO [--sanitize]
Uses the actual coupled sampler and host Gumbel functions. A synthetic sampler
state records permission queries and supplies forced tokens. Counts ordinary
C++ allocations inside the picker, not grammar, device or whole-engine costs.
"""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from native81 import apply as app


def definition(src, signature, end="\n}"):
    if src.count(signature) != 1:
        raise ValueError(f"source drift: {signature}")
    start = src.index(signature)
    return src[start:src.index(end, start)+len(end)] + "\n"


def harness(root):
    def read(leaf, expected=None):
        name = app.BASE + leaf
        raw = (root/name).read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(raw).hexdigest() != (expected or app.FILES[name][0]):
            raise ValueError(f"unreviewed input {name}")
        return raw.decode("utf-8")

    name = app.BASE + "nemochonk_coupled.cpp"
    raw = read("nemochonk_coupled.cpp")
    base, current = (v.transform(name, raw) for v in (app.previous, app))
    header = read("nemochonk_coupled.hpp", "1bb3103d0b2a4baaab2e01492b13fc86836a70daf38f97bab80530e62711d526")
    hip = read("hip/nemochonk_coupled.hpp", "25a85aeeb243178e043e6a24e67dc31416f6366b9da3b56314ce74186ed31818")
    noise = hip[hip.index("__host__ __device__ inline std::uint64_t CoupledMix"):hip.index("/// Rows of one CoupledArgmax")]
    types = "".join(definition(header, "struct "+kind+" {", "\n};") for kind in
                    ("CoupledSampling", "Guided", "CoupledDraft"))
    types += definition(header, "inline constexpr int kCoupledDraftTop =", ";")
    limit = definition(read("nemochonk_engine.hpp"), "static constexpr int kMaxDraftTop =", ";")
    shared = [definition(base, signature) for signature in (
        "CoupledSampling MakeCoupledSampling(", "CoupledDraft CoupledDraftPick(", "CoupledDraft GuidedDraftPick(")]
    if any(fn not in current for fn in shared):
        raise ValueError("G80 control changed")
    candidate = definition(current, "static CoupledDraft GuidedDraftPick81(")
    return (HEAD.replace("// @noise", noise.replace("__host__ __device__ ", ""))
            .replace("// @types", types).replace("// @limit", limit) + "".join(shared) + candidate + MAIN)


HEAD = r"""
#include <algorithm>
#include <array>
#include <bit>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <new>
#include <optional>
#include <random>
#include <stdexcept>
#include <vector>
#ifdef NDEBUG
#error Run with assertions enabled
#endif

std::size_t allocations, released;
[[gnu::noinline]] void* operator new(std::size_t n) {
  if (void* p=std::malloc(n ? n : 1)) {++allocations; return p;}
  throw std::bad_alloc();
}
[[gnu::noinline]] void operator delete(void* p) noexcept {
  if (p) ++released;
  std::free(p);
}
void operator delete(void* p, std::size_t) noexcept { ::operator delete(p); }

namespace hipk {
// @noise
}
// @types
struct Engine {
  // @limit
};
static_assert(kCoupledDraftTop == 8 && Engine::kMaxDraftTop == 64);

namespace sampling {
using TokenId = std::uint32_t;
struct Denied {};
struct SamplerState {
  unsigned mask{};
  std::optional<TokenId> forced;
  int fault{-1};
  mutable int forced_calls{}, calls{};
  mutable std::array<unsigned, 132> asked{};
  std::optional<TokenId> ForcedToken() const { ++forced_calls; return forced; }
  bool AllowsToken(TokenId id) const {
    assert(!forced && id<8 && calls<int(asked.size()));
    asked[calls++]=id;
    if (fault == calls) throw Denied{};
    return (mask & (1u<<id)) != 0;
  }
};
}
"""

MAIN = r"""
using State=sampling::SamplerState;
using IDs=std::array<std::int32_t,64>;
using Values=std::array<float,64>;
constexpr unsigned none=~0u;
int cases, exceptions, fallback, forced, reranked;
std::size_t old_alloc, new_alloc, trace;
bool same(CoupledDraft a, CoupledDraft b) {
  return a.best==b.best && a.alt==b.alt &&
         std::bit_cast<unsigned>(a.p_best)==std::bit_cast<unsigned>(b.p_best) &&
         std::bit_cast<unsigned>(a.p_alt)==std::bit_cast<unsigned>(b.p_alt);
}
struct Result {
  CoupledDraft pick;
  State state{};
  bool threw{};
  std::size_t alloc{};
};
Result run(auto fn, const Guided& g, const IDs& ids, const Values& lg, int n,
           unsigned pos, State s) {
  Result result{};
  // Give ASan the true input boundaries of the eight-candidate tree.
  std::array<std::int32_t,8> top_ids;
  std::array<float,8> top_logits;
  std::copy_n(ids.begin(),8,top_ids.begin());
  std::copy_n(lg.begin(),8,top_logits.begin());
  auto start=allocations, before=released;
  try {
    result.pick=fn(g,n==8 ? top_ids.data() : ids.data(),
                   n==8 ? top_logits.data() : lg.data(),n,pos,s);
  }
  catch (sampling::Denied&) {result.threw=true;}
  result.alloc=allocations-start;
  assert(result.alloc==released-before);
  result.state=s;
  return result;
}
Result check(const Guided& g, const IDs& ids, const Values& lg, int n, unsigned pos,
             unsigned mask, unsigned force=none, int fault=-1) {
  State s{};
  s.mask=mask;
  s.fault=fault;
  if (force!=none) s.forced=force;
  auto a=run(GuidedDraftPick,g,ids,lg,n,pos,s);
  auto b=run(GuidedDraftPick81,g,ids,lg,n,pos,s);
  assert(a.threw==b.threw && same(a.pick,b.pick));
  assert(a.state.asked==b.state.asked && a.state.calls==b.state.calls);
  assert(a.state.forced_calls==1 && b.state.forced_calls==1);
  assert(a.threw==(fault>0 && a.state.calls>=fault));
  exceptions+=a.threw;
  trace+=b.state.calls;
  ++cases;
  if (n==8) {
    old_alloc+=a.alloc;
    new_alloc+=b.alloc;
    assert(b.alloc==0);
  } else {
    assert(a.alloc==b.alloc);
    ++fallback;
  }
  if (s.forced) {
    assert(a.alloc==0 && !b.state.calls && same(b.pick,{int(force),-1,1,0}));
    ++forced;
  } else if (!b.threw) {
    for(int id:{b.pick.best,b.pick.alt}) {
      assert(id==-1 || (id>=0 && id<8 && (mask & (1u<<id))));
    }
    if (!mask) assert(same(b.pick,{}));
    if (g.coupled && b.pick.best>=0 && b.pick.best!=ids[0]) ++reranked;
  }
  return b;
}

int main() {
  Guided plain{};
  plain.vocab=8;
  IDs ids{};
  Values tied{}, descending{};
  for (int i=0;i<64;++i) {ids[i]=i%8; descending[i]=float(8-i);}
  Guided strict=plain;
  strict.coupled=MakeCoupledSampling(787,1,1,8);
  // Independent oracle. For equal logits only the refused candidates
  // before the second survivor have been removed from the denominator.
  for (unsigned m=0;m<256;++m) {
    int first=m ? std::countr_zero(m) : -1;
    unsigned rest=m&(m-1u);
    int second=rest ? std::countr_zero(rest) : -1;
    float p=second>=0 ? float(1./(9-second)) : float(first>=0);
    auto a=check(plain,ids,tied,8,1,m);
    assert(same(a.pick,{first,second,p,second>=0 ? p : 0}));
    assert(a.alloc==0 && a.state.calls==(second<0 ? 8 : second+1));
    for (int j=0;j<a.state.calls;++j) assert(a.state.asked[j]==unsigned(j));
    // With min-p=1 the unique largest remaining logit always wins.
    auto b=check(strict,ids,descending,8,0,m);
    assert(same(b.pick,{first,-1,float(first>=0),0}));
    assert(b.state.calls==(first<0 ? 8 : first+1));
    for(unsigned f:{0u,7u,27u}) {
      check(plain,ids,tied,8,0,m,f);
      check(strict,ids,descending,8,0,m,f);
    }
    for(int n:{0,1,7,9,64})
      for(auto& g:{plain,strict}) {
        check(g,ids,descending,n,130000,m);
        check(g,ids,descending,n,130000,m,0);
      }
  }
  assert(old_alloc>0 && !new_alloc);
  // A true coupled tie has equal noise as well as equal logits for
  // duplicate IDs. Keep both slots if allowed, remove both if refused.
  IDs dual{};
  dual.fill(2);
  assert(same(check(strict,dual,tied,8,7,4).pick,{2,2,.125f,.125f}));
  assert(same(check(strict,dual,tied,8,7,0).pick,{}));
  // Every slot can hold a nonfinite value, padding, a repeated ID or a tie.
  std::mt19937 rng(8108);
  for(int variant=0;variant<4;++variant) {
    unsigned seed=std::array<unsigned,4>{0u,1u,413u,~0u}[variant];
    Guided sampled=plain;
    sampled.coupled=MakeCoupledSampling(seed,0.75f,seed==1 ? 0.f : .05f,8);
    for(unsigned mask=0;mask<256;++mask) {
      for(auto& g:{plain,sampled}) {
        check(g,ids,tied,8,seed,mask);
        for(int fault=1;fault<=8;++fault)
          check(g,ids,descending,8,seed,mask,none,fault);
        for(int j=0;j<8;++j) {
          auto tokens=ids;
          auto x=descending;
          x[j]=std::array<float,4>{NAN,-INFINITY,INFINITY,-0.f}[variant];
          check(g,tokens,x,8,seed,mask);
          tokens[j]=std::array<int,4>{-1,8,INT32_MAX,INT32_MIN}[variant];
          check(g,tokens,descending,8,seed,mask);
          tokens[j]=tokens[(j+1)%8];
          check(g,tokens,descending,8,seed,mask);
        }
        auto tokens=ids;
        auto x=tied;
        for(int j=0;j<8;++j) {
          tokens[j]=int(rng()%12)-2;
          x[j]=std::bit_cast<float>(std::uint32_t(rng()));
        }
        check(g,tokens,x,8,rng(),mask);
        tokens.fill(-1);
        assert(same(check(g,tokens,x,8,seed,mask).pick,{}));
      }
    }
  }
  assert(reranked && exceptions && forced && fallback && old_alloc && !new_alloc);
  std::printf("PASS cases=%d fallback=%d forced=%d exceptions=%d queries=%zu "
              "top8_cases=%d top8_alloc=%zu->%zu\n",
              cases,fallback,forced,exceptions,trace,cases-fallback,old_alloc,new_alloc);
}
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", type=Path)
    parser.add_argument("--sanitize", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / ("guided.exe" if os.name == "nt" else "guided")
        flags = (["-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie"]
                 if args.sanitize else ["-O3"])
        subprocess.run([os.environ.get("CXX", "g++"), "-std=c++20", "-Wall", "-Wextra", "-Werror",
                        "-ffp-contract=off", *flags, "-x", "c++", "-", "-o", str(exe)],
                       input=harness(args.upstream), text=True, check=True, timeout=120)
        subprocess.run([exe], check=True, timeout=60, cwd=tmp)
