"""Loopback-Gegenprobe zur tatsächlichen Studio-Weiterleitung, ohne Modell."""
from contextlib import contextmanager
import http.client
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT
if "--runtime" in sys.argv:
    i = sys.argv.index("--runtime")
    if i+1 == len(sys.argv) or "--baseline" in sys.argv:
        raise SystemExit("use --runtime <Adapter/runtime> without --baseline")
    RUNTIME = Path(sys.argv[i+1]).resolve(strict=True)
    del sys.argv[i:i+2]
sys.path.insert(0, str(RUNTIME))
import bridge
import vision
import adapter_config
for module in (bridge, vision, adapter_config, bridge.transport80):
    if Path(module.__file__).resolve().parent != RUNTIME:
        raise RuntimeError("runtime mismatch")
# Expose the test-only projector fixture after importing the product.
sys.path.insert(1, str(ROOT))
import vision_fixture

AUTH = {"Authorization": "Bearer synthetic"}
RESP = "/v1/responses"
PING = b": ping\n\n"
DONE = b"data: [DONE]\n\n"
END = b"0\r\n\r\n"
CHAT_BODY = {"messages": [{"role": "user", "content": "synthetic"}], "stream": True}
RESPONSE_BODY = {"input": "synthetic", "stream": True}
BASELINE = "--baseline" in sys.argv


def terminal(kind, status):
    payload = {"type": "response." + kind, "sequence_number": 2,
               "response": {"status": status, "output": []}}
    return b"event: response." + kind.encode() + b"\ndata: " + bridge.encode(payload) + b"\n\n"


def baseline_response_end(event):
    # Historical type-only check for the specific synthetic, single-line
    # responses below. This is deliberately not a general SSE parser.
    name, raw = event.rstrip(b"\r\n").split(b"\n", 1)
    if json.loads(raw.removeprefix(b"data: "))["type"] != name.removeprefix(b"event: ").decode():
        raise http.client.IncompleteRead(b"")
    return True


