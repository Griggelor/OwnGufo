// At most 512 integers. A single writer preserves ascending order, so the
// last mapped row is also the latest key any lane in a tile needs.
#ifdef DEVICE_TEST
__global__
#endif
void Compact83(const int* lengths, int rows, int* map) {
  int n=0;
  for (int i=0; i<rows; ++i) {
    if (lengths[i]==0) map[++n]=i;
    else if (lengths[i]!=kMaxKeys) { map[0]=-1; return; }
  }
  map[0]=n;
}

bool fits83(int rows, int ld, std::size_t size) {
  return rows>0 && rows<=512 && ld>0 && ld<=131072 && !(ld%4) &&
         std::size_t(rows)*ld + rows+1 <= size;
}
// @section
  // The compact map occupies dead candidate scratch immediately after the
  // worst-case scores. No mapping may outlive this group or a stream error.
  void compact() {
    require(fits83(rows,ld,size),"no map space");
    auto* k=reinterpret_cast<const __half*>(keys.ptr);
#ifdef DEVICE_TEST
    int* map=reinterpret_cast<int*>(scratch+rows*ld);
    Compact83<<<1,1>>>(count.ptr,rows,map);
    check(hipGetLastError());
    MappedScore83<<<dim3(Blocks(rows,32),Blocks(end,512)),256>>>(
        map,q.ptr,w.ptr,1,k,end,pos,rows,scratch,ld);
    check(hipGetLastError());
    MappedTop83<<<rows,kTopKThreads>>>(map,scratch,ld,pos,kMaxKeys,ids.ptr,count.ptr);
    check(hipGetLastError());
#else
    std::vector<float> score(rows*ld,9999.f);
    Compact83(count.ptr,rows,mapping.data());
    sweep(rows,(end+511)/512,[&]{
      MappedScore83(mapping.data(),q.ptr,w.ptr,1,k,end,pos,rows,score.data(),ld);
    });
    for (int j=0; j<mapping[0]; ++j) {
      const int t=mapping[j+1];
      std::vector<uint2> list;
      // Check future masking separately from the top-k length. Tiles past
      // the last causal tile are not required to have written any scores.
      for (int i=0; i<=pos+t; ++i) {
        require(score[j*ld+i]==float(f.score(i,pos+t)),"mapped score");
        list.push_back({OrderedKey(score[j*ld+i]),unsigned(i)});
      }
      select_cpu(list,ids.ptr+t*kMaxKeys);
      count.ptr[t]=kMaxKeys;
    }
#endif
  }

  std::array<int,513> mapping{};
  void verify_map(const std::vector<int>& initial) {
#ifdef DEVICE_TEST
    check(hipMemcpy(mapping.data(),scratch+rows*ld,(1+rows)*sizeof(int),hipMemcpyDeviceToHost));
#endif
    int n=0;
    for (int t=0; t<rows; ++t)
      if (!initial[t]) require(mapping[++n]==t,"bad row map");
    require(mapping[0]==n,"bad map count");
  }
// @section
  void compare(int failed) {
    filter();
    long long checked=0;
    require(inspect(checked)==failed,"filter");
    const auto initial_ids=ids.host, initial_count=count.host;
    std::vector<int> gold;
    for (int it=0; it<6; ++it) {
      const char arm="ABABBA"[it];
      ids.host=initial_ids;
      count.host=initial_count;
      ids.upload(); count.upload();
      std::fill(count.host.begin(),count.host.end(),poison);
#ifdef DEVICE_TEST
      check(hipDeviceSynchronize());
#else
      count.host=initial_count;
#endif
      auto start=std::chrono::steady_clock::now();
      if (arm=='A') require(recover(true)==failed,"selective count");
      else compact();
#ifdef DEVICE_TEST
      check(hipDeviceSynchronize());
#endif
      double us=std::chrono::duration<double,std::micro>(std::chrono::steady_clock::now()-start).count();
      if (arm=='B') verify_map(initial_count);
      ids.read(); count.read();
      for (int t=0; t<rows; ++t) verify_ids(t);
      if (!it) gold=ids.host;
      require(gold==ids.host,"ordered IDs");
      if (it>=2) std::printf("CASE end=%d rows=%d arm=%c work=%d read_bytes=%d us=%.3f\n",
                             end,rows,arm,failed,arm=='A'?rows*4:0,us);
    }
    // More than one active tile, including the second half of a tile.
    for (int kind=0; kind<3; ++kind) {
      ids.host=gold;
      count.host.assign(rows,kMaxKeys);
      for (int t=0; t<rows; ++t) {
        if (kind==0 || (kind==1 && t%3==1)) {
          count.host[t]=0;
          std::fill_n(ids.host.data()+t*kMaxKeys,kMaxKeys,poison);
        }
      }
      auto before=count.host;
      ids.upload(); count.upload();
      compact(); verify_map(before);
      ids.read(); count.read();
      require(ids.host==gold,"map density");
      for (int t=0; t<rows; ++t) verify_ids(t);
    }
    count.host.assign(rows,kMaxKeys);
    count.host.back()=7;
    count.upload();
    compact();
#ifdef DEVICE_TEST
    check(hipMemcpy(mapping.data(),scratch+rows*ld,sizeof(int),hipMemcpyDeviceToHost));
#endif
    require(mapping[0]==-1,"invalid count");
  }
};

int main(int argc, char** argv) try {
  require(!fits83(512,131072,words) && fits83(512,131072,words+513)
          && !fits83(512,131072,words+512) && !fits83(513,4,words),"map bounds");
#ifdef DEVICE_TEST
  if (argc==2 && std::string(argv[1])=="--check-install") {
    std::puts("COMPACT83 READY");
    return 0;
  }
  if (argc!=2 || std::string(argv[1])!="--run-gfx1151") return 2;
  check(hipSetDevice(0));
  hipDeviceProp_t prop{};
  check(hipGetDeviceProperties(&prop,0));
  std::string arch(prop.gcnArchName);
  require(arch.substr(0,arch.find(':'))=="gfx1151" && prop.warpSize==32,"device");
  const char* mode="gfx1151";
#else
  if (argc!=1) return 2;
  const char* mode="cpu";
#endif
  { Trial full({65536},65024,512,words); full.compare(1); }
  { Trial tail({130000},129967,33,header_words+2*33*splits*4095); tail.compare(5); }
  std::printf("PASS compact83 mode=%s rows=545 failed=6 ids=1116160 density=6 invalid=2\n",mode);
  return 0;
} catch (const std::exception& e) {
  std::fprintf(stderr,"FAIL compact83 %s\n",e.what());
  return 1;
}
