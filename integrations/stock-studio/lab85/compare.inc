void compare() {
    // The sample geometry is independently reconstructed using key indices.
    std::vector<unsigned> thresholds(rows), bins(S), expected(rows*16);
    std::vector<int> oracle(end);
    for(int t=0;t<rows;++t) {
      for(int j=0;j<S;++j) {
        int tile=j/16;
        int block=tile<256?tile:tile>=768?pos/16+tile-1024:256+((tile-256)*(pos/16-512))/512;
        bins[j]=reference_key(truth(t,block*16+j%16));
      }
      std::nth_element(bins.begin(),bins.begin()+2047,bins.end(),std::greater<unsigned>());
      thresholds[t]=bins[2047]&0xfffff000u;
      int visible=pos+t+1;
      for(int i=0;i<visible;++i)
        if(reference_key(truth(t,i))>=thresholds[t]) ++expected[16*t+(i/512)%16];
      std::iota(oracle.begin(),oracle.begin()+visible,0);
      std::nth_element(oracle.begin(),oracle.begin()+2048,oracle.begin()+visible,[&](int a,int b){
        float x=truth(t,a),y=truth(t,b);
        return x==y?a<b:x>y;
      });
      std::sort(oracle.begin(),oracle.begin()+2048);
      std::copy_n(oracle.begin(),2048,answer.begin()+t*2048);
    }
    const long long wanted=std::accumulate(expected.begin(),expected.end(),0LL);
#ifdef DEVICE_TEST
    const std::string order="ABCABCCBA";
#else
    const std::string order="ABC";
#endif
    for(int pass=0;pass<int(order.size());++pass) {
      const char arm=order[pass];
      double us=filter85(arm);
      require(std::equal(thresholds.begin(),thresholds.end(),header.begin()),"threshold drift");
      require(std::equal(expected.begin(),expected.end(),header.begin()+1024),"split drift");
      require(validate()==wanted,"candidate drift");
      require(std::all_of(count.host.begin(),count.host.end(),[](int n){return n==2048;}),"count drift");
      require(ids.host==answer,"dense IDs");
      if(pass>=3 || order.size()==3)
        std::printf("CASE pos=%d rows=%d arm=%c candidates=%lld us=%.3f\n",pos,rows,arm,wanted,us);
    }
  }
};

int main(int argc,char** argv) try {
#ifdef DEVICE_TEST
  if(argc==2 && std::string(argv[1])=="--check-install") {
    std::puts("HELD85 READY"); return 0;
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
  for (auto shape : {std::pair{49152,1},std::pair{129967,33},std::pair{129536,64}}) {
    int pos=shape.first, rows=shape.second;
    Trial trial({pos+rows,true},pos,rows,header_words+2*rows*splits*4095);
    trial.compare();
  }
  std::printf("PASS held85 mode=%s rows=98 ids=200704\n",mode);
  return 0;
} catch(const std::exception& e) {
  std::fprintf(stderr,"FAIL held85 %s\n",e.what());return 1;
}
