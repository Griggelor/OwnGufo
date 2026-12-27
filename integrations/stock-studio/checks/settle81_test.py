"""Compile the G81 host path with synthetic model outputs and counted HIP waits.

Run on the unmodified Gufo 4da5cd87 root: python -B checks/settle81_test.py ROOT
Use --sanitize for ASan + UBSan. No device performance or KV recovery claims.
"""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "lab80")]
import draft80r
from native81 import apply as overlay


def function(source, signature):
    return draft80r.part(source, signature, "\n}") + "\n}\n"


def harness(clean):
    def load(leaf, version=overlay):
        name = "src/models/nemochonk_nano/nemochonk_" + leaf
        raw = (clean / name).read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(raw).hexdigest() != overlay.FILES[name][0]:
            raise ValueError(f"unreviewed input {name}")
        return version.transform(name, raw.decode("utf-8"))

    tree_signature = ("std::optional<speculative::SpeculativeVerifier::StepResult>\n"
                      "NemoChonkTargetExecutor::TryVerifyGreedyTree")
    step_signature = "NemoChonkTreeStep RunNemoChonkTreeStep("
    begin_signature = "void NemoChonkTargetExecutor::BeginPass("
    spec = load("speculative.cpp")
    previous = load("speculative.cpp", overlay.previous)
    # The reference uses the original G80 callback, pass and tree function.
    # Both versions share the same counted HIP substitute with the reference
    # running outside a solo scope, so no G81 completion can be published.
    control = (function(load("coupled.cpp", overlay.previous), step_signature) +
               function(previous, begin_signature) + function(previous, tree_signature))
    for symbol in ("RunNemoChonkTreeStep", "TryVerifyGreedyTree", "BeginPass"):
        control = control.replace(symbol, symbol + "80")
    header = load("speculative.hpp")
    engine = load("engine.cpp")
    cost = draft80r.part(load("engine.hpp"), "  struct Cost79 {", "  /// Most MTP drafts")
    coupled = load("coupled.cpp")
    # Keep the pinned reference planner and synthetic head, but execute the
    # actual transformed tree step, top wait, begin callback and SettleAll.
    fixture = draft80r.generate(clean).replace("    verified = rows;", """
    assert(!outstanding);
    outstanding=true;
    verified = rows;""")
    prefix = fixture[:fixture.index("  void MtpDraftTop(")]
    prefix = prefix.replace("int position() const { return 130000; }", """
      std::size_t pos_=130000, mtp_rows_=129999;
      auto position() const { return pos_; }
      auto mtp_rows() const { return mtp_rows_; }
      auto history() const { return std::vector<int>{}; }
    """)
    # Compile both pickers, including the host overload of the HIP header's
    # inline Gumbel calculation. Any new HIP API here needs explicit review.
    header_rules = draft80r.read(clean, "hpp", "1bb3103d0b2a4baaab2e01492b13fc86836a70daf38f97bab80530e62711d526")
    raw = (clean / overlay.BASE / "hip/nemochonk_coupled.hpp").read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != "25a85aeeb243178e043e6a24e67dc31416f6366b9da3b56314ce74186ed31818":
        raise ValueError("unreviewed coupled HIP header")
    gumbel = draft80r.part(raw.decode(), "__host__ __device__", "/// Rows of one CoupledArgmax")
    rules = ("namespace hipk {\n" + gumbel.replace("__host__ __device__", "") + "}\n" +
             function(header_rules, "struct CoupledSampling {") + ";\n" + function(header_rules, "struct Guided {") + ";\n")
    prefix = (prefix[:prefix.index("// No coupled sampling")] + rules + SAMPLER +
              prefix[prefix.index("struct Session {"):])
    pickers = (function(coupled, "CoupledDraft CoupledDraftPick(") +
               function(coupled, "CoupledDraft GuidedDraftPick(") +
               function(coupled, "static CoupledDraft GuidedDraftPick81(") +
               function(coupled, "std::vector<std::int32_t> GuidedForced("))
    for name in ("GuidedDraftPick", "GuidedDraftPick81"):
        signature = "CoupledDraft " + name + "("
        pos = pickers.index("{", pickers.index(signature)) + 1
        pickers = pickers[:pos] + " ++calls" + name + ";" + pickers[pos:]
    begin_decl = draft80r.part(header, "  void BeginPass(", ";") + ";"
    lookup = draft80r.part(spec, "constexpr std::size_t kLookupMinMatch", "}  // namespace")
    return r"""
#include <bit>
#include <string>
#include <chrono>
#include <cstring>
#if defined(__SSE2__) || defined(_M_X64)
#include <emmintrin.h>
#endif
namespace gufo::hip::strict68 { bool Enabled() {return true;} }
""" + prefix + cost + r"""
  static constexpr int kDraftDepth=3, kLookupDepth=7, kMaxDraftTop=8;
  int pre=0, final=0, fault=0;
  bool advance=true, outstanding=false;
  std::size_t max_context() const {return 130000+limit;}
  void Synchronize(std::string_view t) {
    if (t=="draft top") {
      assert(outstanding);
      ++handoffs;
      if (fault==4 && handoffs==2) throw 4;
      outstanding=false;
      if (fault==1) throw 1;
    } else if (t=="accept") {
      ++pre;
      outstanding=false;
      if (fault==2) throw 2;
    } else if (t=="tree accept") {
      ++final;
      assert(outstanding);
      outstanding=false;
      if (fault==3) throw 3;
    } else std::abort();
  }
  void MtpDraftTop(Session&,int,int,int,int*,float*);
  void MtpDraft(Session& s,int token,int i) {
    assert(i==calls && i<limit-1);
    assert(!outstanding);
    outstanding=true;
    ++calls;
    if (i==0 && advance) s.mtp_rows_=s.pos_;
    slots[i]=head(token,i);
    host_out_=host_dev_=&buf;
    buf.top_ids=slots[i].ids.data();
    buf.top_vals=slots[i].logits.data();
  }
  struct Host {int* top_ids; float* top_vals;} buf,*host_dev_,*host_out_;
  int stream_=0, sl_logits_=0, kShortlist=0, sl_ids_=0;
  void SetFrontierLogits(Session&,float*,bool) {}
""" + draft80r.part(fixture, "  void Verify(", "NemoChonkTreeStep RunNemoChonkTreeStep(") + r"""
namespace hipk {
bool TopRowMapSmall(...) {return true;}
void TopRow(...) {std::abort();}
void MapIds(...) {std::abort();}
}
""" + pickers + function(engine, "void Engine::MtpDraftTop(") + function(
        coupled, step_signature) + r"""
namespace speculative {
struct SpeculativeVerifier {
  struct StepResult {
    size_t draft_count, physical_width, accepted_count;
    std::vector<unsigned> emitted_tokens;
    bool operator==(const StepResult&) const=default;
  };
};
}
using Result=speculative::SpeculativeVerifier::StepResult;
constexpr unsigned kVocabRow=1;
struct NemoChonkVerifyShared {
  Engine* engine_;
  std::vector<int> pending_{};
  int settles=0, sessions=1;
  Engine& engine() {return *engine_;}
  int batch_sessions() const {return sessions;}
  void Settle(std::vector<int>) {
    ++settles;
    engine_->outstanding=true;  // simulated pending Accept and frontier write
    pending_.clear();
  }
  void SettleAll();
  float f[8]{};
  float* verify_logits() {return f;}
};
struct Slot {
  bool has_logits=true;
  int writes=0;
  void BeforeWrite(size_t,size_t) {++writes;}
};
struct NemoChonkTargetExecutor {
  NemoChonkVerifyShared* shared_;
  Slot* slot_;
  Session s{};
  std::optional<CoupledSampling> coupled_{};
  bool pending_=false;
  Session& session() {return s;}
""" + begin_decl + r"""
  void BeginPass80(std::uint32_t,std::size_t);
  std::optional<Result> TryVerifyGreedyTree80(unsigned,unsigned,const GuidedDrafting*);
  std::optional<Result> TryVerifyGreedyTree(unsigned,unsigned,const GuidedDrafting*);
  auto VerifyScreen() {return std::optional<float>(0.f);}
  bool invalidate=false;
  bool IsStopToken(unsigned t) {
    // Fault injection: leave positions intact but revoke the proof of
    // completion and mark a new outstanding operation before BeginPass.
    if (invalidate && shared_->engine().verified.empty()) {
      shared_->engine().solo79_->top_ready81=false;
      shared_->engine().outstanding=true;
      return true;
    }
    return !t;
  }
  int scenario=0;
  auto RowPredictions(const float*,std::span<const int> rows,unsigned,int mode,const unsigned*) {
    std::vector<unsigned> best(rows.size(),99999);
    for (int i=0;i<(mode ? 2 : static_cast<int>(rows.size())-1);++i)
      if (scenario!=0 && (scenario!=1 || i==0)) best[i]=rows[i+1];
    if (mode && scenario==2) best[mode-1]=rows[3];
    if (scenario==3) best[0]=0;
    return best;
  }
};
""" + lookup + function(spec, "void NemoChonkVerifyShared::SettleAll()") + function(
        spec, begin_signature) + function(spec, tree_signature) + control + MAIN


