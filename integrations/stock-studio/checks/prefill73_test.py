"""Compile the patched Nano scratch, MTP, indexer and allocation decisions.
Usage: python3 -B checks/prefill73_test.py CLEAN_GUFO
No HIP or model required. Kernel stubs test dispatch and ownership, not GPU math.
"""
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def module(path):
    spec = importlib.util.spec_from_file_location(path.split('/')[0] + "_test", ROOT / path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def harness(src):
    def part(begin, end):
        start = src.index(begin)
        return src[start:src.index(end, start)]

    scratch = part('    if (prefill && !own_routes &&', '    device_bytes = own.bytes();')
    guard = part('  if (sc.saved_bytes &&', '  s.BackMtpRows(mpos0,')
    projection = part('  float* const projection = sc.saved_bytes', '  if (kv_only) {')
    wide = part('  if (wide_scratch_ != nullptr)\n    return true;\n  const bool fits', '\n}')
    index = part('    if (sc.prefill && p0 >= kFilterPromptFrom)', '    } else if (!sc.prefill && FilterDecode')
    dense = part('      if (sc.prefill)\n        sc.dense_rows', '      const std::size_t ld')
    event = part('  // One line per submitted pass.', '\n}')
    reset = part('  if (sc.prefill)\n    sc.dense_rows', '  sc.CopyTokens(stream_, tokens_host')
    return r"""
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <stdexcept>
#include <vector>
#include <memory>
namespace gufo::hip::strict68 { bool strict=true; bool Enabled(){return strict;} }
namespace C { constexpr unsigned kStreams=3, kEmbd=3072, kIdxDim=128, kIdxHeads=4, kIdxTopK=2048; }
constexpr int kLdU=3136, kLdHid=12352, kLdE=3136, kFilterPromptFrom=49152;
int calls=0;
namespace hipk {
enum class Epilogue { kStore };
template<class... Args> bool IndexerTopKFiltered(Args...){return ++calls!=2;}
template<class... Args> void RmsNorm(Args...){}
}
struct Scratch {
  std::size_t saved_bytes{}, dense_rows{}, filtered_rows{}, fallback_rows{};
  bool prefill=true;
  int rows=5632;
  float *mx{}, *mres{}, *streams{}, *hid{}, *xa{}, *iq{}, *iw{};
  int *sel{}, *count{}, score{}, score_floats{};
  std::size_t requested{};
  void Init(bool own_routes) {
    auto R=static_cast<std::size_t>(rows);
    auto Alloc = [&]<class T>(std::size_t n, const char*){
      requested+=sizeof(T)*n; return new T[1];};
""" + scratch + r"""
  }
  ~Scratch(){delete[] mx; delete[] mres;}
};
float* target=nullptr;
void Mm(Scratch&, int, float*, int, float* dst, int, int, hipk::Epilogue){target=dst;}
void follow(Scratch& sc, int rows, bool kv_only) {
  int mtp_eh_proj_=0, st=0, eps=0;
  struct { int attn_norm=0; } b;
""" + guard + projection + r"""
}
bool fits_ok=true, alloc_ok=true;
int attempts=0;
bool WideFits(){return fits_ok;}
bool AllocateWideScratch(){++attempts;return alloc_ok;}
bool prepare(int* wide_scratch_) {
  std::size_t wide_bytes_=1234;
""" + wide + r"""
}
void select_rows(Scratch& sc, int rows, int p0, std::unique_ptr<Scratch>& prefill_scratch_){
  int w_scale=0, st=0;
  struct { int idx=0; } m;
  auto run_dense=[&](int r_begin,int r_end) {
""" + dense + r"""
  };
""" + reset + "  {\n" + index + r"""
    } else {run_dense(0,rows);}
  }
""" + event + r"""
}
int main(){
  using gufo::hip::strict68::strict;
  for (int n : {5632,32768}) {
    for(bool enabled:{false,true}) for(bool prompt:{false,true}) for(bool routed:{false,true}) {
      strict=enabled;
      Scratch s; s.rows=n; s.prefill=prompt;
      s.Init(routed);
      const std::size_t expected=n==5632 ? 141295616 : 822083584;
      const bool borrow=enabled && prompt && !routed;
      assert(s.saved_bytes==(borrow ? expected : 0));
      assert(s.requested==(borrow ? 0 : expected));
      assert((s.mx==nullptr)==borrow && (s.mres==nullptr)==borrow);
      float original=0;
      s.streams=&original;
      for(int k:{1,n-1,n}){
        follow(s,k,true);
        assert(target==(borrow ? &original : s.mx));
      }
      bool refused=false;
      try{follow(s,n,false);}catch(const std::logic_error&){refused=true;}
      assert(refused==borrow);
      refused=false;
      try{follow(s,n+1,true);}catch(const std::logic_error&){refused=true;}
      assert(refused==borrow);
    }
  }
  strict=true;
  int prior=0;
  assert(prepare(&prior) && attempts==0);
  fits_ok=false; assert(!prepare(nullptr) && attempts==0);
  fits_ok=true; alloc_ok=false; assert(!prepare(nullptr) && attempts==1);
  alloc_ok=true; assert(prepare(nullptr) && attempts==2);
  auto resident=std::make_unique<Scratch>();
  auto& s=*resident; s.Init(false);
  std::vector<float> q(1025*512), w(1025*4);
  std::vector<int> sel(1025*2048), count(1025);
  s.iq=q.data();s.iw=w.data();s.sel=sel.data();s.count=count.data();
  select_rows(s,1025,49151,resident);
  assert(calls==0 && s.dense_rows==1025 && !s.filtered_rows && !s.fallback_rows);
  select_rows(s,1025,49152,resident);
  assert(calls==3 && s.dense_rows==512 && s.filtered_rows==513 && s.fallback_rows==512);
  calls=0;
  select_rows(s,513,393216,resident);
  assert(calls==3 && s.dense_rows==256 && s.filtered_rows==257 && s.fallback_rows==256);
  select_rows(s,1,1,resident);
  assert(s.dense_rows==1 && !s.filtered_rows && !s.fallback_rows);
}
"""


def main(clean):
    wave = module("native72/apply.py")
    patch = module("native73/prefill.py")
    base = wave.transform(patch.NANO, (clean / patch.NANO).read_text())
    src = patch.transform(patch.NANO, base)
    assert 'false, &sizing);' in src and 'if (!counted)\n      Check(hipEventCreate' in src
    assert 'if (counted)\n      return;' in src
    body = src.split('void Engine::Pass(', 1)[1].split('\n}', 1)[0]
    assert body.rindex('sc.streams') < body.index('MtpFollow(s, sc, pos0, rows);')
    assert body.index('Head(sc, cp_h_last_') < body.index('MtpFollow(s, sc, pos0, rows);')
    assert 'MtpRows(s, sc, sc.tokens + j0, h, keep - j0, first, nullptr, true);' in src
    assert 'if (p != nullptr)\n        (void)hipFree(p);' in src
    assert 'const int kFilterPromptFrom = 49152;' in src or 'constexpr int kFilterPromptFrom = 49152;' in src
    with tempfile.TemporaryDirectory() as tmp:
        cpp, exe = Path(tmp)/"paths.cpp", Path(tmp)/"paths"
        for mutate in (False, True):
            code = harness(src)
            if mutate:
                code = code.replace('prefill && !own_routes &&', 'prefill &&')
                code = code.replace('void Init(bool own_routes) {', 'void Init(bool own_routes) { (void)own_routes;')
            cpp.write_text(code)
            subprocess.run(['g++','-std=c++20','-Wall','-Wextra','-Werror','-fsanitize=undefined',
                            '-fno-sanitize-recover=all',str(cpp),'-o',str(exe)],check=True)
            run = subprocess.run([str(exe)], cwd=tmp, capture_output=True, text=True)
            if mutate:
                assert run.returncode and 's.saved_bytes==' in run.stderr, run.stderr
            else:
                assert run.returncode == 0, run.stderr
                assert run.stderr.count("event=nano_prefill ") == 4
                assert "wide=0 dense_rows=512 filtered_rows=513 fallback_rows=512" in run.stderr
                for result in ('allocated','failed','denied'):
                    assert run.stderr.count("event=nano_wide result="+result+" bytes=1234") == 1
    print("Nano prefill scratch, ownership, dispatch, fallback, mutation: PASS")


if __name__ == '__main__':
    main(Path(sys.argv[1]))
