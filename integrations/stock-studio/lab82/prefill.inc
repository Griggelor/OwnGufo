v8f scalar(const _Float16 q[32][520], int active, int base, int h, int st, const v16h& b, v8f acc) {
  constexpr int coordinate[] = {0, 33, 66, 127};
  int j = coordinate[h];
  for (int e = 0; e < 8 && base + 2*e < active; ++e)
    acc[e] += float(q[base + 2*e][128*h+j]) * float(b[j - 16*st]);
  return acc;
}
#endif
constexpr int axis[] = {0, 33, 66, 127};
// @kernels
#include <chrono>


void require(bool ok, const char* message) {
  if (!ok) throw std::runtime_error(message);
}

// Synthetic integer scores. Split zero owns exactly 4096 high keys before
// removing zero, one or two of them. A rising tail outranks every tie.
struct Fixture {
  int end;
  int level(int row) const { return 8 + row%31; }
  int dropped(int row) const {
    int t = row - (end - (end == 65536 ? 512 : 33));
    if (end == 65536) return t == 33 ? 0 : 1 + t%2;
    if (end == 130000) return t == 0 || t == 1 || t == 16 || t >= 31 ? 0 : 1;
    return 1;
  }
  int score(int i, int row) const {
    if (i >= end-512) return 64 + i-(end-512);
    if (i < dropped(row)) return level(row)-1;
    if (i < 4096 || (i < 65536 && (i/512)%16 == 0)) return level(row);
    return 0;
  }
  void fill(Buffer<std::uint16_t>& data) const {
    for (int i=0; i<int(data.host.size()/128); ++i) {
      auto* k = data.host.data()+i*128;
      k[0] = half_bits(i<4096 || (i<8*8192 && i%8192<512));
      k[33] = half_bits(i==0);
      k[66] = half_bits(i==1);
      k[127] = half_bits(std::max(0, i-(end-512)+64) * int(i>=end-512));
    }
    data.upload();
  }
};

constexpr int words = (256<<20)/4;
constexpr int slot = 127;
constexpr int flag_at = 16383;
constexpr int poison = -1234567;
struct Totals {
  int rows{}, overflow{}, fallback{}, selective{}, mutations{};
  long long candidates{};
} totals;

#ifndef DEVICE_TEST
template<class Kernel> void sweep(int rows, int blocks, Kernel kernel) {
  for (blockIdx.x=0; blockIdx.x<(rows+31)/32; ++blockIdx.x)
    for (blockIdx.y=0; blockIdx.y<blocks; ++blockIdx.y)
      for (bool init : {true,false}) {
        staging=init;
        for (threadIdx.x=0; threadIdx.x<256; ++threadIdx.x) kernel();
      }
}

void select_cpu(std::vector<uint2>& list, int* dest) {
  require(list.size()>=kMaxKeys,"short selection");
  std::partial_sort(list.begin(),list.begin()+kMaxKeys,list.end(),[](uint2 a,uint2 b){
    return a.x==b.x ? a.y<b.y : a.x>b.x;
  });
  for (int j=0; j<kMaxKeys; ++j) dest[j]=int(list[j].y);
  std::sort(dest,dest+kMaxKeys);
}
#endif

struct Trial {
  Fixture f;
  int pos, rows, end, size, cap, ld;
  Buffer<std::uint16_t> keys;
  Buffer<float> q,w;
  Buffer<int> ids,count;
  std::vector<unsigned> header;
  std::vector<uint2> cand;
#ifdef DEVICE_TEST
  float* scratch{};
#else
  std::vector<float> sample;
#endif
  Trial(Fixture fixture, int first, int batch, int space)
      :f(fixture),pos(first),rows(batch),end(pos+rows),size(space),
       cap((size-header_words)/(2*rows*splits)),ld((end+3)&~3),
       keys(end*128),q(rows*512),w(rows*4),ids(rows*kMaxKeys),count(rows),
       header(header_words),cand(rows*splits*cap) {
    require(pos>=49152 && end<=f.end && end<=131072 && cap>=512 && size<=words,"geometry");
    require(size>=ld && size>=header_words+rows*S,"scratch");
    f.fill(keys);
    for (int t=0; t<rows; ++t) {
      for (int h=0; h<4; ++h) q.host[t*512+h*128+axis[h]]=1;
      int row=pos+t;
      w.host[t*4]=float(f.level(row));
      w.host[t*4+1]=f.dropped(row)>0 ? -1.f : 0.f;
      w.host[t*4+2]=f.dropped(row)>1 ? -1.f : 0.f;
      w.host[t*4+3]=1;
    }
    q.upload(); w.upload();
#ifdef DEVICE_TEST
    check(hipMalloc(reinterpret_cast<void**>(&scratch),sizeof(float)*size));
#else
    sample.resize(rows*S);
#endif
  }
  ~Trial() {
#ifdef DEVICE_TEST
    if (hipFree(scratch)!=hipSuccess) std::terminate();
#endif
  }

