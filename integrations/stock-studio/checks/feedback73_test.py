"""Compile the transformed Nano feedback, Begin and prefix paths, CPU only.
The sampler decisions, tokenizer, session positions and verifier counts are fixtures.
No model inference, GPU execution, sampling math or acceptance-rate claim.
"""
import hashlib
import importlib.util
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def part(src, start, end):
    i = src.index(start)
    return src[i:src.index(end, i)]


def harness(clean):
    spec = importlib.util.spec_from_file_location("overlay73", ROOT / "native73/apply.py")
    overlay = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(overlay)

    def patched(path):
        data = (clean / path).read_bytes()
        if hashlib.sha256(data).hexdigest() != overlay.FILES[path][0]:
            raise ValueError(f"Unexpected clean input {path}")
        return overlay.transform(path, data.decode())

    hdr = patched(overlay.DRAFT)
    engine = patched(overlay.ENGINE)
    src = patched(overlay.SPEC)
    runner = patched(overlay.prev.prev.RUNNER)
    strict = (ROOT / "native68/strict_vram.hpp").read_text()
    constants = "".join(re.search(rf"  static constexpr int {key} = .*?;\n", engine)[0]
                        for key in ("kMaxVerifyRows", "kDraftDepth", "kLookupDepth"))
    return r"""
#include <algorithm>
#include <bit>
#include <cassert>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <optional>
#include <span>
#include <string_view>
#include <vector>
#if defined(__SSE2__) || defined(_M_X64)
#include <emmintrin.h>
#endif
namespace gufo::hip::strict68 {
""" + part(strict, 'inline bool Enabled()', '\ninline Bytes Remaining') + r"""
}
namespace sampling {using TokenId=std::uint32_t;}
using Tokens=std::vector<sampling::TokenId>;
namespace speculative {
struct DraftProposal {
  std::size_t start_pos{}, candidates_per_token{};
  Tokens tokens, candidate_ids;
  std::vector<float> candidate_probabilities;
};
}
""" + part(hdr, 'struct NanoFeedback73 {', 'class NemoChonkSlot;') + part(
        src, 'constexpr std::size_t kLookupMinMatch', '\n}  // namespace') + r"""
struct Engine {
""" + constants + r"""
  std::size_t cap=128;
  std::size_t max_context() const { return cap; }
};
struct Session {
  std::vector<std::int32_t> history_;
  std::size_t pos=0;
  std::size_t position() const {return pos;}
  std::size_t mtp_rows() const {return pos-1;}
""" + part(engine, '  [[nodiscard]] std::span<const std::int32_t> history()', '  void SetHistory(') + r"""
};
struct Fixture {
  Session s;
  Session& session(){return s;}
  Engine e;
  Engine& engine(){return e;}
  int batch=1;
  int batch_sessions() const {return batch;}
  Fixture& tokenizer(){return *this;}
  std::size_t VocabSize() const {return 1024;}
};
struct Guide {Tokens state;};
constexpr std::size_t kGuidedForcedMin=3;
Tokens GuidedForced(const Tokens& t,Fixture&,std::size_t){return t;}
struct NemoChonkMtpDraftBackend {
  Fixture* shared_;
  Fixture* slot_;
  bool coupled_=false;
  std::optional<Guide> guide_={};
""" + part(hdr, '  static constexpr std::size_t kSampledCandidates', '  NemoChonkMtpDraftBackend(') + r"""
  int Begin(std::span<const sampling::TokenId>, std::uint32_t, std::uint32_t, int,
            bool, speculative::DraftProposal&);
};
""" + part(src, 'int NemoChonkMtpDraftBackend::Begin(', '\nnamespace {') + r"""
struct Working {
  bool logprobs=false, greedy=true;
  const Working& config() const {return *this;}
  bool can_use_unmodified_argmax() const {return greedy;}
};
struct State {
  NemoChonkMtpDraftBackend* drafter;
  Session& session(){return drafter->slot_->session();}
  std::optional<int> pending=42;
  struct Verifier {int n=0;void BeginRequest(){++n;}} test;
  Verifier* verifier=&test;
};
void reuse(State& st, std::span<const unsigned> prefix) {
""" + part(runner[runner.index('  void PreparePrefixReuse('):],
           '    if (st.drafter)', '\n  }') + r"""
}
void restore(Session& session, std::span<const int> prompt, std::size_t offset){
""" + part(runner, '    if (session.history().size() != offset)', '    st.pending.reset();') + r"""
}
void start(State& st, Working working, bool coupled, bool guided){
""" + part(runner, '          st.drafter->feedback73.Start(', '          // The tree reports') + r"""
}
void finish(State& st, unsigned proposed, unsigned accepted){
  struct {unsigned draft_count, accepted_count;} result{proposed,accepted};
  struct {unsigned draft_tokens, draft_accepted_tokens;} step;
""" + part(runner, '    step.draft_tokens = result.draft_count;', '    step.execution_plan') + part(
        runner, '        st.drafter->feedback73.Finish(', '\n') + r"""
}
int main(){
  Fixture f;
  NemoChonkMtpDraftBackend backend{&f,&f,false,{},{}};
  State st{&backend,42,{}};
  auto& fb=backend.feedback73;
  using Source=NanoFeedback73::Source;
  const bool strict=gufo::hip::strict68::Enabled();
  Tokens prefix={1,2,3,4,5,6,7,8,90,91,92,93,94,95,96,0,1,2,3,4,5,6,7};
  reuse(st,prefix);
  f.s.pos=prefix.size();
  assert(!st.pending && st.test.n==1);
  prefix[1]=80;
  assert(f.s.history()[1]==2);
  auto propose=[&](unsigned budget=7,bool sampled=false){
    speculative::DraftProposal p;
    const unsigned pending=8;
    const int depth=backend.Begin({&pending,1},f.s.pos,budget,7,sampled,p);
    assert(depth==0 && p.start_pos==f.s.pos);
    return p;
  };
  auto credit=[&](){
    for(int i=0;i<2;++i){
      start(st,{},false,false);
      auto p=propose();
      assert((p.tokens==Tokens{90,91,92}) && fb.source==Source::Lookup && !fb.expanded);
      finish(st,3,3);
    }
  };
  credit();
  start(st,{},false,false);
  auto p=propose();
  assert(p.tokens.size()==(strict?7:3) && fb.expanded==strict);
  finish(st,p.tokens.size(),1);
  assert(!fb.streak);
  if(!strict) return 0;
  for(unsigned budget=1;budget<=7;++budget){
    fb.streak=2;
    start(st,{},false,false);
    assert(propose(budget).tokens.size()==budget && fb.expanded==(budget>3));
    finish(st,budget,budget);
    assert(fb.streak==(budget>=3?2u:0u));
  }
  f.e.cap=f.s.pos+5;
  start(st,{},false,false);
  assert(propose().tokens.size()==4 && fb.expanded);
  finish(st,4,4);
  f.e.cap=128;
  for(int mode=0;mode<5;++mode){
    fb.streak=2;
    backend.coupled_=mode==0;
    if(mode==1) backend.guide_=Guide{}; else backend.guide_.reset();
    f.batch=mode==4?2:1;
    start(st,{mode==2,mode!=3},mode==0,mode==1);
    auto q=propose(7,mode==3);
    assert(q.tokens.size()==3 && !fb.expanded);
    if(mode==3){
      assert(q.candidates_per_token==32 && q.candidate_ids.size()==96);
      assert(q.candidate_probabilities.size()==96);
      for(unsigned j=0;j<96;++j){
        assert(q.candidate_ids[j]==90+j/32+j%32);
        assert(q.candidate_probabilities[j]==(j%32==0?1.0F:0.0F));
      }
    }
    finish(st,3,3);
    if(mode!=4) assert(!fb.streak);
  }
  f.batch=1;
  fb.streak=2;
  start(st,{},false,false);
  assert(propose(7,true).tokens.size()==3 && !fb.expanded);
  finish(st,3,0);
  backend.guide_=Guide{{7,6,5}};
  start(st,{},false,true);
  assert((propose().tokens==Tokens{7,6,5}) && fb.source==Source::Guided);
  finish(st,3,3);
  backend.guide_.reset();
  credit();
  reuse(st,prefix);
  assert(!fb.streak && st.test.n==2 && f.s.history()[1]==80);
  start(st,{},false,false);
  speculative::DraftProposal miss;
  const unsigned pending=8;
  assert(backend.Begin({&pending,1},f.s.pos,7,7,false,miss)==7 && miss.tokens.empty());
  assert(fb.source==Source::Mtp);
  finish(st,3,2);
  start(st,{},false,false);
  finish(st,5,1);
  start(st,{},false,false);
  finish(st,0,0);
  const int prompt[]={-1,2,3,4};
  restore(f.s,prompt,3);
  assert((f.s.history_==std::vector<int>{-1,2,3}));
  restore(f.s,prompt,0);
  assert(f.s.history().empty());
  reuse(st,{});
  assert(f.s.history().empty());
}
"""


