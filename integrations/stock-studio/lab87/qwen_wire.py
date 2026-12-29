"""G82 family loopback using a synthetic six-PNG envelope with field byte counts.

The backend returns a prescribed token count. This tests adapter transport,
guard handling and error/success framing, not a tokenizer or GPU.
"""
from base64 import b64encode
from contextlib import closing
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

if not __debug__ or len(sys.argv) != 2:
    raise SystemExit("use without -O and with Adapter/runtime")
root = Path(sys.argv[1]).resolve(strict=True)
sys.path.insert(0,str(root))
import bridge as b
import adapter_config
import memory_watch
assert all(Path(m.__file__).resolve().parent == root for m in (b, memory_watch, b.transport80, adapter_config))


def png(index, size):
    def chunk(name, data):
        return struct.pack(">I",len(data))+name+data+struct.pack(">I",zlib.crc32(name+data))
    header = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR",struct.pack(">IIBBBBB",1,1,8,2,0,0,0))
    image = chunk(b"IDAT", zlib.compress(bytes((0,index,90,128)))) + chunk(b"IEND",b"")
    # Ancillary PNG text chunk fixes the wire length without private images.
    fill = size//4*3-len(header)-len(image)-12
    data = header+chunk(b"tEXt",b"Test\0"+b"x"*(fill-5))+image
    url = "data:image/png;base64,"+b64encode(data).decode()
    assert len(url) == size+22
    return dict(type="image_url",image_url=dict(url=url))


def envelope():
    text = dict(type="text",text="")
    parts = [png(i,size) for i,size in enumerate([368212]*5+[368224])]
    body = dict(messages=[dict(role="user",content=[text,*parts])])
    text["text"] = "x" * (2862698-len(b.encode(body)))
    raw = b.encode(dict(body,verbose=True,timings_per_token=True,response_fields=["id_slot"]))
    assert len(raw) == 2862768 and len(b.encode(body)) == 2862698
    return raw, b.encode(body)


class Receiver(http.server.BaseHTTPRequestHandler):
    def log_message(self,*_):
        pass

    def do_POST(self):
        raw = self.rfile.read(int(self.headers["Content-Length"]))
        self.server.records.append((self.path,raw))
        if self.path == b.COUNT:
            output = b.encode(dict(input_tokens=123644))
        else:
            watch = self.server.watch
            watch.check((14091,102121,4645,30,32843,3886))
            if self.server.cut:
                watch.check((13302,101151,None,None,None,4654))
                self.close_connection = True
                return
            output = b.encode(dict(ok=True))
        self.send_response(200)
        self.send_header("Content-Length",str(len(output)))
        self.end_headers()
        self.wfile.write(output)


def main():
    raw, expected = envelope()
    notes, killed = [], []
    args = SimpleNamespace(port=0, ctx_size=262112, reasoning_budget=None, chat_template_kwargs=None)
    with http.server.ThreadingHTTPServer((b.HOST,0),Receiver) as backend, \
            b.StudioServer(args,"synthetic-key") as proxy, \
            patch.object(b,"owns_listener",return_value=True), patch.object(b,"note",notes.append), \
            patch.object(b,"child_cpu_seconds",return_value=None):
        proxy.proc = SimpleNamespace(poll=lambda:None,kill=lambda:killed.append(1))
        proxy.watch = backend.watch = memory_watch._Watch(proxy.proc, notes.append, guard=True)
        proxy.inner = backend.server_port
        proxy.live.set()
        for srv in (backend,proxy):
            threading.Thread(target=srv.serve_forever,daemon=True,kwargs={"poll_interval":.01}).start()
        try:
            for cut in (False,True):
                backend.cut, backend.records = cut, []
                with closing(http.client.HTTPConnection(b.HOST,proxy.server_port,timeout=10)) as client:
                    client.request("POST",b.CHAT,raw,{"Authorization":"Bearer synthetic-key"})
                    reply = client.getresponse()
                    result = json.loads(reply.read())
                    assert reply.status == (503 if cut else 200)
                    if cut:
                        assert result["error"]["code"]=="memory_guard" and "4096" in result["error"]["message"]
                    else:
                        assert result=={"ok":True}
                proxy.drain_post()
                assert backend.records == [(b.COUNT,expected),(b.CHAT,expected)]
                assert len(killed)==int(cut)
        finally:
            for srv in (backend,proxy):
                srv.shutdown()
    for route in ("count","chat"):
        assert notes.count(f"event=media_wire81 route={route} images=6 uri_bytes=2209416 output_bytes=2862698")==2
    assert notes.count("event=memory_stop phase=chat reason=shared action=requested")==1
    assert not any("synthetic-key" in line or "data:image" in line for line in notes)
    print(adapter_config.ADAPTER_REVISION, "PASS six PNGs, 2862768 -> 2862698 bytes, count == chat twice, 200 then guarded 503")


if __name__=="__main__":
    main()
