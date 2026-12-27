// CPU experiment with the pinned Gufo greedy planner. The bound controls
// only whether to fetch another row. The original host always picks the tree.
#include <limits>
#include <random>

// @pinned_prefix

// Percent lower bounds for the pinned DraftAcceptance. See R2.md.
// No approximate softmax, exp or log in this predicate. Return zero on doubt.
int floor_pct(const Top& row, bool later) {
  const auto& x = row.logits;
  for (int j=0; j<8; ++j) {
    if (row.ids[j] < 0 || !std::isfinite(x[j]) || (j && x[j-1] < x[j])) return 0;
  }
  const float gap = x[0] - x[1];
  if (gap >= 7) return later ? 75 : 82;
  if (x[0] - x[2] < 9) return 0;
  if (gap >= 3) return later ? 73 : 80;
  if (gap >= 1.5F) return later ? 55 : 64;
  return later ? 35 : 45;
}

struct Cancelled {};

// @pinned_engine

  // Model only row ownership and ordered visibility. No HIP allocation or
  // recovery of real model state is simulated. Inject cancellation before
  // any row or before publishing an entire batch to the host.
  int cancel = -1;
  int observed = 0, evaluated = 0;
  std::optional<int> extra_stop;
  bool stop_known = true;
  bool is_stop(int id) const { return id==0 || extra_stop==id; }
  void MtpDraftTop(Session&, int token, int step, int n, int *ids, float *scores) {
    assert(step == calls && step < limit-1 && n == 8);
    if (computed == step) {
      std::array<Top,3> pending{};
      int count = 0, reach = 1, next = token;
      do {
        const int i = step + count;
        if (cancel == observed++) throw Cancelled{};
        auto& row = pending.at(count++);
        row = head(next, i);
        ++evaluated;
        next = row.ids[0];
        if (policy == 1 || step || !stop_known || next < 0 || is_stop(next) || i >= 2 || i+2 >= limit) break;
        reach *= floor_pct(row, i != 0);
        if (!mutant && reach < (i == 0 ? 45 : 4000)) break;
      } while (true);
      if (cancel == observed++) throw Cancelled{};
      ++handoffs;
      std::copy_n(pending.begin(), count, slots.begin()+step);
      computed += count;
    }
    const auto& row = slots.at(step);
    assert(row.input == token);
    ++calls;
    std::copy_n(row.ids.begin(), n, ids);
    std::copy_n(row.logits.begin(), n, scores);
  }

// @pinned_verifier

void check_bound(const Top& row) {
  auto pick = GreedyDraftPick(row.ids.data(), row.logits.data(), 8);
  for (bool later : {false,true}) {
    const auto bound = floor_pct(row, later);
    assert(DraftAcceptance(pick.p_best,pick.p_alt,later) >= bound * 0.01F);
  }
}

