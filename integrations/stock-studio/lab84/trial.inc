  double filter84(bool reuse) {
    std::fill(ids.host.begin(),ids.host.end(),poison);
    std::fill(count.host.begin(),count.host.end(),poison);
    ids.upload(); count.upload();
    const auto* k=reinterpret_cast<const __half*>(keys.ptr);
#ifdef DEVICE_TEST
    static_assert(kFilterStart80 + slot == flag_at);
    check(hipMemset(scratch,0xa5,sizeof(float)*size));
    check(hipDeviceSynchronize());
    const auto start=std::chrono::steady_clock::now();
    FilterSlot80 task{slot};
    auto submit = reuse ? Reuse84 : IndexerTopKFiltered;
    bool ok=submit(nullptr,q.ptr,w.ptr,1,k,end,pos,rows,kMaxKeys,
                   scratch,size,ids.ptr,count.ptr,&task);
    check(task.error);
    require(ok,"dispatch");
    check(hipDeviceSynchronize());
    const auto stop=std::chrono::steady_clock::now();
    check(hipMemcpy(header.data(),scratch,header.size()*sizeof(unsigned),hipMemcpyDeviceToHost));
    check(hipMemcpy(cand.data(),scratch+header_words,cand.size()*sizeof(uint2),hipMemcpyDeviceToHost));
    ids.read(); count.read();
    return std::chrono::duration<double,std::micro>(stop-start).count();
#else
    std::fill(header.begin(),header.end(),0xa5a5a5a5u);
    auto* used=header.data()+1024;
    auto* flag=header.data()+flag_at;
    *flag=0;
    int pitch=reuse?2*cap*splits:S;
    require(pitch>=S && rows*pitch<=size-header_words,"pitch");
    sweep(rows,S/512,[&]{
      IndexerScoreMmaSampleKernel(q.ptr,w.ptr,1,k,pos/16,S/16,rows,sample.data(),pitch);
    });
    for(int t=0;t<rows;++t) {
      auto begin=sample.begin()+t*pitch;
      std::vector<float> temp(begin,begin+S);
      std::nth_element(temp.begin(),temp.begin()+kMaxKeys-1,temp.end(),std::greater<float>());
      header[t]=OrderedKey(temp[kMaxKeys-1]) & 0xfffff000u;
      if(!reuse) continue;
      std::fill_n(used+t*16,16,0u);
      // Read all lanes before overwriting the first split, just as on the GPU.
      std::array<unsigned,8192> saved{};
      for(int i=0;i<8192;++i) saved[i]=OrderedKey(begin[i<4096 ? i : i+8192]);
      for(int i=0;i<8192;++i) {
        const int key=i<4096 ? i : (pos&~15)-8192+i;
        if(i>=4096 && !InTail84(key/512,pos)) continue;
        if(saved[i]<header[t]) continue;
        const int sp=(key/512)%16;
        unsigned index=used[t*16+sp]++;
        if(index<unsigned(cap)) {
          const uint2 pair{saved[i],unsigned(key)};
          std::memcpy(&begin[(sp*cap+index)*2],&pair,sizeof(pair));
        }
      }
      for(int sp=0;sp<16;++sp) {
        const int offset=(t*16+sp)*cap;
        std::memcpy(cand.data()+offset,&begin[2*sp*cap],
                    std::min(unsigned(cap),used[t*16+sp])*sizeof(uint2));
      }
    }
    sweep(rows,splits,[&]{
      auto submit = reuse ? ReuseFilter84 : IndexerScoreMmaFilterKernel;
      submit(q.ptr,w.ptr,1,k,end,pos,rows,header.data(),cand.data(),cap,used,flag);
    });
    std::vector<uint2> list;
    for(int t=0;t<rows;++t) {
      list.clear();
      bool bad=false;
      for(int sp=t*splits;sp<(t+1)*splits;++sp) {
        if(used[sp]>unsigned(cap)) { bad=true; break; }
        auto p=cand.begin()+sp*cap;
        list.insert(list.end(),p,p+used[sp]);
      }
      if(bad || list.size()<kMaxKeys) {
        *flag=1; count.ptr[t]=0;
      } else {
        select_cpu(list,ids.ptr+t*kMaxKeys);
        count.ptr[t]=kMaxKeys;
      }
    }
    return 0;
#endif
  }

