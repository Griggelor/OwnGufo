// Device row checkpoint lab. Synthetic append-only rows, not a Gufo session.
// All byte counts are 64-bit. Never touches a model, registers host pages,
// maps a host payload, or writes state to disk.
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <string>
#include <vector>
#include <algorithm>
#ifdef GPU88
#include <hip/hip_runtime.h>
#include <chrono>
#include <thread>
#define BOTH88 __host__ __device__
#else
#define BOTH88
#endif

using Word = std::uint32_t;
using Size = std::uint64_t;
constexpr Size MiB = 1ull << 20;
static_assert(sizeof(std::size_t) == 8);
void require88(bool ok) {
  if (!ok) throw 88;
}

// Each independently growing component occupies one packed slab. Only
// append rows are shared. Non-append state and token IDs are out of scope.
enum class Family { Nano, Qwen };
struct Layout {
  Family family;
  unsigned limit;
  Size rows(unsigned n, int part) const {
    require88(n<=limit && limit<=262144 && (part==0 || part==1));
    if (family==Family::Nano)
      return part ? (n ? n-1ull : 0)*1280 : 10240ull*n;
    return part ? 2560ull*(n/4) : 20480ull*n;
  }
  Size size(unsigned n) const { return rows(n,0)+rows(n,1); }
  Size offset(int part) const { return part ? rows(limit,0) : 0; }
};

struct RowCheckpoints {
  Layout layout;
  Size epoch;
  unsigned tail=0;
  bool valid=true;
  bool covers(Size e, unsigned n) const { return valid && epoch==e && n>0 && n<=tail; }
  // The caller has restored and fenced this exact prefix. A new branch
  // reuses it but discards every handle into the former suffix, even if it
  // later appends to exactly the same position.
  void branch(Size current, unsigned n, Size next) {
    require88(covers(current,n) && next>epoch);
    epoch=next;
    tail=n;
  }
  template<class Copy>
  void append(Size e, unsigned from, unsigned to, Copy&& copy) {
    require88(valid && epoch==e && from==tail && from<to && to<=layout.limit);
    // A failed copy/fence must never publish an incomplete checkpoint.
    valid=false;
    for (int p=0;p<2;++p) {
      auto a=layout.rows(from,p), b=layout.rows(to,p);
      if (a<b) copy(layout.offset(p)+a,b-a);
    }
    tail=to;
    valid=true;
  }
  template<class Copy>
  void restore(Size e, unsigned n, Copy&& copy) const {
    require88(covers(e,n));
    for (int p=0;p<2;++p) {
      auto bytes=layout.rows(n,p);
      if (bytes) copy(layout.offset(p),bytes);
    }
  }
};

BOTH88 Word pattern88(Size i) {
  Word x = static_cast<Word>(i) ^ 0x9E3779B9u;
  x=(x^(x>>16))*0x7feb352du;
  x=(x^(x>>15))*0x846ca68bu;
  return x^(x>>16);
}