int main() {
  // Check exact endpoints and one-float perturbations, including underflow.
  Top t{};
  for (int i=0;i<8;++i) t.ids[i]=i+1;
  int boundaries=0;
  for (float a : {0.F,1.5F,3.F,7.F,9.F,128.F,2048.F})
    for (float b : {0.F,1.5F,3.F,7.F,9.F,128.F,2048.F})
      for (float dir : {-1e9F,1e9F})
        for (float dx : {a,std::nextafter(a,dir)})
          for (float dy : {b,std::nextafter(b,dir)}) {
            if (dx < 0 || dx > dy) continue;
            t.logits.fill(-dy);
            t.logits[0]=0;
            t.logits[1]=-dx;
            check_bound(t);
            ++boundaries;
          }
  // Shifted and extreme finite logits. Differences may overflow even
  // with finite operands. The host exponent can underflow to zero.
  const float high = std::numeric_limits<float>::max();
  int extremes = 0;
  constexpr float gaps[] = {0.F,1.5F,3.F,7.F,9.F,100.F,104.F,745.F,750.F};
  for (float x : {0.F,1.F,-1.F,12345.F,-12345.F,1e7F,-1e7F,high,-high})
    for (float a : gaps)
      for (float b : gaps)
        for (float dir : {-INFINITY,INFINITY})
          for (float y : {x-a,std::nextafter(x-a,dir),-high})
            for (float z : {x-b,std::nextafter(x-b,dir),-high}) {
              if (x<y || y<z || !std::isfinite(z)) continue;
              t.logits.fill(z);
              t.logits[0]=x;
              t.logits[1]=y;
              check_bound(t);
              ++extremes;
            }
  std::fprintf(stderr,"extremes=%d\n",extremes);
  t.logits.fill(-12);
  t.logits[0]=0;
  t.ids[1]=-1;
  assert(floor_pct(t,false)==0);
  t.ids[1]=2;
  t.logits[4]=std::numeric_limits<float>::quiet_NaN();
  assert(floor_pct(t,false)==0);
  t.logits[4]=5;
  assert(floor_pct(t,false)==0);
  std::mt19937 rng(8060);
  int eligible=0, pairs=0, triples=0;
  for (int trial=0;trial<250000;++trial) {
    VerifyPlanner planner(8);
    int reach = 1;
    for (int i=0;i<2;++i) {
      t.logits[0]=static_cast<int>(rng()%401)-200;
      for (int j=1;j<8;++j)
        t.logits[j]=t.logits[0]-static_cast<float>(rng()%65536)*(trial%2 ? 0.0007F : 0.00015F);
      std::sort(t.logits.begin()+1,t.logits.end(),std::greater<float>());
      check_bound(t);
      const int bound=floor_pct(t,i!=0);
      eligible += bound > 0;
      if (!planner.More()) { assert(reach < 45); continue; }
      const auto p=GreedyDraftPick(t.ids.data(),t.logits.data(),8);
      planner.Add(p.p_best,p.p_alt);
      reach *= bound;
      if (reach >= (i==0 ? 45 : 4000)) {
        assert(planner.More());
        ++(i==0 ? pairs : triples);
      }
    }
  }
  assert(pairs && triples);
  struct Totals { int n=0,calls=0,groups=0,extras=0; };
  std::array<Totals,4> totals{};
  int branches[3]{}, alternatives[3]{}, cancellations=0, discarded=0;
  for (int shape=0;shape<100;++shape)
    for (int limit=1;limit<=8;++limit)
      for (int stop=-1;stop<7;++stop)
        for (int scenario=0;scenario<5;++scenario) {
          Engine ref(shape,limit,stop,1,false), probe(shape,limit,stop,2,false);
          auto original=execute(ref,scenario);
          assert(execute(probe,scenario)==original);
          assert(probe.evaluated==ref.calls && probe.computed==ref.calls && probe.handoffs<=ref.handoffs);
          ++branches[original.mode];
          if (original.mode && original.accept==3) ++alternatives[original.mode];
          auto& v=totals[std::min(shape,3)];
          ++v.n;
          v.calls+=ref.calls;
          v.groups+=probe.handoffs;
          v.extras+=probe.computed-ref.calls;
          if (scenario==4 && probe.observed) {
            for (int c=0;c<probe.observed;++c) {
              Engine aborted(shape,limit,stop,2,false);
              aborted.cancel=c;
              try { execute(aborted,scenario); return 1; }
              catch (const Cancelled&) {
                assert(aborted.verified.empty() && aborted.accepted==-1);
                assert(aborted.computed==aborted.calls);
                assert(aborted.evaluated>=aborted.calls && aborted.evaluated-aborted.calls<=3);
                discarded+=aborted.evaluated-aborted.calls;
                ++cancellations;
              }
              // Reuse storage containing previous outputs, reset ownership.
              aborted.calls=aborted.computed=aborted.handoffs=aborted.observed=0;
              aborted.cancel=-1;
              aborted.evaluated=0;
              for (auto& row:aborted.slots) row.input=-1;
              assert(execute(aborted,scenario)==original);
            }
          }
        }
  for (int i:{1,2}) assert(branches[i] && alternatives[i]);
  // A stop ID need not be zero. Suppress lookahead when the device
  // cannot use the exact same stop set, even if the host knows that set.
  for (int stop_at : {0,1,2}) {
    for (bool known : {false,true}) {
      Engine ref(0,8,-1,1,false), probe(0,8,-1,2,false);
      int token=42;
      for (int j=0;j<=stop_at;++j) token=ref.head(token,j).ids[0];
      if (!stop_at) assert(token==1732);
      ref.extra_stop=probe.extra_stop=token;
      probe.stop_known=known;
      assert(execute(ref,4)==execute(probe,4));
      assert(probe.evaluated==ref.calls && ref.calls==1+stop_at);
      if (!known) assert(probe.handoffs==ref.handoffs);
    }
  }
  std::fprintf(stderr,"cancel_discarded=%d extra_stop_cases=6\n",discarded);
  Engine bad(2,8,-1,2,true);
  execute(bad,4);
  assert(bad.computed > bad.calls);
  std::fprintf(stderr,
    "bounds=%d+500000 eligible=%d pairs=%d triples=%d linear=%d mode1=%d mode2=%d alt1=%d alt2=%d cancelled=%d mutant_extra=%d\n",
    boundaries,eligible,pairs,triples,branches[0],branches[1],branches[2],alternatives[1],alternatives[2],cancellations,bad.computed-bad.calls);
  std::puts("distribution,steps,requested_heads,handoffs,extra_heads");
  const char* names[] = {"peaked","near_pair","tied","mixed"};
  for (int i=0;i<4;++i) {
    const auto& v=totals[i];
    std::printf("%s,%d,%d,%d,%d\n",names[i],v.n,v.calls,v.groups,v.extras);
  }
}
