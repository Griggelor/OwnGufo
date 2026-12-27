"""Audit G80's decode no-sync assumption on CPU. Does not execute a HIP kernel.

python3 -B lab80/decode_guard.py CLEAN_GUFO
A failing GPU stub deliberately contradicts the equal-score hypothesis. Report
the caller's behavior separately from the geometry tests on normal inputs.
"""
from pathlib import Path
import hashlib
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from native80 import apply as app

CPP = r"""
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <initializer_list>
using hipStream_t = int;
using __half = short;
struct uint2 { unsigned a,b; };
namespace gufo::hip::strict68 { bool Enabled() {return true;} }
constexpr int hipSuccess=0, hipMemcpyDeviceToHost=2;
// @constants
// @mask
int copies, slots, waits, inject;
int hipMemcpyAsync(void* d,void* s,size_t n,int,int) {
  ++copies;
  if(inject==2) return 1;
  memcpy(d,s,n); return 0;
}
int hipStreamSynchronize(int){++waits; return inject==3;}
void IndexerScoreDecodeSampleKernel(...){}
void TopKThresholdKernel(...){}
template<int>void IndexerScoreDecodeMmaFilterKernel(...){}
template<bool,int>void TraceIndex79(int){}
template<int>void TopKCandKernel(uint2*,int cap,unsigned*,unsigned* overflow, int,int,int*,int* count) {
  slots=cap;
  *overflow=inject==1;
  count[0]=inject==1 ? 0 : kMaxKeys;
}
// @dispatch
int tile_for(int g,int p0_tiles,int n_sample_tiles) {
  // @sample
  return key_tile;
}
int main() {
  // All full prefix tile counts reachable by 32k..131k and larger tier boundaries.
  int tested=0;
  for(int p=2048; p<=65536; ++p) {
    const int n=p<12288 ? 1024 : p<32768 ? 1536 : 2048;
    int previous=-1;
    for(int g=0;g<n;++g) {
      const int t=tile_for(g,p,n);
      assert(previous<t && t<p);
      previous=t;
    }
    assert(previous==p-1 && n*16>=kMaxKeys);
    for(int mode=0;mode<=2;++mode)
      for(int key=p*16-16;key<p*16;++key)
        assert(!TreeMasked(mode,3,p*16,key));
    ++tested;
  }
  static float scratch[67108864];
  int count[8], runs=0, bypass=0, checked=0;
  for (int end:{65536,65537,98304,130000,131072,131073,262144,524288,1048576})
    for(int rows=1;rows<=8;++rows) {
      // Independent oracle. Assign every visible 512-key tile to its split.
      int used[64]={}, max_keys=0;
      for(int k=0;k<end;k+=512) {
        int &u=used[(k/512)%64];
        u+=512;
        if(u>max_keys) max_keys=u;
      }
      const int boundary=16384 + max_keys*2*64*rows;
      for(int cap:{boundary-1,boundary,boundary+1,67108864}) {
        for(inject=0;inject<4;++inject) {
          slots=copies=waits=0;
          count[0]=-1;
          bool ok=IndexerTopKDecodeFiltered(0,nullptr,nullptr,1,nullptr,end,end-rows,rows,2048,
                                           scratch,cap,nullptr,count,0);
          bool fast=cap>=boundary;
          assert(slots>0 && (slots>=max_keys)==fast);
          assert(copies==int(!fast) && waits==int(!fast && inject!=2));
          assert(ok==(fast || !inject));
          if(inject==1) {
            assert(count[0]==0);
            if(ok) ++bypass;
            else ++checked;
          }
          ++runs;
        }
      }
    }
  assert(bypass>0 && checked>0);
  std::printf("tile_counts=%d dispatches=%d injected_undercoverage_no_readback=%d rejected=%d\n",
              tested,runs,bypass,checked);
}
"""


def cut(src, start, end):
    i = src.index(start)
    return src[i:src.index(end,i)]


def main(root):
    path = app.prefill.KERNEL
    data = (root/path).read_bytes()
    assert hashlib.sha256(data).hexdigest() == app.FILES[path][0]
    src = app.transform(path, data.decode())
    common = (root/path.replace("_kernels.hip", "_kernels_common.hpp")).read_bytes()
    assert hashlib.sha256(common).hexdigest()=="d7339306e55b959eb3c55d673a61bc2c0a859079a9b89b7ec3cd778f59a0066d"
    mask = cut(common.decode(), "inline bool TreeMasked(", "/// Input t = -3")
    stage = cut(src, "void IndexerScoreDecodeSampleKernel(", "/// Decode Stage 2:")
    sample = cut(stage, "    int key_tile;", "    const int k0 = key_tile")
    prefix = cut(stage, "  const int mid_src", "  for (int tile")
    constants = "\n".join(re.findall(r"constexpr int k(?:MaxKeys|IdxTileKeys|DecodeFilterSplits) = \d+;",src))
    dispatch = cut(src, "bool IndexerTopKDecodeFiltered(", "void Attention(")
    assert dispatch.count("<<<")==5
    dispatch = re.sub(r"<<<.*?>>>", "", dispatch, flags=re.S)
    code = CPP.replace("// @mask",mask).replace("// @constants",constants)
    code = code.replace("// @sample",prefix+sample).replace("// @dispatch",dispatch)
    with tempfile.TemporaryDirectory() as tmp:
        cpp, exe = Path(tmp)/"decode.cpp", Path(tmp)/"decode"
        for a,b in (("", ""),("key_tile = g;", "key_tile = 0;"),
                    ("per_split >= max_per_split)", "per_split > max_per_split)"),
                    ("return h_ov == 0u;", "return true;")):
            if a:
                assert code.count(a)==1
            cpp.write_text(code.replace(a,b) if a else code)
            subprocess.run(["g++","-std=c++20","-O2","-fsanitize=undefined",
                            "-fno-sanitize-recover=all",str(cpp),"-o",str(exe)],check=True,timeout=60)
            result = subprocess.run([str(exe)],capture_output=True,text=True,cwd=tmp,timeout=30)
            if a:
                assert result.returncode and "Assertion" in result.stderr, result.stderr
            else:
                assert not result.returncode, result.stderr
                print(result.stdout.strip())
    print("G80 host geometry verified, 3 mutations detected. Equal GPU scores still required.")


if __name__=="__main__":
    main(Path(sys.argv[1]))
