#include <algorithm>
#include <array>
#include <chrono>
#include <cstdio>
#include <numeric>
#include <stdexcept>
#include <string>
#include <vector>

constexpr int N=262144, K=3072, LD=3328, M=2048, Groups=128, Take=16;
void need(bool ok,const char* why) { if(!ok) throw std::runtime_error(why); }

// Three adversarial families plus one dense query. A token at rank
// 32 in the sign approximation wins on a column absent from that head.
__host__ __device__ int rank86(int row,int group) {
  if(group==0) return row-1000;
  if(group==1) return row%128==0 ? row/128-32 : -1;
  return row%128==row/128 ? row/128-64 : -1;
}
__host__ __device__ int scale86(int row) {
  for(int g=0;g<3;++g)
    if(unsigned(rank86(row,g))<32u) return 2;
  return row%4==1 ? 1 : 2;
}
__host__ __device__ int weight86(int row,int c) {
  const int j=(c/2)%512, g=c/1024, r=rank86(row,g);
  if(c&1) return j==0 && r==31 ? 100 : 0;
  if(r>=0 && r<32) return j<r ? -1 : 1;
  unsigned v=unsigned(row)*0x9e3779b9u+unsigned(c)*0x85ebca6bu;
  v=(v^(v>>16))*0x7feb352du;
  return ((v^(v>>15))&1) ? 1 : -1;
}
int coef86(int p,int c) {
  if(p==3) return (c*17+3)%11-5;
  return c/1024==p ? 1 : 0;
}
int mapped86(int arm,int slot) {
  if(arm==0) return ordered86::SignRow(slot,N);
  if(arm==1) return interleaved86::SignRow(slot,N);
  return skew86::SignRow(slot,N);
}
int inverse86(int arm,int row) {
  if(arm==0) return row;
  const int group=arm==1 ? row%128 : (row%128)^((row/128)%128);
  return group*2048+row/128;
}

struct Oracle {
  std::vector<int> scores,exact;
  int winner;
  explicit Oracle(int p):scores(N),exact(N) {
    // Kept weights have magnitude 1 or 2 per row. The input is scaled
    // by 1/64. Every partial sum is exactly representable in binary32.
    for(int row=0;row<N;++row) {
      int first=p==3?0:p*1024, end=p==3?K:first+1024;
      int v=0;
      for(int c=first;c<end;c+=2) v+=weight86(row,c)*coef86(p,c);
      scores[row]=v*scale86(row);
      for(int c=1;c<K;c+=1024) v+=weight86(row,c)*coef86(p,c);
      exact[row]=v*scale86(row);
    }
    winner=int(std::max_element(exact.begin(),exact.end())-exact.begin());
    if(p<3) need(winner==std::array<int,3>{1031,8064,12255}[p],"full argmax");
  }
  std::vector<int> reference(int arm) const {
    // Group actual token IDs by inverse mapping. Ties use the slot order.
    std::array<std::vector<int>,Groups> bins;
    for(int i=0;i<N;++i) bins[inverse86(arm,i)/2048].push_back(i);
    std::vector<int> ids;
    for(auto& bin:bins) {
      need(bin.size()==2048,"bin size");
      std::partial_sort(bin.begin(),bin.begin()+Take,bin.end(),[&](int a,int b) {
        return scores[a]!=scores[b] ? scores[a]>scores[b] : inverse86(arm,a)<inverse86(arm,b);
      });
      ids.insert(ids.end(),bin.begin(),bin.begin()+Take);
    }
    return ids;
  }
  std::vector<int> replay(int arm) const {
    // Independently sweep the device layout and repeat the max removal.
    std::vector<int> ids;
    for(int base=0;base<N;base+=2048) {
      std::array<int,2048> values;
      for(int j=0;j<2048;++j) values[j]=scores[mapped86(arm,base+j)];
      for(int r=0;r<Take;++r) {
        const auto best=std::max_element(values.begin(),values.end());
        ids.push_back(mapped86(arm,base+int(best-values.begin())));
        *best=-1000000;
      }
    }
    return ids;
  }
  int top(const std::vector<int>& ids) const {
    return *std::max_element(ids.begin(),ids.end(),[&](int a,int b){return exact[a]<exact[b];});
  }
};

