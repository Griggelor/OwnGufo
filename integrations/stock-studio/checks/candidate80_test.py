"""python3 -B checks/candidate80_test.py CLEAN_GUFO

Execute production Stage 2 stores and Stage 3 early exits on the host. Ballots,
shuffles and counts are supplied explicitly. A forced interleaving detects a
nonuniform barrier decision, not a measured HIP hang. No WMMA or real atomics.
"""
import hashlib
import re
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from native80 import apply as app

CPP = r"""
#include <algorithm>
#include <bit>
#include <cmath>
#include <limits>
#include <random>
#include <cassert>
#include <cstdint>
#include <string>
#include <vector>
struct uint2 { unsigned x, y; };
uint2 make_uint2(unsigned x, unsigned y) { return {x,y}; }
struct {int x;} threadIdx;
constexpr int kWave=32, kMaxKeys=2048, kFilterSplits=16, kDecodeFilterSplits=64;
unsigned ballot_mask, broadcast;
unsigned __ballot(bool) { return ballot_mask; }
unsigned __popc(unsigned x) { return std::popcount(x); }
unsigned atomicAdd(unsigned* p, unsigned n) {
  broadcast=*p;
  *p+=n;
  return broadcast;
}
unsigned __shfl(unsigned, int, int) { return broadcast; }
int calls;
void atomicOr(unsigned* p, unsigned v) { ++calls; *p |= v; }
std::string mutation;

unsigned __float_as_uint(float f) {return std::bit_cast<unsigned>(f);}
float __uint_as_float(unsigned i) {return std::bit_cast<float>(i);}
// @ordered
// @guards
void classify(float v, unsigned lb) {
  const float bound = __uint_as_float((lb & 0x80000000u) ? lb & 0x7fffffffu : ~lb);
  const bool exact = OrderedKey(v) >= lb;
  for (int i=0;i<3;i++) {
    bool kept = mutation=="unordered" ? old_guard(v,lb,i) : new_guard(v,lb,i);
    // The integer comparison is authoritative. A wave-wide prefilter may
    // nominate extra rows, but must never omit a candidate on its own.
    assert(!exact || kept);
    if (std::isfinite(v) && std::isfinite(bound))
      assert(kept==old_guard(v,lb,i) && kept==(v>=bound));
  }
}
void thresholds() {
  const float scale = 1.0f/std::sqrt(512.0f);
  const float v = std::fma(128.0f, -std::numeric_limits<float>::max()*scale, 0.0f);
  const unsigned lb = OrderedKey(v) & 0xfffff000u;
  assert(v==-INFINITY && lb==0x007ff000u && std::isnan(__uint_as_float(~lb)));
  for(int i=0;i<3;i++) assert(!old_guard(v,lb,i));
  classify(v,lb);
  const unsigned values[] = {0u,0x80000000u,1u,0x80000001u,0x3f800000u,0xbf800000u,
    0x7f7fffffu,0xff7fffffu,0x7f800000u,0xff800000u,0x7fc00000u,0xffc00001u};
  for(unsigned a:values) for(unsigned b:values)
    classify(__uint_as_float(a),OrderedKey(__uint_as_float(b)) & 0xfffff000u);
  std::mt19937 rng(80);
  for(int i=0;i<100000;++i) {
    const float a=__uint_as_float(rng()), b=__uint_as_float(rng());
    classify(a,OrderedKey(b) & 0xfffff000u);
    classify(a,OrderedKey(a) & 0xfffff000u);
  }
}

// One row of uniform scores at the cutoff. Process each half-wave in lane
// order so lane 0's atomic increment is broadcast to the other 15 lanes.
void store(bool decode, int hi, int ln, int key, bool pass, int split,
           int per_split, unsigned* lds_cnt, uint2* cand, unsigned* overflow) {
  const int t=0, t_local=0;
  const unsigned below16=(1u<<ln)-1u, k_ord=0x80000000u;
  if (decode) {
    // @decode
  } else {
    // @prefill
  }
}
void stage2(bool decode, int n, int per_split, int expected_max) {
  const int splits=decode ? kDecodeFilterSplits : kFilterSplits;
  std::vector<uint2> buffer(splits*per_split+1, {0,0});
  unsigned flag=0;
  int longest=0, total=0;
  for(int sp=0;sp<splits;++sp) {
    unsigned used=0;
    std::vector<int> expected;
    for(int key=0;key<n;++key)
      if((key/512)%splits==sp) expected.push_back(key);
    for(int tile=sp*512;tile<n;tile+=splits*512)
      for(int key=tile;key<std::min(n,tile+512);key+=16) {
        const int hi=(key/16)%2;
        ballot_mask=((1u<<std::min(n-key,16))-1u)<<(16*hi);
        for(int lane=0;lane<16;++lane)
          store(decode,hi,lane,key+lane,key+lane<n,sp,per_split,&used,buffer.data(),&flag);
      }
    assert(flag==0);
    assert(used==expected.size());
    assert(!buffer[(sp+1)*per_split].x);
    for(int i=0;i<std::min((int)used,per_split);++i) {
      auto x=buffer[sp*per_split+i];
      assert(x.x==0x80000000u && x.y==(unsigned)expected[i]);
    }
    longest=std::max(longest,(int)used);
    total+=used;
  }
  assert(total==n && longest==expected_max);
}
using Gate=void(*)(int,int,int,int,int,unsigned*,int*,bool&);
// @gates
bool enter(Gate gate,int tid,int t,unsigned* flag,int* count,int longest,int total,int k=2048) {
  bool reached=false;
  threadIdx.x=tid;
  gate(t, longest, 4095, total, k, flag, count, reached);
  return reached;
}
void interleave(Gate gate, bool baseline) {
  for(int first : {0,32,992}) {
    unsigned flags[3]={0,0,0};
    int count[4]={-1,-1,-1,-1};
    calls=0;
    // One healthy wave runs first. A different block detects too few keys.
    // Remaining healthy waves arrive only after that block has raised the flag.
    assert(enter(gate,first,0,flags,count,4095,2048));
    assert(!enter(gate,0,1,flags,count,2047,2047));
    assert(flags[0]==1 && !flags[1] && count[1]==0);
    for(int lane=0;lane<1024;++lane) if(lane!=first)
      assert(enter(gate,lane,0,flags,count,4095,2048)==!baseline);
    if(baseline) continue;
    assert(count[0]==-1 && calls==1);
    // Capacity overflow by exactly one, independent of any previous failure.
    for(int tid=1023;tid>=0;--tid)
      assert(!enter(gate,tid,2,flags+1,count,4096,57856));
    assert(count[2]==0 && flags[1]==1 && calls==2 && !flags[2]);
    assert(!enter(gate,0,3,flags+1,count,3000,4000,2047));
    assert(count[3]==0 && flags[1]==1 && calls==3 && !flags[2]);
    assert(enter(gate,0,0,flags+2,count,4095,57855));
  }
}
int main(int argc,char** argv) {
  assert(argc==2);
  mutation=argv[1];
  thresholds();
  interleave(old_gate,true);
  interleave(new_gate,false);
  // 256 MiB minus 64 KiB header, uint2 candidates, 512 rows, 16 splits.
  constexpr int cap=((256<<20)-(64<<10))/8/512/16;
  static_assert(cap==4095);
  stage2(false,49152+512,cap,3584);
  stage2(false,57343+512,cap,4095);
  stage2(false,57344+512,cap,4096);
  stage2(false,65536+512,cap,4608);
  stage2(true,65536+8,2048,1032);
  stage2(true,65536+8,1024,1032); // deliberately undersized split
}
"""