SAMPLER = r"""
// The host sampler, tokenizer and grammar outputs are synthetic.
// A forced reasoning token still requires a top. A forced grammar prefix
// can instead fill the chain before any MTP work has been submitted.
int callsGuidedDraftPick=0, callsGuidedDraftPick81=0;
namespace sampling {
using TokenId = unsigned;
struct Vocabulary {
  std::string_view PieceText(TokenId) const {return "x";}
};
struct Constraint {
  Vocabulary storage;
  const Vocabulary* vocabulary=&storage;
};
struct Config {
  const Constraint* constraint;
};
struct SamplerState {
  bool HasConstraint() const { return force_at>=0 || reject; }
  Config config() const {
    static const Constraint c{};
    return {&c};
  }
  std::vector<TokenId> DraftGrammarTokens(size_t n) const {
    return std::vector<TokenId>(accepted==force_at ? std::min(n,kGuidedForcedMin) : 0,9876);
  }
  int accepted=0, force_at=-1, reject=0;
  bool closing=false, fail=false;
  std::optional<TokenId> ForcedToken() const {
    if (closing && !accepted) return 35;
    return {};
  }
  bool AllowsToken(TokenId id) const {
    if (fail) throw 5;
    return !reject || id % reject != 0;
  }
  void Accept(TokenId) { ++accepted; }
};
}
namespace nemochonk::text {
namespace dialect { std::string_view StreamSpelling(std::string_view s) { return s; } }
struct Tokenizer {
  std::optional<unsigned> FindSpecial(std::string_view) const { std::abort(); }
  bool IsStop(unsigned token) const {return !token;}
};
}
struct GuidedDrafting {
  sampling::SamplerState state;
  Guided rule;
  const nemochonk::text::Tokenizer* tok;
};
"""


