"""Replay two distinct same-size PNGs with an identical rendered tool prompt over TCP."""
import base64
from contextlib import closing
import hashlib
import http.client
import http.server
import json
from pathlib import Path
import struct
import sys
import threading
from types import SimpleNamespace
from unittest.mock import patch
import zlib

if not __debug__ or len(sys.argv)!=2:
    raise SystemExit("use without -O and with Adapter/runtime")
runtime = Path(sys.argv[1]).resolve(strict=True)
sys.path.insert(0,str(runtime))
import bridge as b
assert Path(b.__file__).parent.resolve()==runtime


def png(color):
    def chunk(key,data):
        return struct.pack(">I",len(data))+key+data+struct.pack(">I",zlib.crc32(key+data))
    raw = (b"\x00"+color*512)*512
    data = (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",512,512,8,2,0,0,0))
            +chunk(b"IDAT",zlib.compress(raw,level=0))+chunk(b"IEND",b""))
    return "data:image/png;base64,"+base64.b64encode(data).decode()


def body(image):
    return dict(messages=[dict(role="user",content=[
        dict(type="image_url",image_url=dict(url=image)),dict(type="text",text="Größe?")])],
        tools=[dict(type="function",function=dict(name="measure85",parameters={"type":"object"}))])


A, B = png(b"\xff\x01\x00"), png(b"\x00\x01\xff")
assert len(A)==len(B)>1<<20 and A!=B
PROMPT = "<s>🧰<image>" + ('\n{"private85":"Grüße\\n☀"}'*20000)
PROBE = dict(content="a \n<s>",add_special=False,parse_special=False,with_pieces=True)
ASK = dict(content=PROMPT,add_special=True)
SENTINELS = {hashlib.sha256(b.encode(dict(body(img),reasoning_budget_tokens=0))).digest():n
             for img,n in ((A,130000),(B,7381))}


class Backend(http.server.BaseHTTPRequestHandler):
    def log_message(self,*a):
        pass

    def do_POST(self):
        raw = self.rfile.read(int(self.headers["Content-Length"]))
        assert not self.headers.get("Transfer-Encoding")
        digest = hashlib.sha256(raw).digest()
        status = 200
        if self.path=="/tokenize":
            assert json.loads(raw)==PROBE
            status = 400
            out = dict(error=dict(code="invalid_request",type="invalid_request_error",
                                  message="'parse_special' is supported only as true"))
        else:
            assert digest in SENTINELS
            assert self.path in (b.COUNT,"/apply-template")
            self.server.sent.append((self.path,digest))
            out=dict(prompt=PROMPT) if self.path=="/apply-template" else dict(input_tokens=SENTINELS[digest])
        packet=b.encode(out)
        self.send_response(status)
        self.send_header("Content-Length",str(len(packet)))
        self.end_headers()
        self.wfile.write(packet)


def post(client,path,data,status=200,*,alternate=False):
    payload = json.dumps(data).encode() if alternate else b.encode(data)
    client.request("POST",path,payload,{"Authorization":"Bearer local-test"})
    response=client.getresponse()
    content=json.loads(response.read())
    assert response.status==status
    return content


def run(server,native,events):
    for alternate in (False,True):
        for img,expected in ((A,130000),(B,7381),(A,130000)):
            with closing(http.client.HTTPConnection(b.HOST,server.server_port,timeout=10)) as client:
                assert post(client,b.COUNT,body(img))=={"input_tokens":expected}
                assert post(client,"/apply-template",body(img))=={"prompt":PROMPT}
                sock=client.sock
                post(client,"/tokenize",PROBE,400)
                assert sock and sock is client.sock
                result=post(client,"/tokenize",ASK,alternate=alternate)
                assert result==dict(studio_count_only=True,input_tokens=expected,tokens=[None]*expected)
                direct,render,paired=native.sent[-3:]
                assert direct==paired==(b.COUNT,render[1]) and render[0]=="/apply-template"
    server.drain_post()
    assert len(native.sent)==18 and server.pair_gate.acquire(blocking=False)
    server.pair_gate.release()
    assert events.count("event=studio_pair85 match=wire")==events.count("event=studio_pair85 match=parsed")==3
    assert sum(x.startswith("event=media_wire81") for x in events)==18
    assert all(not any(s in e for s in ("private85","data:image/","measure85","local-test")) for e in events)
    print("PASS 2 PNGs A-B-A twice, 18 original payloads, 6 probes, wire=3 parsed=3")


def main():
    events=[]
    with http.server.ThreadingHTTPServer((b.HOST,0),Backend) as native, \
            b.StudioServer(SimpleNamespace(port=0,reasoning_budget=0,chat_template_kwargs=None,
                                          ctx_size=131072,prepared_ids=False),"local-test") as server, \
            patch.object(b,"note",events.append), patch.object(b,"owns_listener",lambda *a:True):
        native.sent=[]
        server.proc=SimpleNamespace(poll=lambda:None)
        server.watch=SimpleNamespace(admits=lambda:True,phase=lambda p:None)
        server.inner=native.server_port
        server.live.set()
        for s in (server,native):
            threading.Thread(target=s.serve_forever,daemon=True).start()
        try:
            run(server,native,events)
        finally:
            for s in (server,native):
                s.shutdown()


if __name__=="__main__":
    main()
