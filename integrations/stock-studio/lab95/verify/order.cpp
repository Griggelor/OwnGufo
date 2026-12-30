// Compare complete host work, from a synchronized NearRow through the draw.
// Both arms use the real production lists and (in CI) Rust sampler.
#include <cstdint>
#include <numeric>
struct Config { static constexpr std::uint32_t kVocab = 262144; };
#include "fixture.hpp"
namespace before {
#include "original.hpp"
}

int main() {
  sampling::SamplingConfig cfg;
  cfg.presence_penalty=1;
  cfg.temperature=1;
  cfg.min_p=.01F;
  const auto a=before::ListRule83(cfg).value();
  const auto b=ListRule83(cfg).value();
  assert(b.linear86 && a.window==b.window);
  std::mt19937 g(86);
  for(int n: {1,16,128,1024}) {
    hipk::NearRow raw{};
    raw.count=n;
    std::vector<sampling::TokenId> history;
    std::vector<int> order(n);
    std::iota(order.begin(),order.end(),0);
    std::shuffle(order.begin(),order.end(),g);
    for(int i=0;i<n;++i) {
      raw.ids[i]=13+179*order[i];
      raw.values[i]=-(order[i]%40)*.1f;
      if (i%2==0) history.push_back(raw.ids[i]);
    }
    sampling::SamplerState state(cfg);
    state.Accept(history);
    const int reps=std::max(40,10240/n);
    std::array<std::vector<double>,2> times;
    for(int r=-2;r<22;++r) {
      std::uint64_t check[2]{}, states[2]{};
      for(int arm=0;arm<2;++arm) {
        const int newer=arm^(r&1);
        std::uint64_t rng=8675;
        auto t=std::chrono::steady_clock::now();
        for(int i=0;i<reps;++i) {
          const auto id=newer
            ? ListedTarget83(state,b,MakeListedRow(raw,b.linear86)).value().Sample(&rng)
            : before::ListedTarget83(state,a,before::MakeListedRow(raw)).value().Sample(&rng);
          check[newer]=check[newer]*37+id;
        }
        auto elapsed=std::chrono::steady_clock::now()-t;
        if(r>=0) times[newer].push_back(std::chrono::duration<double,std::micro>(elapsed).count()/reps);
        states[newer]=rng;
      }
      assert(check[0]==check[1] && states[0]==states[1]);
    }
    auto med=[](auto& t) { std::sort(t.begin(),t.end()); return (t[10]+t[11])/2; };
    std::printf("ORDER86 n=%d G85_us=%.4f G86_us=%.4f\n",n,med(times[0]),med(times[1]));
  }
}
