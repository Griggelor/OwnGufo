#include <random>
void cross_check();
struct Selection { int token; };
struct Step {
  std::size_t draft_tokens, draft_accepted_tokens;
  std::vector<Selection> selections;
  bool stop = false;
};
int main(){
  const bool enabled = Lookup88::Flag("OWNGUFO_LOOKUP88");
  const bool profile = Lookup88::Flag("OWNGUFO_PROFILE87");
  Lookup88 obs;
  const auto start = []{return Lookup88::Clock::now()-std::chrono::milliseconds(2);};
  std::vector<int> h;
  for (int j=0;j<4;++j){
    h.push_back(300+j);
    for(int i=1;i<=12;++i) h.push_back(i);
    if(j==3) break;
    for(int k=0;k<15;++k) h.push_back((j==2?200:100)+k);
  }
  h.pop_back();
  for(int turn=0;turn<4;++turn){
    obs.Start(true,true,false);
    auto out=LookupDrafts(h,12,3,7,nullptr,nullptr,nullptr,&obs,true);
    const bool mtp = enabled && (turn==1 || turn==2);
    assert(out.empty()==mtp);
    if(!mtp) assert((out==std::vector<unsigned>{200,201,202}));
    if(profile) assert(obs.p.sites==3 && obs.p.groups==2 && obs.p.lead==2 &&
                       obs.p.recent==1 && obs.p.branch==1);
    auto committed=h;
    committed.push_back(12);
    obs.Report(committed,Step{3,0,{{12}}},std::optional<Selection>{{100}},!mtp,mtp,start());
  }
  // Suppress observations if tracing or eligibility is missing. G87 owns conflicts.
  obs.Start(false,true,false); assert(!obs.trace&&!obs.active);
  obs.Start(true,false,true); assert(!obs.trace&&!obs.active);
  obs.Start(true,true,true); assert(!obs.active);
  if(!profile) return 0;
  if(Lookup88::Flag("CROSS_CHECK")) { cross_check(); return 0; }
  // A full long match, then its pending token and subsequent published rows.
  for(int mode=0;mode<4;++mode){
    Lookup88 slot;
    std::vector<int> history;
    for(int i=1;i<=16;++i) history.push_back(i);
    for(int i=1;i<=15;++i) history.push_back(100+i);
    for(int i=1;i<16;++i) history.push_back(i);
    slot.Start(true,true,false);
    auto out=LookupDrafts(history,16,3,7,nullptr,nullptr,nullptr,&slot,true);
    assert(out.size()==7 && !slot.p.trial);
    Step step{7,7,{{16}}};
    history.push_back(16);
    for(int token:out){history.push_back(token);step.selections.push_back({token});}
    slot.Report(history,step,std::optional<Selection>{{mode==1?999:108}},true,false,start());
    assert(slot.remaining==8);
    for(int j=0;j<2 && slot.remaining;++j){
      slot.Start(true,true,false);
      Step follow{3,3,{}};
      for(int k=0;k<4;++k){
        int token=108+4*j+k;
        if((mode==1 && token==108)||(mode==2 && token==113)) token=999;
        follow.selections.push_back({token});
        history.push_back(token);
      }
      follow.stop=mode==3;
      slot.Report(history,follow,std::optional<Selection>{},false,true,start());
      if(j==0) assert(slot.remaining==((mode==1||mode==3)?0:4));
    }
    assert(!slot.remaining);
  }
  for(int len:{8,11,12,15,16,32}){
    Lookup88 slot;
    std::vector<int> a;
    for(int i=0;i<40;++i){
      a.push_back(555+i);
      for(int j=1;j<=len;++j) a.push_back(j);
      for(int j=1;j<=7;++j) a.push_back(j+100);
    }
    a.push_back(777);
    for(int j=1;j<len;++j) a.push_back(j);
    slot.Start(true,true,false);
    auto out=LookupDrafts(a,len,3,7,nullptr,nullptr,nullptr,&slot,true);
    assert(slot.p.match==static_cast<unsigned>(len));
    assert(slot.p.capped && slot.p.sites==32 && slot.p.groups==1);
    assert(slot.p.trial==(enabled && len>=12 && len<16));
    assert(out.size()==(len>=16?7:3));
    a.push_back(len);
    slot.Report(a,Step{out.size(),0,{{len}},true},std::optional<Selection>{},true,false,start());
  }
  // 262144 includes the pending token. Exclude one older prefix.
  for(int added:{0,1}){
    Lookup88 slot;
    std::vector<int> a{1,2,3,4,5,6,7,8};
    a.resize(262144-8+added,500);
    for(int j=1;j<8;++j) a.push_back(j);
    slot.Start(true,true,false);
    auto out=LookupDrafts(a,8,3,7,nullptr,nullptr,nullptr,&slot,true);
    assert(out.empty()==bool(added));
    a.push_back(8);
    slot.Report(a,Step{out.size(),0,{{8}}},std::optional<Selection>{{400}},!added,added,start());
  }
}

// Compare with an exhaustive scalar scan of the immutable pre-draw prefix,
// including histories with true match lengths greater than 32.
void cross_check() {
  std::mt19937 rng(888);
  for(unsigned test=0;test<500;++test) {
    std::vector<int> prefix;
    unsigned pattern = 8+rng()%80;
    for(unsigned j=0;j<pattern;++j) prefix.push_back(rng()%5);
    std::vector<int> a;
    unsigned blocks=1+rng()%7;
    for(unsigned j=0;j<blocks;++j){
      a.insert(a.end(),prefix.begin(),prefix.end());
      unsigned length=1+rng()%28;
      for(unsigned k=0;k<length;++k) a.push_back(30+rng()%4);
    }
    a.insert(a.end(),prefix.begin(),prefix.end());
    const auto n=a.size();
    std::size_t best=0, end=0;
    for(std::size_t i=8;i+3<=n;++i){
      std::size_t len=0;
      while(len<std::min<std::size_t>(32,i) && a[i-1-len]==a[n-1-len]) ++len;
      if(len>=8 && len>=best){best=len; end=i;}
    }
    Lookup88 slot;
    slot.Start(true,true,false);
    auto out=LookupDrafts(std::span<const int>(a).first(n-1),a.back(),
                          3,7,nullptr,nullptr,nullptr,&slot,true);
    assert(slot.p.match==best && slot.p.end==end);
    assert(best>=8 && (pattern<=32 || best==32));
    assert(out.size()==std::min<std::size_t>(n-end,best>=16?7:3));
    for(std::size_t k=0;k<out.size();++k) assert(int(out[k])==a[end+k]);
    if(out.size()<7 || end+8>n) continue;
    const auto bonus=a[end+7];
    Step step{7,7,{{a.back()}}};
    for(int id:out){a.push_back(id);step.selections.push_back({id});}
    slot.Report(a,step,std::optional<Selection>{{bonus}},true,false,
                Lookup88::Clock::now()-std::chrono::milliseconds(2));
    assert(slot.next==end+7 && slot.remaining==std::min<std::size_t>(8,n-end-7));
  }
}
