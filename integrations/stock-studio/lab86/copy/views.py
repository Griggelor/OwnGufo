"""Replay Gufo PR 2664 with a byte tokenizer and the PR 2652 verifier."""
from pathlib import Path
import argparse
import os
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import run

PINS={
    "text/nemochonk_copy_views.cpp":"f0e68cc8080ba5f4fdece76227bbd4e4a21116f12d10be83db6d0622c9810347",
    "text/nemochonk_copy_views.hpp":"8678cd1fddd6c53fe8ca2869bb732ef795df2e30fe4f1df5114b243b76221635",
    "nemochonk_speculative.cpp":"2d5f8004afd2d262e0c60ba8a36608f7a685301482f35a0cdfe94d23661b99ed",
    "nemochonk_coupled.hpp":"cba3f57fc2c26e6cac4941cfa3ada5a16aa66ad47e7e0baa5c31675606f4c446",
    "tests/text/nemochonk_copy_views_test.cpp":"657079cfe99e162b764be0e35c01af9f28480c6d7c7b845da28e7f295b329ef9",
}


def once(code,old,new):
    if code.count(old)!=1:
        raise ValueError(old)
    return code.replace(old,new)


def variant(header,code,flat):
    # Count both hash buckets/nodes and the occurrence chains. Exclude the
    # identical token vectors, thread state, re-encoding and all fixtures.
    header=once(header,"std::vector<std::uint32_t> prev;","Index86 prev;")
    header=once(header,"std::unordered_map<std::uint64_t, std::uint32_t> last;",
                "Index86 last;" if flat else "Map86 last;")
    if flat:
        code=once(code,"last.reserve(tok.size());", """if (tok.size() > 2u*1024*1024)
    throw std::length_error("index limit");
  last.assign(2*tok.size()+1,kNone);""")
        start=code.index("    const auto [it, added]")
        end=code.index("\n  }\n}",start)
        code=once(code,code[start:end],"""    std::size_t slot = h % last.size();
    unsigned probes = 0;
    while(last[slot] != kNone &&
          !std::equal(tok.begin()+i+1-kKey,tok.begin()+i+1,tok.begin()+last[slot]+1-kKey)) {
      if (++probes >= 64) throw std::length_error("probe limit");
      if (++slot == last.size()) slot=0;
    }
    prev[i] = last[slot];
    last[slot] = static_cast<std::uint32_t>(i);""")
        start=code.index("  const auto it = last.find")
        end=code.index("  std::size_t best",start)
        code=once(code,code[start:end],"""  std::size_t slot = h % last.size();
  for(unsigned probes=0;;) {
    auto e=last[slot];
    if(e==kNone) return out;
    bool same=true;
    for(std::size_t k=0;k<kKey;++k) same &= tok[e-k]==at(n-1-k);
    if(same) break;
    if(++probes>=64) return out;
    if(++slot==last.size()) slot=0;
  }
""")
        code=once(code,"e = it->second;","e = last[slot];")
    return header,code


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("clean","new","pr2664"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--sanitize",action="store_true")
    args=parser.parse_args()
    files={f:run.read(args.pr2664/run.MODEL/f,pin) for f,pin in PINS.items()}
    select=files["nemochonk_speculative.cpp"]
    start=select.index("ContextCopy WithViewCopy(")
    test=files["tests/text/nemochonk_copy_views_test.cpp"]
    with tempfile.TemporaryDirectory() as work:
        tmp=Path(work)
        run.generate(tmp,args.clean,args.new)
        (tmp/"select.inc").write_text(run.lines(files["nemochonk_coupled.hpp"],368,368)
                                    +select[start:select.index("\n}",start)+2])
        (tmp/"tests.inc").write_text(test[test.index("namespace nt ="):test.index("// The share of")])
        folder=tmp/run.MODEL/"text"
        folder.mkdir(parents=True)
        (folder/"nemochonk_tokenizer.hpp").write_text("// byte tokenizer in views.inc\n")
        harness=(HERE/"probe.cpp").read_text()
        harness=once(harness,"Search FindCopy, const Tokens& target","auto FindCopy, const Tokens& target")
        (tmp/"probe.cpp").write_text(harness[:harness.index("int main(")]+'#include "views.inc"\n')
        base=None
        for flat in (False,True):
            h,c=variant(files["text/nemochonk_copy_views.hpp"],files["text/nemochonk_copy_views.cpp"],flat)
            (folder/"nemochonk_copy_views.hpp").write_text(h)
            (folder/"nemochonk_copy_views.cpp").write_text(c)
            flags=(["-O1","-fsanitize=address,undefined","-fno-sanitize-recover=all","-no-pie"]
                   if args.sanitize else ["-O3"])
            exe=tmp/"views"
            subprocess.run([os.getenv("CXX","g++"),"-std=c++20","-pthread","-Wall","-Wextra","-Werror",
                            "-I",tmp,"-I",HERE,*flags,tmp/"probe.cpp","-o",exe],check=True,timeout=140)
            trace=tmp/("flat.txt" if flat else "upstream.txt")
            output=subprocess.run([exe,trace],text=True,capture_output=True,timeout=240)
            if output.returncode or output.stderr:
                raise ValueError((output.returncode,output.stderr[:1500]))
            if flat and trace.read_bytes()!=(tmp/"upstream.txt").read_bytes():
                raise ValueError("lookup drift")
            print("flat" if flat else "original",output.stdout,sep="\n",end="",flush=True)
            result=output.stdout.split("index_bytes=")
            if len(result)!=2:
                raise ValueError("incomplete")
            if base is not None and (base[0]!=result[0] or int(base[1])<=int(result[1])):
                raise ValueError("output drift or no index savings")
            base=result


if __name__=="__main__":
    main()