void host88() {
  for (auto family:{Family::Nano,Family::Qwen}) {
    Layout l{family,513};
    std::vector<Word> a(l.size(l.limit)/4), b(a.size(),0);
    for(Size i=0;i<a.size();++i) a[i]=pattern88(i);
    RowCheckpoints rows{l,3};
    Size copied=0;
    for(unsigned n:{1u,3u,4u,5u,256u,257u,512u,513u}) {
      rows.append(3,rows.tail,n,[&](Size o,Size bytes){
        require88(o+bytes<=l.size(l.limit));
        std::memcpy(b.data()+o/4,a.data()+o/4,bytes);
        copied+=bytes;
      });
      require88(copied==l.size(n) && !rows.covers(4,n) && !rows.covers(3,n+1));
    }
    require88(a==b);
    std::fill(a.begin(),a.end(),0);
    rows.restore(3,257,[&](Size o,Size bytes){std::memcpy(a.data()+o/4,b.data()+o/4,bytes);});
    for(int p=0;p<2;++p)
      for(Size j=0;j<l.rows(l.limit,p)/4;++j) {
        const Size i=l.offset(p)/4+j;
        require88(a[i]==(j<l.rows(257,p)/4 ? pattern88(i) : 0));
      }
    for(unsigned fault=0;fault<4;++fault) {
      bool rejected=false;
      try {
        if(fault==0) rows.branch(3,257,3);
        if(fault==1) rows.branch(2,257,4);
        if(fault==2) rows.branch(3,514,4);
        if(fault==3) rows.branch(3,257,2);
      } catch(int e) { rejected=e==88; }
      require88(rejected && rows.covers(3,513));
    }
    rows.branch(3,257,4);
    require88(!rows.covers(3,257) && rows.covers(4,257) && !rows.covers(4,258));
    // The branch has zero in the new suffix where the original had pattern.
    rows.append(4,257,513,[&](Size o,Size bytes){
      std::memcpy(b.data()+o/4,a.data()+o/4,bytes);
    });
    require88(a==b && !rows.covers(3,513) && rows.covers(4,513));
    std::fill(a.begin(),a.end(),~Word(0));
    rows.restore(4,513,[&](Size o,Size bytes){std::memcpy(a.data()+o/4,b.data()+o/4,bytes);});
    require88(a==b);
    RowCheckpoints failed{l,4};
    int calls=0;
    try {
      failed.append(4,0,513,[&](Size,Size){if(++calls==2)throw 7;});
    } catch (int error) { require88(error==7); }
    require88(calls==2 && !failed.covers(4,1) && failed.tail==0);
    for(int fault=0;fault<4;++fault) {
      bool rejected=false;
      try {
        auto no_copy=[](Size,Size){throw 1;};
        if(fault==0) rows.restore(2,513,no_copy);
        if(fault==1) rows.append(4,512,513,no_copy);
        if(fault==2) failed.restore(4,1,no_copy);
        if(fault==3) rows.restore(4,514,no_copy);
      } catch(int e) { rejected=e==88; }
      require88(rejected);
    }
  }
  require88((Layout{Family::Qwen,130000}.size(123644)==2611361280ull));
  require88((Layout{Family::Nano,130000}.size(123644)==1424377600ull));
}

#ifdef GPU88
void check88(hipError_t code) { require88(code==hipSuccess); }
struct Device {
  Word* data=nullptr;
  explicit Device(Size bytes) {
    std::size_t avail=0,total=0;
    check88(hipMemGetInfo(&avail,&total));
    require88(avail<=total && avail>=(4096*MiB+bytes+2*MiB));
    check88(hipMalloc(reinterpret_cast<void**>(&data),bytes));
  }
  Device(const Device&)=delete;
  Device& operator=(const Device&)=delete;
  void release(){ if(data){auto* p=data; data=nullptr; check88(hipFree(p));} }
  ~Device(){ if(data) (void)hipFree(data); }
};

