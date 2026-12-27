"""Linux loopback with real HTTP, simulated native calls and no model.
python3 -I -B lab81r1/loopback.py [unpacked/Adapter/runtime]
"""
import hashlib
import http.client
import http.server
import json
import os
from pathlib import Path
import sys
import threading
import time
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlsplit

if not __debug__ or len(sys.argv)>2:
    raise SystemExit("use without -O and with at most one runtime path")
src = Path(sys.argv[1]).resolve(strict=True) if len(sys.argv)==2 else Path(__file__).resolve().parents[1]
sys.path.insert(0,str(src))
import bridge

assert Path(bridge.__file__).parent.resolve()==src
URI = "data:image/png;base64,"+"Ab+/"*262144
ROUTES = [bridge.CHAT, bridge.COUNT, "/apply-template", "/v1/responses", "/v1/responses/input_tokens"]


def encode(data):
    return json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode()


def digest(body):
    return hashlib.sha256(encode(dict(body,reasoning_budget_tokens=0))).digest()


class Native(http.server.BaseHTTPRequestHandler):
    def log_message(self,*a):
        pass

    def do_POST(self):
        n = int(self.headers["Content-Length"])
        assert self.headers.get_all("Content-Length")==[str(n)] and "Transfer-Encoding" not in self.headers
        if "stall" in self.path:
            self.server.blocked.set()
            self.server.resume.wait(6)
            return
        raw = self.rfile.read(n)
        assert len(raw)==n
        self.server.requests.append((self.path,hashlib.sha256(raw).digest()))
        path = urlsplit(self.path).path
        response = {bridge.COUNT:{"input_tokens":7}, "/apply-template":{"prompt":"Á🦉"}}.get(path, {"ok":True})
        if "studio_tokens=1" in self.path:
            response.update(tokens=[12,13,14])
        data = encode(response)
        self.send_response(200)
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def send(c,path,data):
    c.request("POST",path,encode(data),{"Authorization":"Bearer example"})


def ask(c,path,data):
    send(c,path,data)
    result = c.getresponse()
    body = result.read()
    assert result.status==200
    return json.loads(body)


def exercise(server,native,notes):
    def client():
        return http.client.HTTPConnection(bridge.HOST,server.server_port,timeout=5)

    before = len(os.listdir("/proc/self/fd"))
    tokens = {"content":"Á🦉","add_special":True}
    for i in range(50):
        path = ROUTES[i%5]
        key = "input" if path.startswith("/v1/responses") else "messages"
        body = {key:[{"image_url":URI,"text":"汉 🦉","index":i}],"seed":i}
        query = "?a=not-logged%2B%2F&b=2" if i%2 else ""
        expected = [(path+query,digest(body))]
        if path==bridge.CHAT:
            expected.insert(0,(bridge.COUNT,digest(body)))
        native.requests.clear()
        c = client()
        ans = ask(c,path+query,body)
        if path=="/apply-template" and not query:
            assert ans=={"prompt":"Á🦉"} and c.sock is not None
            ids = ask(c,"/tokenize",tokens)
            assert ids["tokens"]==[None]*7 and ids["studio_count_only"] is True
            expected.append((bridge.COUNT,digest(body)))
        c.close()
        assert native.requests==expected
    server.drain_post()
    assert sum(x.startswith("event=media_wire81") for x in notes)==65
    assert all("not-logged" not in x and "data:image/" not in x for x in notes)
    server.args.prepared_ids = True
    c = client()
    body = {"messages":[{"url":URI}]}
    native.requests.clear()
    assert ask(c,"/apply-template",body)=={"prompt":"Á🦉"}
    c.close()
    assert native.requests==[("/apply-template?studio_tokens=1",digest(body))]
    c = client()
    assert ask(c,"/tokenize",tokens)=={"tokens":[12,13,14]}
    c.close()
    server.drain_post()
    start = len(notes)
    c = client()
    send(c,"/v1/responses?stall=1",{"input":[{"url":URI}]*16})
    assert native.blocked.wait(2)
    clock = time.monotonic()
    c.close()
    server.drain_post(timeout=2)
    elapsed = time.monotonic()-clock
    assert any("adapter_cancel phase=sending" in x for x in notes[start:])
    assert not any("media_wire81" in x for x in notes[start:])
    native.resume.set()
    c = client()
    assert ask(c,bridge.CHAT,body)=={"ok":True}
    c.close()
    server.drain_post()
    print(json.dumps(dict(exact_sends=65,prepared_ids=True,cancel_ms=round(elapsed*1000,2),
                          recovery=True,fds=[before,len(os.listdir("/proc/self/fd"))])))


def main():
    notes = []
    native = http.server.ThreadingHTTPServer((bridge.HOST,0),Native)
    native.blocked, native.resume, native.requests = threading.Event(),threading.Event(),[]
    server = bridge.StudioServer(SimpleNamespace(port=0,reasoning_budget=0,chat_template_kwargs=None,
                                ctx_size=4096,prepared_ids=False),"example")
    server.proc = SimpleNamespace(poll=lambda:None)
    server.watch = SimpleNamespace(admits=lambda:True,phase=lambda p:None)
    server.inner = native.server_port
    server.live.set()
    with patch.object(bridge,"note",notes.append), patch.object(bridge,"owns_listener",lambda *a:True), \
            patch.object(bridge,"cpu_snapshot",lambda *a:None):
        for s in (server,native):
            threading.Thread(target=s.serve_forever,daemon=True).start()
        try:
            exercise(server,native,notes)
        finally:
            native.resume.set()
            for s in (server,native):
                s.shutdown()
                s.server_close()


if __name__=="__main__":
    main()