  void filter() {
    std::fill(ids.host.begin(),ids.host.end(),poison);
    std::fill(count.host.begin(),count.host.end(),poison);
    ids.upload(); count.upload();
    const auto* k=reinterpret_cast<const __half*>(keys.ptr);
#ifdef DEVICE_TEST
    static_assert(kFilterStart80 + slot == flag_at);
    check(hipMemset(scratch,0xa5,sizeof(float)*size));
    FilterSlot80 task{slot};
    bool submitted=IndexerTopKFiltered(nullptr,q.ptr,w.ptr,1,k,end,pos,rows,kMaxKeys,
                                      scratch,size,ids.ptr,count.ptr,&task);
    check(task.error);
    require(submitted,"unexpected rejection");
    check(hipDeviceSynchronize());
    check(hipMemcpy(header.data(),scratch,header.size()*sizeof(unsigned),hipMemcpyDeviceToHost));
    check(hipMemcpy(cand.data(),scratch+header_words,cand.size()*sizeof(uint2),hipMemcpyDeviceToHost));
    ids.read(); count.read();
#else
    std::fill(header.begin(),header.end(),0xa5a5a5a5u);
    auto* used=header.data()+1024;
    auto* flag=header.data()+flag_at;
    *flag=0;
    sweep(rows,S/512,[&]{
      IndexerScoreMmaSampleKernel(q.ptr,w.ptr,1,k,pos/16,S/16,rows,sample.data(),S);
    });
    for (int t=0; t<rows; ++t) {
      auto p=sample.begin()+t*S;
      std::nth_element(p,p+kMaxKeys-1,p+S,std::greater<float>());
      header[t]=OrderedKey(p[kMaxKeys-1]) & 0xfffff000u;
    }
    sweep(rows,splits,[&]{
      IndexerScoreMmaFilterKernel(q.ptr,w.ptr,1,k,end,pos,rows,header.data(),cand.data(),
                                  cap,used,flag);
    });
    std::vector<uint2> list;
    for (int t=0; t<rows; ++t) {
      list.clear();
      bool bad=false;
      for (int sp=t*splits; sp<(t+1)*splits; ++sp) {
        if (used[sp]>unsigned(cap)) { bad=true; break; }
        auto p=cand.begin()+sp*cap;
        list.insert(list.end(),p,p+used[sp]);
      }
      if (bad || list.size()<kMaxKeys) {
        *flag=1; count.ptr[t]=0;
      } else {
        select_cpu(list,ids.ptr+t*kMaxKeys);
        count.ptr[t]=kMaxKeys;
      }
    }
#endif
  }

  void dense(int first,int stop) {
    require(first>=0 && first<stop && stop<=rows,"dense range");
    const auto* k=reinterpret_cast<const __half*>(keys.ptr);
    const int chunk=size/ld;
    for (int a=first; a<stop; a+=chunk) {
      int n=std::min(chunk,stop-a), start=pos+a, kv=start+n;
      float* query=q.ptr+a*512;
      float* weights=w.ptr+a*4;
      auto* out=ids.ptr+a*kMaxKeys;
      auto* lengths=count.ptr+a;
#ifdef DEVICE_TEST
      IndexerScoreMmaKernel<<<dim3(Blocks(n,32),Blocks(kv,512)),256>>>(
          query,weights,1,k,kv,start,n,scratch,ld);
      check(hipGetLastError());
      if (n<=8 && std::size_t(size-n*ld)*4>=sizeof(TopKSplitScratch)*n) {
        auto* work=reinterpret_cast<TopKSplitScratch*>(scratch+n*ld);
        dim3 grid(kTopKSplits,n);
        TopKSplitHistKernel<<<grid,kTopKSplitThreads>>>(scratch,ld,start,work);
        check(hipGetLastError());
        TopKSplitPickKernel<<<n,kTopKThreads>>>(kMaxKeys,work);
        check(hipGetLastError());
        TopKSplitCollectKernel<<<grid,kTopKSplitThreads>>>(scratch,ld,start,work);
        check(hipGetLastError());
        TopKSplitFinishKernel<<<n,kTopKThreads>>>(scratch,ld,start,kMaxKeys,out,lengths,work);
        check(hipGetLastError());
      } else {
        TopKKernel<<<n,kTopKThreads>>>(scratch,ld,start,kMaxKeys,out,lengths);
        check(hipGetLastError());
      }
#else
      std::vector<float> full(n*ld,9999.f);
      sweep(n,(kv+511)/512,[&]{
        IndexerScoreMmaKernel(query,weights,1,k,kv,start,n,full.data(),ld);
      });
      std::vector<uint2> list;
      for (int t=0; t<n; ++t) {
        list.clear();
        for (int j=0; j<=start+t; ++j) list.push_back({OrderedKey(full[t*ld+j]),unsigned(j)});
        select_cpu(list,out+t*kMaxKeys);
        lengths[t]=kMaxKeys;
      }
#endif
    }
  }