// Every word is checked on the GPU. Host receives only the error count.
__global__ void values88(Word* data, Size count, Size start, Word* errors, int mode) {
  for(Size j=blockIdx.x*blockDim.x+threadIdx.x;j<count;j+=gridDim.x*blockDim.x) {
    const auto value=pattern88(start+j);
    if(mode==0) data[j]=value;
    else if(mode==1) data[j]=~value;
    else if(data[j]!=(mode==2?value:~value)) atomicAdd(errors,1u);
  }
}
void values(Device& a, Size offset, Size bytes, Device& errors, int mode) {
  if(bytes==0) return;
  values88<<<2048,256>>>(a.data+offset/4,bytes/4,offset/4,errors.data,mode);
  check88(hipGetLastError());
  check88(hipDeviceSynchronize());
}
Word differences(Device& err) {
  Word n=0;
  check88(hipMemcpy(&n,err.data,sizeof(n),hipMemcpyDeviceToHost));
  return n;
}
using Clock88=std::chrono::steady_clock;
long long micros88(Clock88::time_point t) {
  return std::max(1LL,static_cast<long long>(
        std::chrono::duration_cast<std::chrono::microseconds>(Clock88::now()-t).count()));
}
void run88(Family family) {
  const Layout l{family,130000};
  const char* name=family==Family::Nano ? "nano" : "qwen";
  const Size bytes=l.size(l.limit);
  Device live(bytes), saved(bytes), errors(sizeof(Word));
  require88(saved.data!=live.data);
  check88(hipMemset(errors.data,0,sizeof(Word)));
  values(live,0,bytes,errors,0);
  values(saved,0,bytes,errors,1);
  RowCheckpoints rows{l,42};
  for(unsigned n:{61440u,123644u,130000u}) {
    Size delta=0;
    const unsigned before=rows.tail;
    auto t=Clock88::now();
    rows.append(42,before,n,[&](Size o,Size count){
      check88(hipMemcpy(saved.data+o/4,live.data+o/4,count,hipMemcpyDeviceToDevice));
      check88(hipDeviceSynchronize());
      delta+=count;
    });
    auto capture=micros88(t);
    require88(delta==l.size(n)-l.size(before));
    values(live,0,bytes,errors,1);
    t=Clock88::now();
    rows.restore(42,n,[&](Size o,Size count){
      check88(hipMemcpy(live.data+o/4,saved.data+o/4,count,hipMemcpyDeviceToDevice));
      check88(hipDeviceSynchronize());
    });
    auto restore=micros88(t);
    for(int p=0;p<2;++p) {
      Size used=l.rows(n,p);
      values(live,l.offset(p),used,errors,2);
      values(live,l.offset(p)+used,l.rows(l.limit,p)-used,errors,3);
    }
    require88(differences(errors)==0);
    std::printf("CASE family=%s n=%u delta=%llu rows=%llu capture_us=%lld restore_us=%lld\n",
                name,n,static_cast<unsigned long long>(delta),static_cast<unsigned long long>(l.size(n)),
                capture,restore);
    values(live,0,bytes,errors,0);
  }
  // Recover the older prefix from the full immutable snapshot.
  values(live,0,bytes,errors,1);
  rows.restore(42,61440,[&](Size o, Size count){
    check88(hipMemcpy(live.data+o/4,saved.data+o/4,count,hipMemcpyDeviceToDevice));
    check88(hipDeviceSynchronize());
  });
  for(int p=0;p<2;++p) {
    Size used=l.rows(61440,p);
    values(live,l.offset(p),used,errors,2);
    values(live,l.offset(p)+used,l.rows(l.limit,p)-used,errors,3);
  }
  require88(!rows.covers(43,61440) && differences(errors)==0);
  // Make a divergent continuation in the same live allocation. Previously
  // saved bytes past the new end must never reappear on this branch.
  rows.branch(42,61440,43);
  require88(!rows.covers(42,61440) && !rows.covers(43,123644));
  Size branch_bytes=0;
  rows.append(43,61440,123644,[&](Size o,Size count){
    check88(hipMemcpy(saved.data+o/4,live.data+o/4,count,hipMemcpyDeviceToDevice));
    check88(hipDeviceSynchronize());
    branch_bytes+=count;
  });
  require88(branch_bytes==l.size(123644)-l.size(61440));
  require88(!rows.covers(42,123644) && !rows.covers(43,130000));
  values(live,0,bytes,errors,0);
  for(int p=0;p<2;++p)
    values(live,l.offset(p),l.rows(61440,p),errors,1);
  rows.restore(43,123644,[&](Size o, Size count){
    check88(hipMemcpy(live.data+o/4,saved.data+o/4,count,hipMemcpyDeviceToDevice));
    check88(hipDeviceSynchronize());
  });
  for(int p=0;p<2;++p) {
    auto shared=l.rows(61440,p), end=l.rows(123644,p);
    values(live,l.offset(p),shared,errors,2);
    values(live,l.offset(p)+shared,end-shared,errors,3);
    values(live,l.offset(p)+end,l.rows(l.limit,p)-end,errors,2);
  }
  require88(differences(errors)==0);
  values(live,0,4,errors,1);
  values(live,0,l.rows(61440,0),errors,2);
  require88(differences(errors)==1);
  // Keep the most recent pair visible for several Windows counter samples.
  std::this_thread::sleep_for(std::chrono::milliseconds(1250));
  errors.release(); saved.release(); live.release();
  std::printf("VERIFIED family=%s old=61440 branch=123644 epoch=43 mutations=1\n",name);
}
#endif

int main(int argc,char** argv) try {
  if(argc!=2) return 2;
  host88();
  if(std::string(argv[1])=="--check-install") {std::puts("VRAM88 READY"); return 0;}
#ifdef GPU88
  if(std::string(argv[1])!="--run-gfx1151") return 2;
  check88(hipSetDevice(0));
  hipDeviceProp_t prop{};
  check88(hipGetDeviceProperties(&prop,0));
  const std::string arch(prop.gcnArchName);
  require88(arch.substr(0,arch.find(':'))=="gfx1151" && prop.warpSize==32);
  run88(Family::Nano);
  run88(Family::Qwen);
  std::puts("PASS vram88 gfx1151 wave=32 d2d=1 host_payload=0");
  return 0;
#else
  return 2;
#endif
} catch(...) {return 1;}