def main(clean):
    code = harness(clean)
    with tempfile.TemporaryDirectory() as tmp:
        cpp, exe = Path(tmp)/"feedback.cpp", Path(tmp)/"feedback.exe"
        cpp.write_text(code)
        subprocess.run([os.environ.get("CXX","g++"), "-std=c++20", "-Wall", "-Wextra",
                        "-Werror", "-O1", "-fsanitize=undefined", "-fno-sanitize-recover=all",
                        cpp, "-o", exe], check=True, timeout=60)
        for strict, trace in (("1","1"), ("1","0"), ("0","1"), ("1","10")):
            env = dict(os.environ, OWNGUFO_TRACE73=trace, OWNGUFO_STRICT_VRAM=strict)
            proc = subprocess.run([exe], cwd=tmp, env=env, text=True, capture_output=True, timeout=15)
            assert not proc.returncode, proc.stderr
            lines = proc.stderr.splitlines()
            assert lines.count("event=nano_lookup hit=1") == int(strict), lines
            events = [line for line in lines if line.startswith("event=nano_drafts ")]
            assert len(lines) == len(events) + int(strict), lines
            if trace != "1":
                assert not events
                continue
            parsed = [re.fullmatch(r"event=nano_drafts source=(\w+) proposed=(\d+) "
                                   r"accepted=(\d+) us=\d+ expanded=([01])", line) for line in events]
            assert all(parsed), events
            rows = [m.groups() for m in parsed]
            assert rows[:2] == [("lookup","3","3","0")]*2
            if strict == "1":
                expected = [("lookup","3","3","0")] * 2 + [("lookup","7","1","1")]
                expected += [("lookup", str(n), str(n), str(int(n > 3))) for n in range(1,8)]
                expected += [("lookup","4","4","1")] + [("lookup","3","3","0")] * 5
                expected += [("lookup","3","0","0"), ("guided","3","3","0")]
                expected += [("lookup","3","3","0")] * 2
                expected += [("mtp","3","2","0"), ("tree","5","1","0")]
                assert rows == expected, rows
            else:
                assert rows[2:] == [("lookup","3","1","0")]
    print("G73 prefix reuse, Nano Begin, feedback, sampled candidates and trace: PASS")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
