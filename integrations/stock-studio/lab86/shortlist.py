"""Replay Gufo #2652 sign-head layouts from a pinned, unmodified source tree."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
BASE = Path("src/models/nemochonk_nano/hip")
PINS = {
    "hpp": "c7be2692d01301dc5a6ba850fcbc79837d520f52310ac07bb81909e59dac32c4",
    "hip": "a6644efd6180c1b52d8fb57d372d110b0382c42e33999b7f1c856b1a177cd7cf",
}


def source(root, ext):
    raw = (root/BASE/("nemochonk_draft_head."+ext)).read_bytes().replace(b"\r\n",b"\n")
    if hashlib.sha256(raw).hexdigest()!=PINS[ext]:
        raise ValueError("use gufo 07845ea9b080a8cc385db3e0661faa05cd445d28")
    return raw.decode()


def generate(root, device):
    header = source(root,"hpp")
    impl = source(root,"hip")
    sign = header[header.index("__host__ __device__ constexpr int SignRow("):]
    sign = sign[:sign.index("\n}")+2]
    result = ('#define DEVICE86\n#include "src/models/nemochonk_nano/hip/nemochonk_kernels.hpp"\n'
              'using gufo::models::nemochonk::hipk::Q8Matrix;\n' if device else
              "#define __host__\n#define __device__\n")
    result += '#include <cmath>\n#include <cstdint>\n#include <cstddef>\n'
    decl = header[header.index("struct SignMatrix {"):header.index("/// The energy")]
    result += "constexpr int kSignDims=1536, kSignChunk=2048;\n" + decl
    body = impl[impl.index("namespace {"):impl.rindex("}  // namespace gufo::")]
    # Use the same kernels and compilation flags. Only change slot mapping.
    for name, mapping in (("ordered86", "return slot;"),
                          ("interleaved86", None),
                          ("skew86", """if (n!=262144) return slot;
  const int local=slot%2048;
  return 128*local+((slot/2048)^(local&127));""")):
        fn = sign if mapping is None else sign[:sign.index("{")+1]+"\n  "+mapping+"\n}"
        result += "namespace " + name + " {\n"+fn+"\n"+(body if device else "")+"\n}\n"
    return result+(HERE/"trial.inc").read_text(encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("--emit-hip",type=Path)
    parser.add_argument("--sanitize",action="store_true")
    args = parser.parse_args()
    code = generate(args.root,bool(args.emit_hip))
    if args.emit_hip:
        args.emit_hip.parent.mkdir(parents=True,exist_ok=True)
        args.emit_hip.write_text(code,encoding="utf-8")
        return
    flags = ["-fsanitize=address,undefined","-fno-sanitize-recover=all","-no-pie"] if args.sanitize else []
    with tempfile.TemporaryDirectory() as work:
        exe=Path(work)/"shortlist"
        subprocess.run(["g++","-std=c++20","-O3","-Wall","-Wextra","-Werror","-Wno-unused-parameter",
                        *flags,"-x","c++","-","-o",exe],input=code,text=True,check=True,timeout=120)
        actual = subprocess.run([exe],check=True,timeout=120,stdout=subprocess.PIPE,text=True).stdout
        if actual != (HERE/"cpu.txt").read_text(encoding="ascii"):
            raise ValueError("unexpected CPU transcript")
        print(actual,end="")


if __name__=="__main__":
    main()
