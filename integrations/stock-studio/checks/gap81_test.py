"""Check G81 handoff observations against the G80R2 CPU simulation and field parser.

python3 -B checks/gap81_test.py /path/to/clean/gufo [--sanitize]
The heads and requests are synthetic. No GPU work or wall-time gain is inferred.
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
import field70
import gap80r2
import metrics79
from native81 import apply
from test_evidence73 import run81


def harness(clean):
    def load(leaf):
        name = apply.BASE + "nemochonk_" + leaf
        raw = (clean / name).read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(raw).hexdigest() != apply.FILES[name][0]:
            raise ValueError(f"unreviewed input {name}")
        return apply.transform(name, raw.decode("utf-8"))

    part = draft80r.part
    cost = part(load("engine.hpp"), "  struct Cost79 {", "  /// Most MTP drafts")
    finish = part(load("speculative.hpp"), "struct NanoFeedback73 {", "class NemoChonkSlot;")
    step = "NemoChonkTreeStep RunNemoChonkTreeStep("
    current = part(load("coupled.cpp"), step, "}  // namespace gufo::models")
    # Retain G80R2's pinned planner, synthetic head and original tree as
    # a control. Only the single-fetch candidate gets G81 observations.
    gap80r2.intervals()
    source = gap80r2.generate(clean)
    source = source[:source.index("void check_bound(")]
    source = source.replace("struct Engine {", "struct Engine {\n" + cost)
    run = source[source.index("Result execute("):]
    candidate = run.replace("Result execute(", "Result observed(")
    return ("#include <chrono>\n" + source.replace(step, step.replace("Step(", "Step80("))
            .replace("auto r = RunNemoChonkTreeStep(", "auto r = RunNemoChonkTreeStep80(")
            + "CoupledDraft GuidedDraftPick81(...) { std::abort(); }\n"
            + current + candidate + finish + CHECK)


CHECK = r"""
using Cost = Engine::Cost79;
Top row(float second, float third) {
  Top t{};
  for (int i=0; i<8; ++i) t.ids[i]=100+i;
  t.logits.fill(-third);
  t.logits[0]=0;
  t.logits[1]=-second;
  return t;
}
void see(Cost& c, int step, const Top& t) {
  c.Observe81(step, t.ids.data(), t.logits.data(), 8);
}

void boundaries() {
  // Hand-derived lower bounds at and immediately below the cutoffs.
  const auto below=[](float x){ return std::nextafter(x, 0.f); };
  struct Case {Top t; int first, later;};
  const Case cases[] = {
    {row(0,0),0,0}, {row(0,9),45,35}, {row(below(1.5f),9),45,35},
    {row(1.5f,9),64,55}, {row(below(3),9),64,55}, {row(3,9),80,73},
    {row(3,below(9)),0,0}, {row(below(7),8),0,0}, {row(7,7),82,75},
    {row(7,9),82,75}, {row(1000,1000),82,75}
  };
  for (auto& a : cases) for (auto& b : cases) {
    Cost c;
    c.trace=true;
    see(c,0,a.t);
    assert(c.greedy81 && c.saved81==0 && c.reach81==a.first);
    see(c,1,b.t);
    assert(c.saved81==(a.first!=0) && c.reach81==a.first*b.later);
    see(c,2,a.t);
    int expected=(a.first!=0)+(a.first*b.later>=4000);
    assert(c.saved81==expected);
    see(c,3,b.t);
    assert(c.saved81==expected);
  }
  // 4000 is between two reachable products. Test comparison direction
  // separately from the table, by injecting a state at the exact boundary.
  for (int step : {1,2}) for (int delta : {-1,0,1}) {
    Cost c;
    c.trace=c.greedy81=true;
    c.saved81=step-1;
    c.reach81=(step==1 ? 45 : 4000)+delta;
    see(c,step,row(7,7));
    assert(c.saved81==step-1+(delta>=0));
  }
  // A malformed row cannot authorize a further transfer. A transfer
  // already observed before reading its contents still counts.
  for (int step : {0,1}) for (int i=0; i<8; ++i) for (int fault=0; fault<4; ++fault) {
    Cost c;
    c.trace=true;
    if (step) see(c,0,row(7,7));
    auto t=row(7,7);
    if (fault==0) t.ids[i]=-1;
    if (fault==1) t.logits[i]=std::numeric_limits<float>::quiet_NaN();
    if (fault==2) t.logits[i]=std::numeric_limits<float>::infinity();
    if (fault==3) t.logits[i]=i ? 10.f : -10.f;
    see(c,step,t);
    assert(!c.reach81 && c.saved81==step);
    see(c,step+1,row(7,7));
    assert(c.saved81==step);
  }
  Cost off;
  see(off,0,row(7,7));
  off.trace=true;
  for (int i : {-1,1,2,3}) see(off,i,row(7,7));
  const auto valid=row(7,7);
  for (int k : {0,7,9}) off.Observe81(0,valid.ids.data(),valid.logits.data(),k);
  assert(!off.greedy81 && !off.saved81);
}

