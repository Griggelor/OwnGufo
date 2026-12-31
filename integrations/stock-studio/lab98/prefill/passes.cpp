void passes() {
  using C = Config;
  using Scratch = Engine::Scratch;
  using gufo::hip::CountingSink;
  constexpr int resident = kLastPassRows;
  static_assert(resident==5632 && Engine::kPassRows==32768);
  static_assert(kPrefillPrecision==hipk::ActPrecision::kF16);
  static_assert(16*hipk::kMoeRegWNa == 112 && hipk::kMoeUpSplitTokens == 1536);
  assert(hipk::canReuse(hipk::ActPrecision::kF16,32768));
  assert(hipk::canReuse(hipk::ActPrecision::kF16Fold,32768));
  assert(!hipk::canReuse(hipk::ActPrecision::kF16,32769));
  assert(!hipk::canReuse(hipk::ActPrecision::kF16x2,32768));
  Engine e;
  CountingSink narrow, wide;
  Scratch first(resident,131072,true,{},nullptr,false,&narrow);
  std::size_t extra = 0;
  auto carve = [&](std::size_t bytes)->void* {
    extra += (bytes+255)/256*256;
    return nullptr;
  };
  Scratch second(Engine::kPassRows,131072,true,carve,&first,false,&wide);
  assert(narrow.host_bytes()==4*resident && wide.host_bytes()==4*Engine::kPassRows);
  assert(wide.bytes()==0 && first.score_floats==67108864 && second.score_floats==first.score_floats);
  assert(narrow.bytes()==1931499520 && extra==9630920704ull);
  std::printf("P01 counted narrow=%zu extra_wide=%zu pinned=%zu\n", narrow.bytes(),extra,
              narrow.host_bytes()+wide.host_bytes());
  auto check = [&](int pos, int fresh, int limit, int passes, int tail, int filter) {
    int count=0, last=0, filtered=0;
    for (int rem=fresh; rem>0;) {
      const auto n = static_cast<int>(PlanPassRows(rem,limit,0,resident,Engine::kPassRows));
      assert(n>0 && n<=rem && n<=limit);
      ++count; last=n;
      if (pos>=kFilterPromptFrom) filtered+=n;
      rem-=n; pos+=n;
      e.mtp_loaded_=true;
      e.FinalRows(second,n,rem?0:1);
      assert(second.final_ranges==-1);
    }
    assert(count==passes && last==tail && filtered==filter);
  };
  check(0,1585,32768,1,1585,0);
  check(0,16384,32768,1,16384,0);
  check(0,32768,32768,1,32768,0);
  check(0,128000,32768,4,29696,62464);
  check(0,128000,4096,32,1024,78848);
  check(126976,4096,32768,1,4096,4096);
  assert(PlanPassRows(7000,32768,0,resident,32768)==3584);
  assert(PlanPassRows(7000,32768,4097,resident,32768)==5632);
  assert(PlanPassRows(7000,32768,6000,resident,32768)==7000);
  for (bool mtp:{false,true}) {
    e.mtp_loaded_=mtp;
    first.captures=2;
    first.capture_rows[0]=255;
    first.capture_rows[1]=511;
    for (int rows:{767,768,769}) {
      e.FinalRows(first,rows,1);
      assert(first.final_ranges==((mtp || rows<768)?-1:3));
      if(first.final_ranges==3)
        assert(first.final_rows[1].first==511 && first.final_rows[2].first==rows-1);
    }
  }
  // Score recovery control. The original host lambda validates the whole
  // result before emitting repairs. The transfer reads a CPU fixture.
  int st=0;
  auto& sc=first;
  auto& f=sc.filter80;
  int counts[520];
  sc.count=counts;
  std::vector<std::pair<int,int>> writes;
  auto run_dense=[&](int a, int b, bool repair) { assert(repair); writes.emplace_back(a,b); };
  // RECOVERY
  for(int mode=0;mode<7;++mode) {
    std::fill_n(counts,520,2048);
    f={}; writes.clear();
    if(mode==0) std::fill_n(counts+5,256,0);
    if(mode==1) std::fill_n(counts+5,257,0);
    if(mode==2) for(int j=0;j<5;++j) counts[5+j*2]=0;
    if(mode==3) {counts[5]=0; counts[516]=2047;}
    if(mode==4) {counts[5]=0; f.reads84=4;}
    if(mode==5) for(int j=0;j<4;++j) counts[5+j*2]=0;
    assert(recover84(5,512)==(mode==0 || mode==5));
    if(mode==0) assert(writes.size()==1 && writes[0]==std::make_pair(5,261));
    else if(mode==5) assert(writes.size()==4 && f.retained84==508);
    else assert(writes.empty());
  }
  assert(!recover84(0,513) && !recover84(0,1));
  balanced();
  std::puts("P01/P02 six plans, three coverage checks, six MTP tail checks, nine recovery controls");
}
