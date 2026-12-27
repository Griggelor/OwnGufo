"""Dense FP16 Nano index fixture and three matched prefill dispatches."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from lab84 import reuse

once,cut=reuse.once,reuse.cut


def inc(name):
    return (HERE/name).read_text(encoding="utf-8")


def held(src):
    kernel=cut(src,"__global__ __launch_bounds__(kTopKThreads) void ReuseThreshold84(","\n}\n")+"\n}\n"
    new=once(kernel,"ReuseThreshold84(","HeldThreshold85(")
    new=once(new,cut(new,"  ForTopKKeys(sr, n_sample,","  __syncthreads();"),inc("held.inc"))
    new=once(new,cut(new,"  ForTopKKeys(sr, n_sample,","  __syncthreads();"),"""#pragma unroll
  for (int j=0;j<16;++j) {
    const unsigned key=held85[j];
    if ((key & 0xFFF00000u)==prefix)
      atomicAdd(&h_w[(key>>12)&255u],1u);
  }
""")
    new=once(new,cut(new,"  unsigned ord[8];","  __syncthreads();"),"")
    new=once(new,"    // The local range","    const unsigned kept = held85[j<4?j:j+8];\n    // The local range")
    if new.count("ord[j]")!=2 or new.count("sr[")!=1:
        raise ValueError("held source")
    new=new.replace("ord[j]","kept")
    run=cut(src,"bool Reuse84(","\n}\n")+"\n}\n"
    candidate=once(run,"bool Reuse84(","bool Held85(")
    candidate=once(candidate,"  const int n_sample_tiles", "  if(sample!=16384) return false;\n  const int n_sample_tiles")
    candidate=once(candidate,"ReuseThreshold84<<<","HeldThreshold85<<<")
    return once(once(src,kernel,kernel+new),run,run+candidate)


def generate(root,device):
    src=reuse.generate(root,device)
    if device:
        src=held(src)
    else:
        scalar=cut(src,"  constexpr int coordinate[]", "  return acc;")
        src=once(src,scalar,"""  for(int j=0;j<16;++j) {
    const float value=float(b[j]);
    for(int e=0;e<8 && base+2*e<active;++e)
      acc[e]+=float(q[base+2*e][128*h+st*16+j])*value;
  }
""")
        old="int st = axis[h]/16; st <= axis[h]/16;"
        if src.count(old)!=3:
            raise ValueError("fragment coverage")
        src=src.replace(old,"int st=0; st<8;")
        # Host selection uses the same rank statistic, with an explicit
        # register-layout replay for C instead of another read of the sample.
        src=once(src,"      std::vector<float> temp(begin,begin+S);","""      std::vector<float> temp(begin,begin+S);
      std::array<unsigned,8192> kept{};
      if(arm=='C') {
        for(int lane=0;lane<1024;++lane) {
          unsigned held85[16];
          for(int j=0;j<16;++j) held85[j]=OrderedKey(temp[lane+j*1024]);
          for(int j=0;j<8;++j) kept[lane+j*1024]=held85[j<4?j:j+8];
        }
      }""")
        src=once(src,"saved[i]=OrderedKey(begin[","saved[i]=arm=='C'?kept[i]:OrderedKey(begin[")
    src=once(src,"struct Trial {",inc("dense.inc")+"""
struct Trial {
  Oracle85 truth;
  std::vector<int> answer;""")
    src=once(src,":f(fixture)",":truth(first+batch,batch),answer(batch*2048),f(fixture)")
    src=once(src,cut(src,"    f.fill(keys);","    q.upload(); w.upload();")+"    q.upload(); w.upload();",
             "    truth.fill(keys,q,w,rows);")
    src=once(src,"double filter84(bool reuse) {","double filter85(char arm) {\n    const bool reuse=arm!='A';")
    src=once(src,"auto submit = reuse ? Reuse84 : IndexerTopKFiltered;",
             "auto submit = arm=='C' ? Held85 : reuse ? Reuse84 : IndexerTopKFiltered;")
    src=src[:src.index("  // Closed-form independent Top-K")]+cut(src,"  static unsigned reference_key(","  int varied_score(")+cut(src,"  long long validate() const","  void compare(")+inc("compare.inc")
    return src.replace("float(varied_score(t,i))","truth(t,i)").replace("float(varied_score(t,p.y))","truth(t,p.y)")


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("clean",type=Path)
    cli.add_argument("--emit-hip",type=Path)
    cli.add_argument("--sanitize",action="store_true")
    args=cli.parse_args()
    code=generate(args.clean,bool(args.emit_hip))
    if args.emit_hip:
        args.emit_hip.parent.mkdir(parents=True,exist_ok=True)
        args.emit_hip.write_text(code,encoding="utf-8")
        return
    with tempfile.TemporaryDirectory() as work:
        exe=Path(work)/"held"
        flags=["-fsanitize=address,undefined","-fno-sanitize-recover=all","-no-pie"] if args.sanitize else []
        subprocess.run(["g++","-std=c++20","-O3","-march=native","-ffp-contract=off","-fno-strict-aliasing",*flags,
                        "-x","c++","-","-o",exe],input=code,text=True,check=True,timeout=180)
        subprocess.run([exe],check=True,timeout=360)


if __name__=="__main__":
    main()
