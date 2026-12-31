#include <utility>
#include "fixture.cpp"
struct Engine {
  // COST
};
struct Shared {
  Engine::Cost79 cost;
  Engine::Cost79* solo79_ = &cost;
  Shared& engine() { return *this; }
};
struct ISpeculativeTargetExecutor {
  std::span<const float> logits;
  unsigned reads = 0;
  std::span<const float> CopyLastLogits() {++reads; return logits;}
  // BASE
};
struct NemoChonkTargetExecutor : ISpeculativeTargetExecutor {
  Shared shared;
  Shared* shared_ = &shared;
  bool pending_=false, sampled_=true, guided_=false, coupled_=false;
  std::optional<FilteredRows> filtered_;
  std::optional<ListedRow> frontier87_;
  TokenId SampleLastLogits(sampling::SamplerState&) override;
};
// METHOD
int main() {
  using namespace sampling;
  std::mt19937 gen(8701);
  unsigned compact=0, full=0, draws=0;
  for (int i=0;i<240;++i) {
    SamplingConfig c;
    c.temperature = i%2 ? 0.6F : 1.F;
    c.presence_penalty = i%3 ? 1.F : 1.5F;
    c.min_p = i%4 ? .01F : .005F;
    SamplerState ref(c), live(c);
    ref.RestoreDrawState({gen(), {}});
    live.RestoreDrawState(ref.SaveDrawState());
    std::vector<float> logits(i%8==0 ? kVocabRow : 4096, -1000.f);
    unsigned n = std::array<unsigned,6>{1,2,7,128,1024,1025}[i%6];
    std::vector<TokenId> seen;
    for (unsigned j=0;j<n;++j) {
      auto id = TokenId((j*101u+17u)%logits.size());
      logits[id] = i%5 ? -float(gen()%30)/10 : 0.F;
      if (j%3 == 0) seen.push_back(id);
    }
    ref.Accept(seen); live.Accept(seen);
    NemoChonkTargetExecutor x;
    x.logits = logits;
    x.filtered_ = ListRule83(c);
    assert(x.filtered_ && x.filtered_->linear86);
    auto& cost=x.shared.cost;
    cost.trace=i%2;
    auto row = collect(logits, *x.filtered_);
    if (row.whole) {
      cost.winner87=1;
      x.frontier87_=std::move(row);
    }
    ISpeculativeTargetExecutor& dispatch = x;
    for (int draw=0;draw<2;++draw) {
      const auto expect=ref.Sample(logits);
      const auto actual=dispatch.SampleLastLogits(live);
      assert(expect==actual && ref.SaveDrawState().rng==live.SaveDrawState().rng);
      assert(!x.frontier87_);
      if (!draw && n<=1024) {
        ++compact;
        assert(x.reads==0 && cost.drawn87 && !cost.fallback87);
      } else {
        ++full;
        assert(x.reads && cost.fallback87);
      }
      ++draws;
      ref.Accept(expect); live.Accept(actual);
    }
  }
  assert(compact==200 && full==280 && draws==480);
  std::printf("G87 virtual sample: %u dense, %u compact, %u exact tokens and RNG states\n",full,compact,draws);
}