class Engine(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        state = self.server
        body = self.rfile.read(int(self.headers["Content-Length"]))
        state.calls.append((self.path, body))
        if self.path == bridge.COUNT:
            response = b'{"input_tokens":8}'
            self.send_response(200)
            self.send_header("Content-Length", str(len(response)))
            self.end_headers()
            self.wfile.write(response)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Transfer-Encoding", "chunked")
        self.send_header("Connection", "close")
        self.end_headers()
        for data in state.blocks:
            self.wfile.write(b"%x\r\n" % len(data) + data + b"\r\n")
        if state.tail is not None:
            self.wfile.write(state.tail)
            return
        # The client disconnects after the first visible frame. Nothing should
        # need a second piece of output to discover that it has gone away.
        state.sent.set()
        self.connection.settimeout(4)
        try:
            if self.connection.recv(1):
                return
        except ConnectionResetError:
            pass
        except TimeoutError:
            return
        state.disconnected.set()


@contextmanager
def pair():
    args = SimpleNamespace(port=0, ctx_size=8192, chat_template_kwargs=None, reasoning_budget=None)
    with ThreadingHTTPServer((bridge.HOST, 0), Engine) as back, bridge.StudioServer(args, "synthetic") as front:
        back.sent = threading.Event()
        back.disconnected = threading.Event()
        back.calls = []
        front.inner = back.server_port
        front.proc = SimpleNamespace(pid=os.getpid(), poll=lambda: None)
        front.watch = SimpleNamespace(admits=lambda: True, phase=lambda phase: None)
        front.live.set()
        threads = [threading.Thread(target=s.serve_forever, args=(.01,)) for s in (front, back)]
        with patch.object(bridge, "note", lambda line: None), patch.object(bridge, "child_cpu_seconds", return_value=None):
            for thread in threads:
                thread.start()
            try:
                yield front, back
            finally:
                front.shutdown()
                back.shutdown()
                for thread in threads:
                    thread.join(2)
                    if thread.is_alive():
                        raise RuntimeError("loopback server still running")


def send(front, back, path, blocks, tail):
    back.blocks, back.tail = blocks, tail
    conn = http.client.HTTPConnection(bridge.HOST, front.server_port, timeout=5)
    body = CHAT_BODY if path == bridge.CHAT else RESPONSE_BODY
    try:
        conn.request("POST", path, bridge.encode(body), AUTH)
        with conn.getresponse() as response:
            if response.status != 200 or not response.chunked:
                raise RuntimeError("unexpected route or framing")
            if tail is None:
                prefix = response.read(len(PING))
                if not back.sent.wait(2):
                    raise RuntimeError("upstream did not send terminal")
                return prefix
            try:
                return "complete", response.read()
            except http.client.IncompleteRead as exc:
                return "cut", exc.partial
    finally:
        conn.close()


class Adapter(unittest.TestCase):
    def test_http_end_at_every_cut(self):
        if BASELINE:
            # Only replace the upstream reader class. The real connect,
            # request count, handler, relay and client remain in the path.
            self.enterContext(patch.object(bridge, "GufoResponse", http.client.HTTPResponse, create=True))
        with pair() as (front, back):
            for path, end in ((bridge.CHAT, DONE), (RESP, terminal("completed", "completed"))):
                for i in range(len(END)+1):
                    with self.subTest(path=path, end_bytes=i):
                        result = send(front, back, path, [PING, end], END[:i])
                        # Baseline documents the historical CPython tolerance.
                        complete = i > 0 if BASELINE else i == len(END)
                        self.assertEqual(result, ("complete", PING+end) if complete else ("cut", PING))
            paths = [path for path, _ in back.calls]
            self.assertEqual(paths, [bridge.COUNT, bridge.CHAT]*6 + [RESP]*6)
            for i in range(0,12,2):
                self.assertEqual(back.calls[i][1], back.calls[i+1][1])

    def test_mixed_newlines_with_and_without_http_end(self):
        if BASELINE:
            # 84c8b617 accepted a terminal only with two equal line endings.
            old = tuple(b"data:" + space + b"[DONE]" + newline*2
                        for space in (b" ", b"") for newline in (b"\n", b"\r\n"))
            self.enterContext(patch.object(bridge, "CHAT_ENDINGS", old))
        with pair() as (front, back):
            for gap in (b"", b" "):
                for sep in (b"\n\r\n", b"\r\n\n"):
                    marker = b"data:" + gap + b"[DONE]" + sep
                    for tail in (b"", END):
                        with self.subTest(gap=gap, sep=sep, complete=bool(tail)):
                            result = send(front, back, bridge.CHAT, [PING, marker[:-2], marker[-2:]], tail)
                            if BASELINE:
                                # Premature SSE success, followed by an HTTP error.
                                self.assertEqual(result, ("cut", PING+marker))
                            elif tail:
                                self.assertEqual(result, ("complete", PING+marker))
                            else:
                                self.assertEqual(result, ("cut", PING))

    def test_terminal_consistency_and_prefix(self):
        with pair() as (front, back):
            for kind in ("completed", "incomplete", "failed"):
                end = terminal(kind, kind)
                self.assertEqual(send(front, back, RESP, [PING, end[:3], end[3:], PING], END),
                                 ("complete", PING+end))
                self.assertEqual(send(front, back, RESP, [PING, end, end], END), ("cut", PING))

    def test_response_status_conflict(self):
        if BASELINE:
            self.enterContext(patch.object(bridge, "response_end", baseline_response_end))
        with pair() as (front, back):
            conflict = terminal("completed", "failed")
            self.assertEqual(send(front, back, RESP, [PING, conflict], END),
                             ("complete", PING+conflict) if BASELINE else ("cut", PING))

    def test_cancel_during_terminal_hold_and_recover(self):
        with pair() as (front, back):
            self.assertEqual(send(front, back, bridge.CHAT, [PING, DONE], None), PING)
            self.assertTrue(back.disconnected.wait(3))
            self.assertEqual(send(front, back, bridge.CHAT, [PING, DONE], END), ("complete", PING+DONE))
            self.assertEqual([p for p, _ in back.calls], [bridge.COUNT, bridge.CHAT]*2)

    def test_layout_dispatched_by_profile(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            projector = folder / vision.PROJECTOR
            for nano in (True, False):
                vision_fixture.write_projector(projector, nano=nano)
                self.assertEqual(vision.choose_projector(None, [folder], nano, True), (projector, False))
                with self.assertRaises(ValueError):
                    vision.choose_projector(None, [folder], not nano, True)


if __name__ == "__main__":
    if BASELINE:
        sys.argv.remove("--baseline")
    print("baseline" if BASELINE else "active", sys.version.split()[0], flush=True)
    unittest.main()
