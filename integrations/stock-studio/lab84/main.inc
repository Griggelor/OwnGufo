  static unsigned reference_key(float x) {
    auto u = std::bit_cast<unsigned>(x);
    return x < 0.f ? ~u : (u | 0x80000000u);
  }

  int varied_score(int row, int i) const {
    return (row%4+1)*((i*37+i/401)%997) + (row%5-2)*((i*49+i/29)%991)
          +(row%3+2)*((i*3+i/11)%113) + (row%7-3)*((i*11+i/83)%899);
  }

  // Exact full dense reference, independent of the sampled threshold and scan.
  void exact() const {
    require(!header[flag_at],"varied overflow");
    std::vector<int> oracle(end);
    std::vector<int> scores(end);
    for(int t=0;t<rows;++t) {
      require(count.host[t]==kMaxKeys,"varied count");
      int n=pos+t+1;
      std::iota(oracle.begin(),oracle.begin()+n,0);
      for(int i=0;i<n;++i) scores[i]=varied_score(t,i);
      std::nth_element(oracle.begin(),oracle.begin()+kMaxKeys,oracle.begin()+n,
          [&](int a,int b){return scores[a]!=scores[b]?scores[a]>scores[b]:a<b;});
      std::sort(oracle.begin(),oracle.begin()+kMaxKeys);
      require(std::equal(oracle.begin(),oracle.begin()+kMaxKeys,ids.host.begin()+t*kMaxKeys),"varied exact");
    }
  }

  long long validate() const {
    long long total=0;
    require(!header[flag_at] && header[flag_at-1]==0xa5a5a5a5u,"neighbour");
    std::vector<int> seen(end,-1);
    for(int t=0;t<rows;++t) {
      unsigned expected[16]{};
      for(int i=0;i<=pos+t;++i)
        if(reference_key(float(varied_score(t,i)))>=header[t]) ++expected[(i/512)%16];
      for(int sp=0;sp<16;++sp) {
        const int s=t*16+sp;
        require(expected[sp]==header[1024+s] && expected[sp]<=unsigned(cap),"varied split");
        total+=expected[sp];
        for(unsigned j=0;j<expected[sp];++j) {
          auto p=cand[s*cap+j];
          require(p.y<=unsigned(pos+t) && (p.y/512)%16==unsigned(sp) && seen[p.y]!=t,"varied duplicate");
          seen[p.y]=t;
          require(p.x>=header[t] && p.x==reference_key(float(varied_score(t,p.y))),"varied value");
        }
      }
    }
    return total;
  }

  void compare(int failed) {
    std::vector<int> ref, lengths;
    std::vector<unsigned> checked;
    long long candidates=0;
#ifdef DEVICE_TEST
    const std::string order="ABABBA";
#else
    const std::string order="AB";
#endif
    for(int i=0;i<int(order.size());++i) {
      const bool reuse=order[i]=='B';
      double us=filter84(reuse);
      long long n=0;
      if(f.varied) {
        if(!i) exact();
        n=validate();
      } else {
        require(inspect(n)==failed,"failures");
      }
      if(!i) {
        ref=ids.host; lengths=count.host; checked=header; candidates=n;
      }
      require(n==candidates && ref==ids.host && lengths==count.host &&
              std::equal(header.begin(),header.begin()+rows,checked.begin()) &&
              std::equal(header.begin()+1024,header.begin()+1024+16*rows,checked.begin()+1024),
              "A/B mismatch");
      const int skipped=4096 + 512*((pos&~15)/512-((pos&~15)-4096+511)/512);
      if(i>=2 || order.size()==2)
        std::printf("CASE end=%d rows=%d arm=%c cap=%d saved=%d candidates=%lld failed=%d us=%.3f\n",
                    end,rows,order[i],cap,reuse?skipped*rows:0,n,failed,us);
    }
  }
};

int main(int argc,char** argv) try {
#ifdef DEVICE_TEST
  if(argc==2 && std::string(argv[1])=="--check-install") {
    std::puts("REUSE84 READY"); return 0;
  }
  if(argc!=2 || std::string(argv[1])!="--run-gfx1151") return 2;
  check(hipSetDevice(0));
  hipDeviceProp_t prop{};
  check(hipGetDeviceProperties(&prop,0));
  std::string arch(prop.gcnArchName);
  require(arch.substr(0,arch.find(':'))=="gfx1151" && prop.warpSize==32,"architecture");
  const char* mode="gfx1151";
#else
  if(argc!=1) return 2;
  const char* mode="cpu";
#endif
  { Trial a({65536},65024,512,words); a.compare(1); }
  { Trial b({130000},129967,33,header_words+2*33*splits*4095); b.compare(5); }
  { Trial c({130000,true},129536,464,words); c.compare(0); }
  { Trial d({130000,true},129983,17,header_words+2*17*splits*4095); d.compare(0); }
  std::printf("PASS reuse84 mode=%s rows=1026 failed=6 ids=2088960\n",mode);
  return 0;
} catch(const std::exception& e) {
  std::fprintf(stderr,"FAIL reuse84 %s\n",e.what());return 1;
}