  // G80 publishes a row-local zero on failure. Replay contiguous failed
  // ranges only. The extra count copy belongs inside the measurement.
  int recover(bool selective) {
    if (!selective) { dense(0,rows); return rows; }
    count.read();
    int work=0;
    for (int i=0; i<rows;) {
      if (count.host[i]==kMaxKeys) { ++i; continue; }
      require(count.host[i]==0,"invalid count");
      int begin=i++;
      while (i<rows && count.host[i]==0) ++i;
      dense(begin,i);
      work+=i-begin;
    }
    require(work>0,"flag without failed row");
    return work;
  }

  // Closed-form independent Top-K. The latest causal peaks win outright.
  // Lower indices win all remaining places among equal-score keys.
  void verify_ids(int t) const {
    int row=pos+t, peaks=row-(f.end-512)+1;
    require(peaks>=1 && peaks<=512 && count.host[t]==kMaxKeys,"selection count");
    for (int j=0; j<kMaxKeys; ++j) {
      int id=j<kMaxKeys-peaks ? j+f.dropped(row) : row-(kMaxKeys-1-j);
      require(ids.host[t*kMaxKeys+j]==id,"top IDs");
    }
  }

  int inspect(long long& candidates) const {
    int failed=0;
    require(header[flag_at-1]==0xa5a5a5a5u,"neighbour flag");
    std::vector<int> seen(end,-1);
    for (int t=0; t<rows; ++t) {
      int row=pos+t, level=f.level(row);
      // The first 4096 samples contain at least 4094 ties and there
      // are fewer than 2048 peaks in the entire input.
      require(header[t]==(std::bit_cast<unsigned>(float(level))|0x80000000u),"threshold");
      unsigned expected[splits]{};
      for (int i=0; i<=row; ++i)
        if (f.score(i,row)>=level) ++expected[(i/512)%splits];
      bool overflow=false;
      for (int sp=0; sp<splits; ++sp) {
        int s=t*splits+sp;
        require(header[1024+s]==expected[sp],"split count");
        overflow|=expected[sp]>unsigned(cap);
        unsigned len=std::min(expected[sp],unsigned(cap));
        for (unsigned j=0; j<len; ++j) {
          auto entry=cand[s*cap+j];
          require(entry.y<=unsigned(row),"future");
          int i=int(entry.y);
          require((i/512)%splits==sp && seen[i]!=t,"split or duplicate");
          seen[i]=t;
          int value=f.score(i,row);
          require(value>=level && entry.x==(std::bit_cast<unsigned>(float(value))|0x80000000u),
                  "candidate score");
        }
        candidates+=len;
      }
      require(header[1024+t*splits]==unsigned(4096-f.dropped(row)),"split zero");
      if (overflow) {
        ++failed;
        require(count.host[t]==0,"overflow count");
        for (int j=0; j<kMaxKeys; ++j) require(ids.host[t*kMaxKeys+j]==poison,"partial write");
      } else {
        verify_ids(t);
      }
    }
    require(header[flag_at]==unsigned(failed!=0),"overflow flag");
    return failed;
  }

  template<class T> void mutate(T& target,T value,const char* expected) {
    auto old=target;
    target=value;
    long long ignore=0;
    try { inspect(ignore); }
    catch (const std::runtime_error& ex) {
      target=old;
      if (std::string(ex.what())!=expected) throw;
      ++totals.mutations;
      return;
    }
    throw std::runtime_error("undetected mutation");
  }

