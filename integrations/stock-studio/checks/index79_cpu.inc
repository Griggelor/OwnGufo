// CPU scaffolding. Marked regions are inserted from the integrated overlay.
#include <algorithm>
#include <array>
#include <bit>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <string>
#include <vector>
using std::min;
using __half = _Float16;
using hipStream_t = int;
using v16h = std::array<__half,16>;
using v8f = std::array<float,8>;
struct float4 {float x,y,z,w;};
struct uint2 {std::uint32_t x,y;};
struct Dim {int x,y;};
Dim threadIdx{}, blockIdx{};
constexpr int kIdxDim=128, kIdxHeads=4, kWave=32, kIdxTileKeys=512,
              kIdxQStride=520, kMaxKeys=2048, kDecodeFilterSplits=64;
#define __device__
#define __global__
#define __forceinline__ inline
#define __shared__ static
#define __launch_bounds__(...)
#define __syncthreads() if(staging) return
#define __ballot(x) (x)
bool staging, strict, corrupt_prefix, corrupt_tile, corrupt_candidate;
namespace gufo::hip::strict68 { bool Enabled(){return strict;} }
std::uint32_t selected[8][530];
auto OrderedKey(float f) {
  auto u=std::bit_cast<std::uint32_t>(f);
  return (u>>31) ? ~u : (u | 0x80000000u);
}
float __uint_as_float(std::uint32_t u){return std::bit_cast<float>(u);}
template<int N>
v8f mma(const __half (&q)[N][520], const v16h& a, const v16h& b,
        v8f acc, int h, int st, int ln, int hi) {
  int col=128*h+16*st;
  for(int j=0;j<16;++j) assert(a[j]==q[ln%N][col+j]);
  for(int e=0;e<N/2;++e)
    for(int j=0;j<16;++j)
      acc[e]+=float(q[2*e+hi][col+j])*float(b[j]);
  return acc;
}
// @tree
namespace gpu {
// @stages
}
int tile, syncs;
template<int N, class... A> void IndexerScoreDecodeMmaKernel(A...){tile=N;}
template<int N, class... A> void IndexerScoreDecodeMmaFilterKernel(A...){tile=N;}
template<class... A> void IndexerScoreDecodeSampleKernel(A...){}
template<class... A> void TopKThresholdKernel(A...){}
template<int N,class... A> void TopKCandKernel(A...){}
constexpr int hipSuccess=0, hipMemcpyDeviceToHost=0;
template<class... A> int hipMemcpyAsync(A...){return 0;}
int hipStreamSynchronize(int){++syncs;return 0;}
// @dispatch

void decode() {
  float q[8*512], w[8*4], out[8*532];
  __half keys[530*128];
  std::uint32_t lb[8], counts[512], ov=0;
  static float scratch[1<<22];
  for(int i=0;i<8*512;++i) q[i]=float((i*41)%29-14);
  for(int i=0;i<8*4;++i) w[i]=float((i*7)%11-5);
  for(int i=0;i<530*128;++i) keys[i]=__half(i%17-8);
  for(int i=0;i<8;++i) lb[i]=OrderedKey(float(i-3));
  for(bool enabled:{false,true}) {
    strict=enabled;
    for(int rows=1;rows<=9;++rows) {
      tile=0;
      IndexerScores(0,q,w,1,keys,512,500,rows,out,532,0);
      assert(tile==(!strict||rows>4?8:rows>2?4:2));
      if(rows==9) continue;
      int dense=tile;
      tile=0;
      if(rows>=3) {
        assert(IndexerTopKDecodeFiltered(0,q,w,1,keys,65536+rows,65536,rows,2048,
                                        scratch,1<<22,nullptr,nullptr,0));
        assert(tile==(strict&&rows<=4?4:8));
      }
      int filtered=tile;
      for(int p0:{0,13,505,512,522}) for(int tree:{0,1,2}) {
        int n=p0+rows;
        std::fill_n(out,8*532,1234567.f);
        for(auto& row:selected) std::fill_n(row,530,0u);
        for(int by=0;by*512<n;++by) {
          blockIdx={0,by};
          for(staging=true;;staging=false) {
            for(threadIdx.x=0;threadIdx.x<256;++threadIdx.x) {
              auto run=[&]<int N>() {
                gpu::IndexerScoreDecodeMmaKernel<N>(q,w,1,keys,n,p0,rows,out,532,tree);
              };
              if(dense==2) run.template operator()<2>();
              else if(dense==4) run.template operator()<4>();
              else run.template operator()<8>();
              if(filtered) {
                auto filter=[&]<int N>() {
                  gpu::IndexerScoreDecodeMmaFilterKernel<N>(
                      q,w,1,keys,n,p0,rows,lb,nullptr,512,counts,&ov,tree);
                };
                if(filtered==4) filter.template operator()<4>();
                else filter.template operator()<8>();
              }
            }
            if(!staging) break;
          }
        }
        for(int t=0;t<rows;++t) {
          for(int key=0;key<n;++key) {
            float sum=0;
            for(int h=0;h<4;++h) {
              float dot=0;
              for(int j=0;j<128;++j) dot+=q[t*512+h*128+j]*float(keys[key*128+j]);
              sum+=std::max(dot,0.f)*w[t*4+h];
            }
            if(key>p0+t || (tree && t==3 && (key==p0+2 || (tree==1 && key==p0+1))))
              sum=-INFINITY;
            assert(out[t*532+key]==sum);
            if(filtered)
              assert(selected[t][key]==(sum>=float(t-3)?OrderedKey(sum):0u));
          }
          assert(out[t*532+n]==1234567.f);
        }
      }
    }
  }
  assert(syncs==0);
  tile=0;
  for(int r:{0,1,9})
    assert(!IndexerTopKDecodeFiltered(0,q,w,1,keys,65536,65536,r,2048,scratch,
                                    r==1?100:1<<22,nullptr,nullptr,0));
  assert(tile==0);
}