def emitter(src, symbol):
    body = src[src.index("void " + symbol + "("):]
    start = body.index("const std::uint32_t mask =")
    stop = body.index("make_uint2(k_ord, static_cast<std::uint32_t>(key));", start)
    end = body.index("}", stop)
    code = body[start:body.index("}", end+1)+1]
    assert code.count("atomicAdd(") == 1 and "overflow" not in code
    return code.replace("pos < static_cast", 'pos + 0u < (mutation=="guard" ? 1u : 0u) + static_cast')


def gate(src, old):
    body = src[src.index("void TopKCandKernel("):]
    start = body.rindex("  if (", 0, body.index("longest > per_split"))
    code = body[start:body.index("__syncthreads();", start)]
    if not old:
        assert code.count("overflow") == 1 and "atomicOr(overflow, 1u)" in code
        code = code.replace("longest > per_split", '(mutation=="read" && *overflow) || longest > per_split')
        code = code.replace("total_n < k", '(mutation!="short" && total_n < k)')
        code = code.replace("atomicOr(overflow, 1u);", 'if(mutation=="plain") *overflow=1; else atomicOr(overflow, 1u);')
    return ("void " + ("old" if old else "new") + """_gate(int t,int longest,int per_split,
            int total_n,int k,unsigned* overflow,int* count,bool& reached) {
""" + code + "  reached=true;\n}\n")


def guard(src, name):
    lines = re.findall(r"^ +any[01]? = any[01]? \|\| .*?;", src, re.M)
    assert len(lines) == 3, lines
    return "bool " + name + """_guard(float value, unsigned lk, int which) {
      float total0[]={value}, total1[]={value}, total[]={value}, lbf[32];
      for (int tid=0;tid<32;tid++) {
    """ + next(line for line in src.splitlines() if "lbf[tid] =" in line) + """
      }
      const int hi=0, e=0;
      bool any0=false, any1=false, any=false;
    """ + "\n".join(lines) + """
      return which==0 ? any0 : which==1 ? any1 : any;
    }
    """


def main(root):
    path = app.prefill.KERNEL
    data = (root/path).read_bytes()
    assert hashlib.sha256(data).hexdigest() == app.FILES[path][0]
    new = app.transform(path, data.decode())
    old = app.previous.transform(path, data.decode())
    code = CPP.replace("// @decode", emitter(new, "IndexerScoreDecodeMmaFilterKernel"))
    code = code.replace("// @prefill", emitter(new, "IndexerScoreMmaFilterKernel"))
    ordered = new[new.index("inline std::uint32_t OrderedKey("):]
    code = code.replace("// @ordered", ordered[:ordered.index("\n}")+2])
    code = code.replace("// @guards", guard(old, "old") + guard(new, "new"))
    code = code.replace("// @gates", gate(old, True) + gate(new, False))
    with tempfile.TemporaryDirectory() as tmp:
        cpp, exe = Path(tmp)/"candidate.cpp", Path(tmp)/"candidate"
        cpp.write_text(code)
        subprocess.run(["g++", "-std=c++20", "-O1", "-fsanitize=undefined",
                        "-fno-sanitize-recover=all", str(cpp), "-o", str(exe)], timeout=60, check=True)
        for arg in ("ok", "read", "short", "plain", "guard", "unordered"):
            result = subprocess.run([str(exe), arg], capture_output=True, text=True, cwd=tmp, timeout=30)
            if arg=="ok":
                assert result.returncode == 0, result.stderr
            else:
                assert result.returncode and "Assertion" in result.stderr, result.stderr
    print("G80 host candidate stores, G79/G80 interleavings, split limits, IEEE extremes and five mutations PASS")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
