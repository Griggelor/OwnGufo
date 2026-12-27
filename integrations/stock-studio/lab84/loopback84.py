"""Linux TCP replay with the exact packaged host helper compiled for Linux x64."""
import ctypes
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from unittest.mock import patch

if not __debug__ or len(sys.argv)!=2:
    raise SystemExit("use without -O and with the extracted Adapter/runtime")
root=Path(__file__).resolve().parents[1]
runtime=Path(sys.argv[1]).resolve(strict=True)
adapter=runtime.parent
sys.path.insert(0,str(runtime))
import bridge
import transport80 as wire
assert all(Path(m.__file__).parent==runtime for m in (wire,bridge))
host=(adapter/"host.cpp").read_text()
assert host==(root/"host.cpp").read_text()
snippet=host.split("// @span84 begin")[1].split("// @span84 end")[0]
test=runpy.run_path(str(root/"lab81r1/loopback.py"))
summary=runpy.run_path(str(adapter/"diagnose.py"))["summarize"]
events=[]
def observe(server,native,notes):
    test["exercise"](server,native,notes)
    events.extend(line for line in notes if "event=media_scan84 " in line)

with tempfile.TemporaryDirectory() as work:
    lib=Path(work)/"scan.so"
    subprocess.run(["g++","-x","c++","-std=c++17","-Wall","-Wextra","-Werror","-O2","-msse2",
                    "-fPIC","-shared","-","-o",lib],input=snippet,text=True,check=True)
    scan=wire._bind84(ctypes.CDLL(str(lib)))
    with patch.object(wire,"_SCAN84",scan),patch.dict(test["main"].__globals__,exercise=observe):
        test["main"]()
assert events
stats=summary(events)["media_scan84"]
assert set(stats)=={"sse2"} and stats["sse2"]["scans"]==len(events)
assert stats["sse2"]["uri_bytes"]==stats["sse2"]["images"]*len(test["URI"])
print(json.dumps(stats))
bad=["event=media_scan84 path=private images=1 uri_bytes=1048576",
     "event=media_scan84 path=python images=33 uri_bytes=11234567",
     "event=media_scan84 path=sse2 images=1 uri_bytes=262143",
     "event=media_scan84 path=sse2 images=1 uri_bytes=134217729",
     "event=media_scan84 path=python images=1 uri_bytes=262144 path=sse2"]
out=summary([*events,*bad])
assert out["media_scan84"]==dict(stats,invalid=len(bad)) and "private" not in json.dumps(out)
print("diagnose: 5 invalid observations rejected")
