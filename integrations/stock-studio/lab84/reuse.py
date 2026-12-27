"""Generate two comparable prefill dispatches from pinned Gufo and G80/G81."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from lab82 import prefill as ref

once, cut = ref.once, ref.cut

RANGES = """
__device__ inline bool InTail84(int block, int pos) {
  const int last=pos & ~15;
  return block >= (last-4096+511)/512 && block < last/512;
}
__device__ inline int Next84(int block, int pos) {
  if(block<8) block+=16;
  if(InTail84(block,pos)) block+=16;
  return block;
}
"""


def safe_sample(sample):
    sample = once(sample,"  const std::size_t step2 = static_cast<std::size_t>(ld_sample) * 2;\n","")
    sample = once(sample,"""    float* sp =
        score + static_cast<std::size_t>(row_base) * ld_sample + g * 16 + ln;
""","")
    for half, index in enumerate(("row_base + 2 * e", "row_base + 16 + 2 * e")):
        sample = once(sample,f"        *sp = total{half}[e];\n      sp += step2;",
                      f"        score[static_cast<std::size_t>({index})*ld_sample+g*16+ln] = total{half}[e];")
    return sample


def transform_filter(src):
    src = once(src,"IndexerScoreMmaFilterKernel(","ReuseFilter84(")
    src = once(src,"    lds_cnt[tid] = 0u;",
               "    lds_cnt[tid] = t0+tid < rows ? split_count[(t0+tid)*16+split] : 0u;")
    src = once(src,"first_k0 = split *","first_k0 = Next84(split,pos0) *")
    src = once(src,"int kb = split; kb < n_kblocks; kb += kFilterSplits",
               "int kb = Next84(split,pos0); kb < n_kblocks; kb = Next84(kb+kFilterSplits,pos0)")
    return once(src,"((kb + kFilterSplits) * kIdxTileKeys","(Next84(kb+kFilterSplits,pos0) * kIdxTileKeys")


def generate(root, hip):
    src = ref.generate(root, hip)
    head = "__global__ __launch_bounds__(256, 3) void IndexerScoreMma"
    # Drop unrelated dense selection kernels. Neither arm performs recovery.
    src = once(src,cut(src,head+"Kernel(", "\n}\n")+"\n}\n","")
    sample = cut(src,head+"SampleKernel(","\n}\n")+"\n}\n"
    src = once(src,sample,RANGES+safe_sample(sample))
    filt = cut(src,head+"FilterKernel(","\n}\n")+"\n}\n"
    src = once(src,filt,filt+transform_filter(filt))
    if hip:
        threshold = cut(src,"__global__ __launch_bounds__(kTopKThreads) void TopKThresholdKernel(","\n}\n")+"\n}\n"
        seed = once(threshold,"TopKThresholdKernel(","ReuseThreshold84(int pos84, int cap84, ")
        seed = once(seed,"const float* __restrict__ score","float* __restrict__ score")
        seed = once(seed,"    cand_count_out[t] = 0u;\n","")
        seed = seed[:-2]+(HERE/"seed.inc").read_text()+"}\n"
        src = once(src,threshold,threshold+seed)
        dispatch = cut(src,"bool IndexerTopKFiltered(","\n}\n")+"\n}\n"
        arm = once(dispatch,"IndexerTopKFiltered(","Reuse84(")
        arm = once(arm,"  if (rows <= 0", "  if (pos0 < 49152 || pos0 >= 131072 || rows<=0 || rows>512 ||\n"
                   "      n_kv != pos0+rows || n_kv > 131072 || scratch_floats > (256u<<18)) return false;\n  if (rows <= 0")
        arm = once(arm, "  auto* hdr =", "  const int pitch84=2*per_split*kFilterSplits;\n  if (pitch84 < sample) return false;\n  auto* hdr =")
        arm = once(arm,"sample_scores, sample);","sample_scores, pitch84);")
        arm = once(arm,"TopKThresholdKernel<<<","ReuseThreshold84<<<")
        arm = once(arm,"sample_scores, sample, sample, k,", "pos0, per_split, sample_scores, pitch84, sample, k,")
        arm = once(arm,"IndexerScoreMmaFilterKernel<<<","ReuseFilter84<<<")
        src = once(src,dispatch,dispatch+arm)
    # Share the same layout, sample, threshold reference and candidate oracle.
    src = src[:src.index("  void filter()")] + (HERE/"trial.inc").read_text() + "\n" + cut(
        src, "  // Closed-form independent Top-K", "  template<class T> void mutate(")
    src = once(src, "  int end;\n  int level", "  int end;\n  bool varied=false;\n  int level")
    src = once(src, "      k[0] = half_bits", """      if (varied) {
        k[0]=half_bits((i*37+i/401)%997);
        k[33]=half_bits((i*49+i/29)%991);
        k[66]=half_bits((i*3+i/11)%113);
        k[127]=half_bits((i*11+i/83)%899);
        continue;
      }
      k[0] = half_bits""")
    src = once(src, "      w.host[t*4+3]=1;", """      w.host[t*4+3]=1;
      if(f.varied) {
        w.host[t*4]=1+t%4;
        w.host[t*4+1]=-2+t%5;
        w.host[t*4+2]=2+t%3;
        w.host[t*4+3]=(t%7)-3;
      }""")
    # CPU references preserve the order of the sample before nth_element.
    src = once(src, "    sample.resize(rows*S);", "    sample.resize(rows*cap*2*splits);")
    return "#include <cstring>\n"+src+(HERE/"main.inc").read_text()


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("clean",type=Path)
    cli.add_argument("--emit-hip",type=Path)
    cli.add_argument("--sanitize",action="store_true")
    args=cli.parse_args()
    code=generate(args.clean, bool(args.emit_hip))
    if args.emit_hip:
        args.emit_hip.parent.mkdir(parents=True,exist_ok=True)
        args.emit_hip.write_text(code, encoding="utf-8")
    else:
        with tempfile.TemporaryDirectory() as work:
            exe=Path(work)/"reuse"
            flags=["-fsanitize=address,undefined","-fno-sanitize-recover=all","-no-pie"] if args.sanitize else []
            subprocess.run(["g++","-std=c++20","-O2","-ffp-contract=off","-fno-strict-aliasing",*flags,
                            "-x","c++","-","-o",exe],input=code,text=True,check=True,timeout=180)
            subprocess.run([exe],check=True,timeout=360)
