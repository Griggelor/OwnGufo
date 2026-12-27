"""Replay the complete held HIP threshold body as cooperative lanes on Linux."""
from pathlib import Path
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import held

once, cut = held.once, held.cut


def source(root):
    # Inline the single device call so every wave operation can suspend.
    gpu=held.generate(root,True)
    pick=cut(gpu, "  std::uint32_t v[8], sum = 0;", "\n}\n")
    code=cut(gpu,"__global__ __launch_bounds__(kTopKThreads) void HeldThreshold85(","\n}\n")
    code=code[code.index("  __shared__"):]
    code=once(code,"    TopKPickBin(hist8[0], s_need, s_bin, s_cnt);",
              "  {\n    auto* hist=hist8[0]; auto &need=s_need,&bin=s_bin,&cnt=s_cnt;\n"+pick+"\n  }")
    if code.count("__syncthreads();")!=12:
        raise ValueError("unexpected barriers")
    kernel = r"""
  struct { int x; } blockIdx{1};
  int ld_sample=32*cap84, k=2048;
  U* cand_count_out=out;
  U* lb_out=out+48;
  U* overflow_out=out+51;
  (void)overflow_out;
""" + code + "\n  (void)s_cnt;\n"
    body=(HERE.parent/"lab84/wave84.cpp").read_text()
    # Double buffer every wave-local shuffle. A fast lane can already enter
    # the next round while a later lane still reads the previous mailbox.
    body=once(body,"mailbox[32]","mailbox[2][32]")
    body=once(body,"int from, width;", "int from, width; int slot=0;")
    body=once(body,"++s.messages; s.mailbox[lane]=value;",
              "slot=(s.messages++/32)%2; s.mailbox[slot][lane]=value;")
    body=once(body,"s.mailbox[from]","s.mailbox[slot][from]")
    body=once(body,"#define __shared__ static",r"""
#define __shfl_up(x,y,z) __shfl(x,std::max(0,lane-(y)),z)
#define __ffs(x) (std::countr_zero(x)+1)
#define __shared__ static""")
    body=once(body,"U s_prefix,U* cand_count_out", "U* out")
    body=once(body,cut(body,"  int t=1, ld_sample=", "\n}\n"),kernel)
    body=once(body,"base,threshold,counts.data()", "base,counts.data()")
    body=once(body,"std::array<U,48>","std::array<U,52>")
    body=once(body,"  const U threshold=OrderedKey(0);",r"""
  std::vector<U> reference;
  for(float f:sample) reference.push_back(OrderedKey(f));
  std::nth_element(reference.begin(),reference.begin()+2047,reference.end(),std::greater<U>());
  const U threshold=reference[2047]&0xfffff000u;""")
    body=once(body,"if(sample[i]>=0)", "if(OrderedKey(sample[i])>=threshold)")
    body=once(body,"float(int(rng()%13)-6);",r"""pattern==2 ? float(int(rng()%13)-6)
            : pattern==3 ? 1.f + float(rng()%8192)*0x1p-22f
            : float(int(rng()%800000)-400000)/1024.f;""")
    body=once(body,"trial(pos,4095,2,++n);","trial(pos,4095,2+(r/16)%3,++n);")
    body=once(body,"p<3;","p<5;")
    body=once(body,cut(body,"  std::shuffle(order.begin()", "  for(auto j:jobs)"),r"""
  for(int barrier=1;barrier<=12;++barrier) {
    std::shuffle(order.begin(),order.end(),rng);
    for(int w:order) {
      int n=0;
      do {
        require(++n<24,"wave failed to reach barrier");
        step(w);
      } while(waves[w].block < barrier*32);
      require(waves[w].block==barrier*32,"barrier divergence");
    }
  }
  for(int w:order) step(w,true);
  require(counts[49]==threshold,"threshold");
  require(counts[48]==poison && counts[50]==poison && counts[51]==poison,"header guard");
""")
    body=once(body,"PASS wave84","PASS wave85")
    return "#include <functional>\n#include <cstdint>\n"+body


def main(root):
    body=source(root)
    with tempfile.TemporaryDirectory() as work:
        dest=Path(work)
        (dest/"ranges84.inc").write_text(held.reuse.RANGES.replace("__device__ ",""))
        exe=dest/"wave"
        for old,new in (("",""),("held85[j<4?j:j+8]","held85[j]"),
                        ("held85[j]=key","held85[j]=key^0x1000u"),
                        ("threadIdx.x+j*1024","threadIdx.x+j*1023"),
                        ("hi84*16,kWave","0,kWave"),("s_bin << 12","s_bin << 11"),
                        ("__syncthreads();","")):
            mutant=body.replace(old,new,1) if old else body
            if old and mutant==body:
                raise ValueError(old)
            flags=["-O1"] if old else ["-O1","-no-pie","-fsanitize=address,undefined","-fno-sanitize-recover=all"]
            subprocess.run(["g++","-x","c++","-std=c++20","-fno-strict-aliasing","-Wall","-Wextra","-Werror",
                            "-Wno-unknown-pragmas",*flags,"-o",exe,"-"],input=mutant,text=True,cwd=dest,check=True)
            result=subprocess.run([exe],cwd=dest,text=True,capture_output=True,timeout=185)
            if old:
                if result.returncode!=2 or "wave check failed" not in result.stderr:
                    raise RuntimeError((old,result.returncode,result.stderr[:200]))
                print(old,result.stderr.strip())
            else:
                result.check_returncode() if not result.stderr else sys.exit(result.stderr)
                print(result.stdout.strip())


if __name__=="__main__":
    main(Path(sys.argv[1]))