#ifdef DEVICE86
void check86(hipError_t err) { need(err==hipSuccess,"HIP error"); }
template<class T> struct Device86 {
  T* ptr{};
  explicit Device86(std::size_t n) { check86(hipMalloc(reinterpret_cast<void**>(&ptr),sizeof(T)*n)); }
  Device86(const Device86&)=delete;
  ~Device86() { if(hipFree(ptr)!=hipSuccess) std::terminate(); }
  void upload(const T* src,int n) { check86(hipMemcpy(ptr,src,n*sizeof(T),hipMemcpyHostToDevice)); }
  void read(T* dst,int n) const { check86(hipMemcpy(dst,ptr,n*sizeof(T),hipMemcpyDeviceToHost)); }
};
__global__ void Fill86(std::int8_t* qs,__half* d) {
  const int row=blockIdx.x;
  for(int c=threadIdx.x;c<LD;c+=256)
    qs[row*LD+c]=static_cast<std::int8_t>(c<K?weight86(row,c):99);
  if(threadIdx.x<K/32) d[row*(K/32)+threadIdx.x]=__float2half(float(scale86(row)));
}
struct Trial86 {
  Device86<std::int8_t> qs{N*LD};
  Device86<__half> d{N*(K/32)};
  Device86<int> dims{kSignDims},ids{M},token{1};
  Device86<float> x{K},y{M},prob{1},scales{3*N};
  Device86<std::uint32_t> bits{3*N*(kSignDims/32)};
  Q8Matrix output{qs.ptr,d.ptr,N,K,LD};
  SignMatrix sketches[3];
  Trial86() {
    Fill86<<<N,256>>>(qs.ptr,d.ptr);
    std::vector<int> index(kSignDims);
    for(int j=0;j<kSignDims;++j) index[j]=2*j;
    dims.upload(index.data(),kSignDims);
    for(int a=0;a<3;++a) {
      auto build=a==0?ordered86::BuildSignMatrix:a==1?interleaved86::BuildSignMatrix:skew86::BuildSignMatrix;
      auto* b=bits.ptr+a*N*(kSignDims/32);
      auto* s=scales.ptr+a*N;
      build(nullptr,output,dims.ptr,b,s);
      sketches[a]={b,s,dims.ptr,N};
      check86(hipGetLastError());
      check86(hipDeviceSynchronize());
      std::vector<float> got(N);
      check86(hipMemcpy(got.data(),s,N*sizeof(float),hipMemcpyDeviceToHost));
      for(int slot=0;slot<N;++slot)
        need(got[slot]==scale86(mapped86(a,slot)),"scale drift");
    }
  }
  void query(int p) {
    std::vector<float> input(K);
    for(int c=0;c<K;++c) input[c]=float(coef86(p,c))/64.f;
    x.upload(input.data(),K);
  }
  double run(int a,const Oracle& oracle,const std::vector<int>& ref,int winner) {
    auto shortlist=a==0?ordered86::SignScoresChunkTop:a==1?interleaved86::SignScoresChunkTop:skew86::SignScoresChunkTop;
    check86(hipMemset(ids.ptr,0,M*sizeof(int)));
    check86(hipMemset(y.ptr,0xff,M*sizeof(float)));
    check86(hipMemset(token.ptr,0xff,sizeof(int)));
    check86(hipMemset(prob.ptr,0xff,sizeof(float)));
    check86(hipDeviceSynchronize());
    auto start=std::chrono::steady_clock::now();
    shortlist(nullptr,sketches[a],x.ptr,Take,ids.ptr);
    ordered86::GatherGemvQ8(nullptr,output,ids.ptr,M,x.ptr,y.ptr);
    ordered86::ShortlistPick(nullptr,y.ptr,ids.ptr,M,token.ptr,prob.ptr);
    check86(hipGetLastError());
    check86(hipDeviceSynchronize());
    auto stop=std::chrono::steady_clock::now();
    std::vector<int> got(M);
    std::vector<float> logits(M);
    int pick=-1;
    float chance=0;
    ids.read(got.data(),M); y.read(logits.data(),M);
    token.read(&pick,1); prob.read(&chance,1);
    need(got==ref && pick==winner,"pick drift");
    double total=0;
    for(int j=0;j<M;++j) {
      need(logits[j]==float(oracle.exact[ref[j]])/64.f,"logit drift");
      total+=std::exp(double(oracle.exact[ref[j]]-oracle.exact[winner])/64.);
    }
    need(std::isfinite(chance) && std::abs(chance*total-1.)<2e-5,"probability drift");
    return std::chrono::duration<double,std::micro>(stop-start).count();
  }
};
#endif

int main(int argc,char** argv) try {
#ifdef DEVICE86
  if(argc==2 && std::string(argv[1])=="--check-install") { std::puts("SHORT86 READY"); return 0; }
  if(argc!=2 || std::string(argv[1])!="--run-gfx1151") return 2;
  check86(hipSetDevice(0));
  hipDeviceProp_t prop{};
  check86(hipGetDeviceProperties(&prop,0));
  const std::string arch(prop.gcnArchName);
  need(arch.substr(0,arch.find(':'))=="gfx1151" && prop.warpSize==32,"architecture");
  const char* mode="gfx1151";
  Trial86 gpu;
#else
  if(argc!=1) return 2;
  const char* mode="cpu";
#endif
  for(int a=0;a<3;++a)
    for(int slot=0;slot<N;++slot) {
      int row=mapped86(a,slot);
      need(row>=0 && row<N && inverse86(a,row)==slot,"mapping");
    }
  for(int p=0;p<4;++p) {
    Oracle oracle(p);
    std::vector<int> refs[3];
    int picks[3];
    for(int a=0;a<3;++a) {
      refs[a]=oracle.reference(a);
      need(oracle.replay(a)==refs[a],"shortlist drift");
      picks[a]=oracle.top(refs[a]);
      constexpr int full[]={1031,8064,12255,12255};
      constexpr int miss[]={1000,4096,8256,215596};
      need(oracle.winner==full[p] && picks[a]==((a==p || p==3)?miss[p]:full[p]),
           "collision control");
    }
#ifdef DEVICE86
    gpu.query(p);
    const std::string runs="ABCABCCBA";
#else
    const std::string runs="ABC";
#endif
    for(int j=0;j<int(runs.size());++j) {
      const int a=runs[j]-'A';
      double us=0;
#ifdef DEVICE86
      us=gpu.run(a,oracle,refs[a],picks[a]);
      if(j<3) continue;
#endif
      std::printf("CASE p=%d arm=%c full=%d draft=%d us=%.3f\n",p,runs[j],oracle.winner,picks[a],us);
    }
  }
  std::printf("PASS short86 mode=%s vocab=262144 dim=3072 reference_ids=24576\n",mode);
  return 0;
} catch(const std::exception& e) {
  std::fprintf(stderr,"FAIL short86 %s\n",e.what());return 1;
}