  void run(int expected) {
#ifdef DEVICE_TEST
    if (rows>8) {
      std::printf("CASE end=%d rows=%d per_split=%d scratch_bytes=%d\n",end,rows,cap,4*size);
      std::fflush(stdout);
    }
#endif
    filter();
    int failed=inspect(totals.candidates);
    require(failed==expected,"unexpected number of failed rows");
    totals.rows+=rows;
    totals.overflow+=failed;
    if (!failed) return;
    if (rows==33) {
      mutate(cand.front().y,unsigned(end-1),"future");
      mutate(cand.front().x,0u,"candidate score");
      mutate(header[1024],4095u,"split count");
      mutate(header[0],0u,"threshold");
      mutate(count.host[0],kMaxKeys,"overflow count");
      mutate(ids.host[0],0,"partial write");
      mutate(ids.host[kMaxKeys*2],-1,"top IDs");
      mutate(header[flag_at],0u,"overflow flag");
    }
    const auto initial_ids=ids.host;
    const auto initial_count=count.host;
    std::vector<int> gold;
#ifdef DEVICE_TEST
    // Warm up both arms, then two ABBA pairs. Restore identical raw
    // post-filter state before every arm, outside the timed interval.
    const std::string order="ABABBA";
#else
    const std::string order="AB";
#endif
    for (int it=0; it<int(order.size()); ++it) {
      bool selective=order[it]=='B';
      ids.host=initial_ids; count.host=initial_count;
      ids.upload(); count.upload();
#ifdef DEVICE_TEST
      // A stale host mirror must not substitute for the device result.
      std::fill(count.host.begin(),count.host.end(),poison);
      check(hipDeviceSynchronize());
      auto start=std::chrono::steady_clock::now();
#endif
      int work=recover(selective);
#ifdef DEVICE_TEST
      check(hipDeviceSynchronize());
      double us=std::chrono::duration<double,std::micro>(std::chrono::steady_clock::now()-start).count();
#endif
      ids.read(); count.read();
      for (int t=0; t<rows; ++t) verify_ids(t);
      require(work==(selective?failed:rows),"repair coverage");
      if (it==0) { gold=ids.host; totals.fallback+=work; }
      else require(ids.host==gold,"dense vs selective");
      if (it==1) totals.selective+=work;
#ifdef DEVICE_TEST
      if (it>=2)
        std::printf("RECOVERY end=%d rows=%d arm=%c work=%d us=%.3f\n",end,rows,order[it],work,us);
#endif
    }
  }
};

int main(int argc, char** argv) try {
#ifdef DEVICE_TEST
  // Check arguments before the first explicit HIP runtime call. A loader
  // may still initialize linked DLLs or registered code before main.
  if (argc==2 && std::string(argv[1])=="--check-install") {
    std::puts("PREFILL82 READY");
    return 0;
  }
  if (argc!=2 || std::string(argv[1])!="--run-gfx1151") {
    std::fputs("Usage: prefill82.exe --check-install | --run-gfx1151\n",stderr);
    return 2;
  }
  check(hipSetDevice(0));
  hipDeviceProp_t prop{};
  check(hipGetDeviceProperties(&prop,0));
  std::string arch(prop.gcnArchName);
  require(arch.substr(0,arch.find(':'))=="gfx1151" && prop.warpSize==32,"expected gfx1151 wave32");
  int runtime=0,driver=0;
  check(hipRuntimeGetVersion(&runtime));
  check(hipDriverGetVersion(&driver));
  std::printf("DEVICE arch=gfx1151 wave=32 runtime=%d driver=%d\n",runtime,driver);
  std::fflush(stdout);
  const char* mode="hip";
#else
  if (argc!=1) return 2;
  (void)argv;
  const char* mode="cpu";
#endif
  {
    Trial full({65536},65024,512,words);
    require(full.cap==4095,"production split capacity");
    full.run(1);
  }
  std::vector<int> gold;
  Fixture f{130000};
  {
    // Limit this separate scratch to the same per-split capacity as a
    // full group. This deliberately forces mixed failures in a ragged tile.
    Trial tail(f,129967,33,header_words+2*33*splits*4095);
    tail.run(5);
    gold=tail.ids.host;
  }
  for (int n : {8,4,1}) {
    for (int offset=0; offset<33; offset+=n) {
      int batch=std::min(n,33-offset);
      Trial a(f,129967+offset,batch,header_words+2*batch*splits*8704);
      a.run(0);
      require(std::equal(a.ids.host.begin(),a.ids.host.end(),gold.begin()+offset*kMaxKeys),
              "batch drift");
    }
  }
  require(totals.rows==644 && totals.overflow==6 && totals.fallback==545 &&
          totals.selective==6 && totals.mutations==8,"incomplete run");
  std::printf("PASS lab=82 mode=%s rows=%d overflow=%d fallback=%d ids=%d mutations=%d "
              "selective=%d candidates=%lld\n",mode,totals.rows,totals.overflow,totals.fallback,
              totals.rows*kMaxKeys,totals.mutations,totals.selective,totals.candidates);
  return 0;
} catch (const std::exception& e) {
  std::fprintf(stderr,"FAIL lab=82 completed_rows=%d reason=%s\n",totals.rows,e.what());
  return 1;
}