namespace C {constexpr unsigned kIdxTopK=2048, kIdxHeads=4, kIdxDim=128;}
struct Scratch {
  bool prefill=true;
  std::size_t score_floats{},dense_rows{},identity_rows{};
  float *iq,*iw,*score;
  int *sel,*count,tree_mode=0;
} sc;
int first,stop,origin,submitted;
namespace hipk {
void IndexerScoresMma(int,const float* q,float* w,int,int,int kv,int p,int nr,float* score,int ld) {
  assert(p==origin+first && nr==stop-first && kv==origin+stop);
  assert(q==sc.iq+512*first && w==sc.iw+4*first);
  assert(score==sc.score+(first-submitted)*ld);
}
void IndexerScores(int,const float*,float*,int,int,int,int,int,float*,int,int){assert(!sc.prefill);}
int TopKScratchBytes(int,int){return 0;}
void TopK(int,float* score,int,int p,int nr,unsigned,int* sel,int* count,void*) {
  assert(p==origin+submitted && nr==stop-submitted && score==sc.score);
  assert(sel==sc.sel+submitted*2048 && count==sc.count+submitted);
}
}
void prefill() {
  int st=0,w_scale=1;
  struct {int idx;} m{};
  static float iq[2050*512],iw[2050*4],scores[2050*2052];
  static int sel[2050*2048],count[2050];
  sc.iq=iq;sc.iw=iw;sc.sel=sel;sc.count=count;sc.score=scores;
  for(bool enabled:{true,false}) for(bool prompt:{true,false})
    for(int p0:{0,100,2039,2046,2047,2048,2049,49152,129000}) for(int r0:{0,1,7}) {
      strict=enabled; sc.prefill=prompt;
      origin=p0;submitted=r0;
      stop=p0==0?2049:r0+9;
      std::size_t n_kv=p0+stop;
      sc.score_floats=(stop-r0)*((n_kv+3u)&~std::size_t{3});
      first=r0;
      while(prompt && strict && first<stop && p0+first+1<=2048) ++first;
      sc.dense_rows=sc.identity_rows=0;
      // @dense
      run_dense(r0,stop);
      assert(sc.identity_rows==std::size_t(first-r0));
      assert(sc.dense_rows==std::size_t(prompt?stop-r0:0));
    }
}

template<int kSplits>
void candidates(int total_n) {
  constexpr int kBatch=16,kTopKThreads=1024;
  int first[kSplits],per_split=total_n,reads=0;
  std::vector<uint2> storage(kSplits*per_split);
  struct Reader {
    const uint2* ptr; int& reads;
    uint2 operator[](size_t i) const {++reads;return ptr[i];}
  } lists{storage.data(),reads};
  // Empty intermediate lists, a long last list and ties.
  for(int i=0;i<kSplits;++i) first[i]=(i/3)*75;
  for(int i=0;i<total_n;++i) {
    auto sp=std::upper_bound(first,first+kSplits,i)-first-1;
    storage[sp*per_split+i-first[sp]]={unsigned(i%3),unsigned(i)};
  }
  for(threadIdx.x=0;threadIdx.x<1024;++threadIdx.x) {
    // @iterator
    for(int pass=0;pass<5;++pass) {
      int next=threadIdx.x;
      for_each([&](int i,unsigned k){assert(i==next && k==unsigned(i%3)); next+=1024;});
      assert(next>=total_n && next<total_n+1024);
    }
  }
  assert(reads==(total_n<=16384?16384:5*((total_n+16383)/16384)*16384));
}
int main(int argc,char** argv){
  std::string mode=argv[1];
  corrupt_prefix=mode=="prefix";corrupt_tile=mode=="tile";corrupt_candidate=mode=="candidate";
  if(!corrupt_tile && !corrupt_candidate) prefill();
  if(!corrupt_tile) for(int n:{2048,16383,16384,16385,32769}) {candidates<16>(n); candidates<64>(n);}
  decode();
}
