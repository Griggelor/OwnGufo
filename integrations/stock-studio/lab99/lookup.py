"""Exercise the actual G89 scan and feedback. Keep lab98 unchanged as control."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from lab98.lookup.host import fixture
from lookup88parse import parse


def source(tree):
    text = fixture(tree)
    for old,new in [
        ("turn==1 || turn==2", "turn==0 || turn==3"),
        ("assert(out.size()==(len>=16?7:3));",
         "assert(out.size()==(slot.p.trial ? 0u : (len>=16?7u:3u)));"),
        ("std::optional<Selection>{},true,false,start());\n  }\n  // 262144",
         "std::optional<Selection>{},!out.empty(),out.empty(),start());\n  }\n  // 262144"),
        ("for(int turn=0;turn<4;++turn){", """
  // Stopped samples do not teach. Price full emitted tokens, not hits alone.
  if(enabled){
    Lookup88 stop;
    stop.Start(true,true,false);
    auto result=LookupDrafts(h,12,3,7,nullptr,nullptr,nullptr,&stop,true);
    assert(result.empty() && stop.p.via_mtp);
    stop.Report(h,Step{0,0,{{12}},true},std::optional<Selection>{},false,true,start());
    assert(!stop.band.mtp.count && !stop.band.rounds);
    for(int faster:{0,1}){
      Lookup88 trained;
      for(int turn=0;turn<16;++turn){
        trained.Start(true,true,false);
        const auto tokens=LookupDrafts(h,12,3,7,nullptr,nullptr,nullptr,&trained,true);
        const bool mtp=turn<4 ? (turn==0 || turn==3) : bool(faster) != (turn%8==7);
        assert(tokens.empty()==mtp && trained.p.via_mtp==mtp);
        trained.band.Update(mtp, mtp==bool(faster) ? 3000 : 2000,
                            mtp==bool(faster) ? 3 : 1, 3, mtp==bool(faster) ? 2 : 0);
      }
    }
  }
  for(int turn=0;turn<4;++turn){""")]:
        assert text.count(old)==1,old
        text = text.replace(old,new)
    return text


def run(tree):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"lookup"
        subprocess.run(["g++","-x","c++","-std=c++20","-Wall","-Wextra","-Werror",
                        "-O1","-no-pie","-fsanitize=address,undefined","-fno-sanitize-recover=all",
                        "-o",str(path),"-"],input=source(tree),text=True,check=True)
        for enabled, profile, cross in ((0,0,0),(1,0,0),(0,1,0),(1,1,0),(0,1,1)):
            env = dict(os.environ, OWNGUFO_LOOKUP88=str(enabled),
                       OWNGUFO_PROFILE87=str(profile),CROSS_CHECK=str(cross))
            run = subprocess.run([str(path)],capture_output=True,env=env,text=True,timeout=60)
            assert run.returncode==0,run.stderr[-1000:]
            if not profile:
                assert not run.stderr
                continue
            lines = run.stderr.splitlines()
            if cross:
                assert sum(" bonus=1 " in s for s in lines)>250
                continue
            events=[parse(line) for line in lines]
            assert all(events)
            if enabled:
                assert events[0]["stop"] and not events[0]["trained"]
                events=events[1:]
            assert [v["via_mtp"] for v in events[:4]] == [enabled,0,0,enabled]
            assert [v["match"] for v in events[-8:]] == [8,11,12,15,16,32,8,0]
            assert [v["via_mtp"] for v in events[-8:]] == [0,0,enabled,enabled,0,0,0,0]
            assert [v["bonus"] for v in events if v["opened"]] == [1,2,1,1]
            assert all(not v["trial"] for v in events if v["match"]>=16)
    print("G89 lookup PASS. Order, stop, cost, exploration, protected bands and reference scan.")


if __name__=="__main__":
    run(Path(sys.argv[1]))
