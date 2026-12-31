#include <array>
struct Tile { int expert, start, count; };
bool reusePair(Tile a, Tile b, int part_a, int part_b, bool crosses_boundary) {
  constexpr int bm=16*gufo::models::nemochonk::hipk::kMoeRegWNa;
  return a.count==bm && b.count==bm && a.expert==b.expert && a.start+bm==b.start &&
         part_a==part_b && !crosses_boundary;
}
void tiles() {
  constexpr int bm=16*gufo::models::nemochonk::hipk::kMoeRegWNa;
  using C=gufo::models::nemochonk::Config;
  for (int parts:{int(C::kLatent/256),int(C::kExpertFf/256)}) {
    assert(parts==3 || parts==16);
    for (int u=0;u<parts;++u) {
      Tile a{3,42,bm}, b{3,42+bm,bm};
      assert(reusePair(a,b,u,u,false));
      assert(!reusePair(a,b,u,(u+1)%parts,false));
      assert(!reusePair(a,b,u,u,true));
      assert(!reusePair(a,{3,43+bm,bm},u,u,false));
    }
  }
  for (int count: {0, 1, 96, 97, 111, 112, 113, 223, 224, 225, 335, 336, 337, 448}) {
    std::array<int,4> lengths{count, 112, 97, 224};
    std::array<std::vector<Tile>,8> by_class;
    int offset=0;
    for (int expert=0;expert<4;++expert) {
      for (int start=0; start<lengths[expert];start+=bm) {
        const int n=std::min(bm,lengths[expert]-start);
        by_class[(n+15)/16].push_back({expert,offset+start,n});
      }
      offset+=lengths[expert];
    }
    std::vector<int> seen(offset);
    int pairs=0;
    for (const auto& group:by_class) {
      for (std::size_t i=0; i<group.size();) {
        const auto a=group[i++];
        int span=a.count;
        if (i<group.size() && reusePair(a,group[i],0,0,false)) {
          span+=bm; ++i; ++pairs;
        }
        for (int j=0;j<span;++j) ++seen[a.start+j];
      }
    }
    assert(std::all_of(seen.begin(),seen.end(),[](int n){ return n==1; }));
    assert(pairs==count/(2*bm)+1);
  }
  for(int width:{1585,4096,5632,16384,29696,32768}) {
    // Balanced synthetic control. Token i routes to ten consecutive distinct
    // experts, continuing cyclically at the end of the previous token.
    std::array<int,512> counts{};
    for(int i=0;i<width*10;++i) ++counts[i%512];
    int tiles=0, pairs=0;
    for(int c:counts) {tiles+=(c+bm-1)/bm; pairs+=c/(2*bm);}
    assert(pairs<=tiles/2);
    std::printf("P02 synthetic balanced width=%d tiles=%d full_pairs=%d\n",width,tiles,pairs);
  }
}