void compare() {
  int heads[4]{}, possible[4]{}, runs[4]{};
  for (int shape=0; shape<100; ++shape)
    for (int limit=1; limit<=8; ++limit)
      for (int stop=-1; stop<7; ++stop)
        for (int scenario=0; scenario<5; ++scenario) {
          Engine ref(shape,limit,stop,2,false), actual(shape,limit,stop,1,false);
          Cost c;
          c.trace=true;
          Engine::Solo79 scope(actual,&c);
          assert(execute(ref,scenario)==observed(actual,scenario));
          assert(actual.calls==ref.evaluated && actual.handoffs==actual.calls);
          assert(c.greedy81==(actual.calls>0) && c.saved81==actual.calls-ref.handoffs);
          int bucket=std::min(shape,3);
          ++runs[bucket];
          heads[bucket]+=actual.calls;
          possible[bucket]+=c.saved81;
        }
  // Independent totals from the archived G80R2 experiment.
  const int count[]={320,320,320,31040}, calls[]={840,490,280,50180}, savings[]={360,210,0,21180};
  for (int i=0;i<4;++i)
    assert(runs[i]==count[i] && heads[i]==calls[i] && possible[i]==savings[i]);
  for (int stop=0;stop<3;++stop) {
    Engine e(0,8,-1,1,false);
    Cost c;
    c.trace=true;
    Engine::Solo79 scope(e,&c);
    int token=42;
    for (int i=0;i<=stop;++i) token=e.head(token,i).ids[0];
    e.extra_stop=token;
    observed(e,4);
    assert(token>0 && e.calls==stop+1 && c.saved81==stop);
  }
}

// Real Finish/Report output. The synthetic widths and accepted counts
// match the independent HTTP counters in test_evidence73.run81.
void reports() {
  using Source=NanoFeedback73::Source;
  Cost absent;
  absent.Report("tree",1,1,10);
  absent.trace=true;
  absent.Report("tree",1,1,10);
  absent.passes=2;
  absent.Report("tree",1,1,10);
  auto report=[](Source source, int depth, int proposed, int accepted, bool probe) {
    NanoFeedback73 feedback;
    feedback.Start(source==Source::Tree);
    feedback.source=source;
    feedback.expanded=source==Source::Lookup;
    Cost c;
    c.trace=true;
    c.lookup81=probe && Cost::Fast81();
    c.skip81=source==Source::Tree && Cost::Fast81();
    for (int i=0;i<depth;++i) {
      c.BeginDraft();
      c.BeginWait();
      c.EndDraft();
      if (source==Source::Tree) see(c,i,row(7,7));
    }
    c.BeginVerify(proposed+1,0);
    c.Settled();
    feedback.Finish(proposed,accepted,c);
  };
  report(Source::Tree,1,0,0,false);
  report(Source::Tree,5,5,2,true);
  report(Source::Mtp,3,3,1,false);
  report(Source::Tree,4,4,2,false);
  report(Source::Mtp,3,3,0,false);
  report(Source::Lookup,0,3,2,true);
  report(Source::Guided,0,2,1,false);
}
int main() {
  boundaries();
  compare();
  reports();
}
"""


def evidence(log, fast):
    measured = log.splitlines()
    if len(measured) != 13:
        raise AssertionError(log)
    fixture = run81(fast)
    keep = [line for line in fixture if not line.startswith(("event=nano_cost79 ", "event=nano_drafts "))]
    pos = next(i for i, line in enumerate(keep) if line.startswith("event=nano_index79 ")) + 1
    lines = keep[:pos] + measured + keep[pos:]
    report = field70.evaluate(lines, measure=True)
    if report["verdict"] != "pass":
        raise AssertionError(report["reasons"])
    profile, = metrics79.summarize(report)
    expected = dict(rounds=7, head_calls=16, greedy_rounds=3, greedy_calls=10,
                    guided_calls=0, guided_rounds=0, coupled_calls=0, coupled_rounds=0,
                    skipped_syncs=fast*3, probes=fast*2, eligible_handoffs=4,
                    mode=fast, eligible_pct_of_greedy_calls=40.0)
    if profile.get("host81") != expected:
        raise AssertionError(profile)
    # A stop at depth one has no following host return. A forged eligible
    # transfer there must fail even though all proposal totals still match.
    bad = lines.copy()
    bad[pos] = bad[pos].replace("possible81=0", "possible81=1")
    if "verify_cost_marker" not in field70.evaluate(bad, measure=True)["reasons"]:
        raise AssertionError("impossible handoff survived field evaluation")
    print(f"PASS fast={fast} cases=32000 heads=51790 possible=21750 reports=7 field_mutation=detected")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("clean", type=Path)
    cli.add_argument("--sanitize", action="store_true")
    args = cli.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / ("probe.exe" if os.name == "nt" else "probe")
        flags = ["-O3"]
        if args.sanitize:
            flags = ["-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie"]
        subprocess.run([os.environ.get("CXX", "g++"), "-std=c++20", "-Wall", "-Wextra", "-Werror",
                        "-ffp-contract=off", *flags, "-x", "c++", "-", "-o", str(exe)],
                       input=harness(args.clean), text=True, check=True, timeout=120)
        for fast in (1, 0):
            env = dict(os.environ, OWNGUFO_TRACE73="1")
            env.pop("OWNGUFO_BASE81", None)
            if not fast:
                env["OWNGUFO_BASE81"] = "1"
            result = subprocess.run([exe], env=env, stderr=subprocess.PIPE, text=True, timeout=60)
            if result.returncode:
                raise RuntimeError(result.stderr)
            evidence(result.stderr, fast)
