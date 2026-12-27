"""Portable x64 check of the actual SSE2 span helper on the Studio image path."""
import ctypes as c
import gc
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time
import tracemalloc

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import bridge
import transport80 as wire


def check(ok):
    if not ok:
        raise AssertionError("host84")


def source():
    return (ROOT/"host.cpp").read_text().split("// @span84 begin")[1].split("// @span84 end")[0]


def validate(scan):
    count=0
    for start in range(16):
        for size in (1,15,16,17,31,32,63,64,65,127,128,129,257):
            raw=b'\0'*start+b'a'*size+b'\xff'
            end=start+size
            check(scan(raw,len(raw),start,end)==1)
            for i in range(size):
                for byte in (0,31,34,92,128,255):
                    buf=raw[:start+i]+bytes([byte])+raw[start+i+1:]
                    check(scan(buf,len(buf),start,end)==0)
                    count+=1
    for x in range(256):
        data=bytes([x])*65
        check(scan(data,65,0,65)==(32<=x<128 and x not in (34,92)))
    for a,b in ((0,0),(2,1),(0,3),(2,2),(0,-1),(-1,2)):
        check(scan(b"ab",2,a,b)==0)
    print("scan",count,"positions, 256 byte classes, 6 bounds PASS")
    wire._SCAN84=scan
    try:
        for i in (0,1,7,63,127,65535,262144,1048575):
            for bad in (b'\\u0000',b'\\n',b'\\\\',b'\x1f',b'\xf0\x9f\x8c\x9e',b'\xff',b'\\"'):
                raw=(b'{"messages":[{"url":"data:image/png;base64,'+b'A'*i+bad+b'B'*(1048576-i)+b'"}]}')
                def result(fast):
                    wire._SCAN84=fast
                    try:
                        data=bridge.translate(bridge.CHAT,raw,budget=2,_wire=True)
                        return data if type(data) is bytes else b''.join(data)
                    except (ValueError,TypeError):
                        return None
                check(result(scan)==result(None))
        print("56 Unicode, escaping and malformed input comparisons PASS")
    finally:
        wire._SCAN84=None


def abba(a,b,expect,iterations=3):
    results=[]
    for fn in (a,b):
        gc.collect()
        tracemalloc.start()
        x=fn()
        peak=tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        check(x==expect)
        results.append([peak,[]])
        del x
    for i in [0,1,1,0]*iterations:
        t=time.perf_counter_ns()
        x=(a,b)[i]()
        results[i][1].append((time.perf_counter_ns()-t)/1e6)
        check(x==expect)
        del x
    return [dict(peak_bytes=p,median_ms=round(statistics.median(ts),3),
                 ms=[round(t,3) for t in ts]) for p,ts in results]


def images(scan,mib):
    raw=bridge.encode(dict(messages=[dict(content=[dict(text="汉🙂"+" agent"*80000),
             dict(image_url={"url":"data:image/png;base64,"+"ABCD"*(mib<<18)})])],verbose=True))
    expected=hashlib.sha256(bridge.encode(dict(messages=json.loads(raw)["messages"]))).digest()
    def prepare(fn):
        wire._SCAN84=fn
        result=bridge.translate(bridge.CHAT,raw,_wire=True)
        check(isinstance(result,wire.WireBody))
        return result
    class Same:
        def __eq__(self,body):
            h=hashlib.sha256()
            for span in body:
                h.update(span)
            return h.digest()==expected
    return abba(lambda:prepare(None),lambda:prepare(scan),Same(),5)


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as work:
        lib=Path(work)/"scan.so"
        subprocess.run(["g++","-x","c++","-std=c++17","-Wall","-Wextra","-Werror","-O2","-msse2",
                        "-fPIC","-shared","-","-o",lib],input=source(),text=True,check=True)
        scan=wire._bind84(c.CDLL(str(lib)))
        validate(scan)
        if "--bench" in sys.argv:
            bridge.note=lambda _:None
            for mib in (1,8,32):
                print(json.dumps(dict(mib=mib, image=images(scan,mib))),flush=True)