MAIN = r"""
const GuidedDrafting* configure(NemoChonkTargetExecutor& x, GuidedDrafting& g, int route) {
  static const nemochonk::text::Tokenizer tok{};
  if (route & 1) {
    auto& c=x.coupled_.emplace();
    c.vocab=60000;
    c.temperature=0.6f;
    c.delta=c.temperature*std::log(0.005f);
  }
  if (!(route & 2)) return nullptr;
  g.rule.vocab=60000;
  g.rule.coupled=x.coupled_;
  g.tok=&tok;
  return &g;
}

int main(int argc,char**) {
  const bool fast=argc==1;
  int runs=0, branch[3]{}, heads=0, skips=0, faults=0;
  for (int route=0;route<4;++route)
  for (int lim=4; lim<=8; ++lim)
    for (int stop=-1; stop<7; ++stop)
      for (int shape=0; shape<(route ? 20 : 100); ++shape)
        for (int scenario=0; scenario<5; ++scenario) {
          std::optional<Result> base;
          std::vector<int> rows;
          int accepted=-1, mode=-1, calls=0;
          for (int variant=0; variant<5; ++variant) {
            Engine e(shape,lim,stop,1,false);
            Engine::Cost79 cost;
            cost.trace=variant==2;
            const bool solo=variant>0 && variant<4;
            Engine::Solo79 scope(e,solo ? &cost : nullptr);
            NemoChonkVerifyShared a{&e};
            Slot slot;
            NemoChonkTargetExecutor x{&a,&slot};
            x.scenario=scenario;
            if (variant==3) a.pending_.push_back(1);
            GuidedDrafting g{};
            auto guide=configure(x,g,route);
            g.state.closing=scenario==1;
            g.state.reject=scenario==2 ? 2 : scenario==3 ? 1 : 0;
            callsGuidedDraftPick=callsGuidedDraftPick81=0;
            auto result=variant ? x.TryVerifyGreedyTree(42,lim,guide)
                                : x.TryVerifyGreedyTree80(42,lim,guide);
            const bool skip=fast && solo && variant!=3;
            assert(result && e.handoffs==e.calls && e.calls>0);
            assert(e.final==1 && e.pre==!skip && slot.writes==1 && slot.has_logits);
            assert(!e.outstanding && a.pending_.empty() && a.settles==(variant==3));
            assert(cost.top_ready81==solo && cost.skip81==skip);
            assert(cost.depth==(cost.trace ? e.calls : 0));
            assert(cost.greedy81==(cost.trace && route==0));
            assert(cost.guided81==(cost.trace && guide));
            assert(callsGuidedDraftPick81==(guide && solo && fast ? e.calls : 0));
            assert(callsGuidedDraftPick==(guide && !(solo && fast) ? e.calls : 0));
            assert(cost.saved81>=0 && cost.saved81<e.calls && cost.saved81<=2);
            if (!cost.greedy81) assert(cost.saved81==0);
            skips+=cost.skip81;
            if (!variant) {
              base=result;
              rows=e.verified;
              accepted=e.accepted;
              mode=e.branch;
              calls=e.calls;
              ++branch[mode];
              heads+=calls;
            } else {
              assert(result==base && e.verified==rows && e.calls==calls);
              assert(e.accepted==accepted && e.branch==mode);
            }
          }
          ++runs;
        }
  for (int route=0;route<4;++route)
  for (bool trace : {false,true}) {
    for (int fault=1;fault<=((route & 2) ? 5 : 4);++fault) {
      Engine e(0,8,-1,1,false);
      Engine::Cost79 cost;
      cost.trace=trace;
      Engine::Solo79 scope(e,&cost);
      NemoChonkVerifyShared a{&e};
      Slot slot;
      NemoChonkTargetExecutor x{&a,&slot};
      GuidedDrafting g{};
      auto guide=configure(x,g,route);
      e.fault=fault;
      if (fault==2) a.pending_.push_back(1);
      g.state.fail=fault==5;
      try {x.TryVerifyGreedyTree(42,8,guide);std::abort();}
      catch (int n) {assert(n==fault);}
      assert(slot.writes==(fault==3) && e.verified.empty()==(fault!=3));
      assert(cost.skip81==(fast && fault==3));
      assert(cost.top_ready81==(fault!=1));
      if (fault==4) assert(e.handoffs==2 && !e.pre && cost.depth==int(trace));
      if (fault==2) assert(a.settles==1 && e.pre==1);
      ++faults;
    }
    for (int variant=0;variant<4;++variant) {
      Engine e(0,8,-1,1,false);
      Engine::Cost79 cost;
      cost.trace=trace;
      Engine::Solo79 scope(e,&cost);
      NemoChonkVerifyShared a{&e};
      Slot slot;
      NemoChonkTargetExecutor x{&a,&slot};
      GuidedDrafting g{};
      if (variant==0) x.pending_=true;
      if (variant==1) a.sessions=2;
      if (variant==2) e.advance=false;
      if (variant==3) x.invalidate=true;
      assert(x.TryVerifyGreedyTree(42,8,configure(x,g,route)));
      assert(!cost.skip81 && e.pre==1 && e.final==1 && e.handoffs>0);
    }
    if (route & 2)
    for (int at : {0,1})
    for (bool pending : {false,true}) {
      Engine e(0,8,-1,1,false);
      Engine::Cost79 cost;
      cost.trace=trace;
      Engine::Solo79 scope(e,&cost);
      NemoChonkVerifyShared a{&e};
      Slot slot;
      NemoChonkTargetExecutor x{&a,&slot};
      GuidedDrafting g{};
      g.state.force_at=at;
      if (pending) a.pending_.push_back(1);
      if (!at) e.outstanding=true; // no draft wait to clear earlier device work
      assert(x.TryVerifyGreedyTree(42,8,configure(x,g,route)));
      assert(e.calls==at && e.handoffs==at && e.verified.size()==5u+at);
      assert(cost.top_ready81==bool(at) && cost.guided81==(trace && at));
      assert(!cost.greedy81 && cost.depth==(trace ? at : 0));
      assert(cost.skip81==(fast && at && !pending));
      assert(e.pre==!cost.skip81 && e.final==1 && a.settles==pending && !e.outstanding);
    }
  }
  Engine e(0,8,-1,1,false);
  Engine::Cost79 cost;
  Engine::Solo79 scope(e,&cost);
  NemoChonkVerifyShared a{&e};
  Slot slot;
  NemoChonkTargetExecutor x{&a,&slot};
  assert(!x.TryVerifyGreedyTree(42,3,nullptr) && !e.handoffs);
  x.BeginPass(130000,1);
  assert(e.pre==1);
  try {x.BeginPass(129999,1,true);std::abort();} catch (std::logic_error&) {}
  try {x.BeginPass(130000,9,true);std::abort();} catch (std::runtime_error&) {}
  assert(slot.writes==1);
  assert(branch[0] && branch[1] && branch[2]);
  printf("fast=%d runs=%d modes=%d,%d,%d heads=%d routes=4 variants=5 skips=%d faults=%d exclusions=32 forced=16 boundaries=4\n",
         fast,runs,branch[0],branch[1],branch[2],heads,skips,faults);
}
"""


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("upstream", type=Path)
    cli.add_argument("--sanitize", action="store_true")
    args = cli.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / ("probe.exe" if os.name == "nt" else "probe")
        flags = ["-O3"]
        if args.sanitize:
            flags = ["-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie"]
        subprocess.run([os.environ.get("CXX", "g++"), "-std=c++20", "-Wall", "-Wextra", "-Werror",
                        "-ffp-contract=off", *flags, "-x", "c++", "-", "-o", str(exe)],
                       input=harness(args.upstream), text=True, check=True, timeout=120)
        env = os.environ.copy()
        env.pop("OWNGUFO_BASE81", None)
        subprocess.run([exe], check=True, timeout=60, env=env)
        subprocess.run([exe, "base"], check=True, timeout=60,
                       env={**env, "OWNGUFO_BASE81": "1"})
