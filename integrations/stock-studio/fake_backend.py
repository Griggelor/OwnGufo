"""Synthetic child for lifecycle and HTTP tests. Never ship this file."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import socket
import sys
import threading
import time

def flag(key):
    return sys.argv[sys.argv.index(key) + 1]

ALIAS = flag("--served-model-name")
CONTEXT = int(flag("--context"))
assert flag("--host") == "127.0.0.1" and flag("--sessions") == "1"
assert not {"--mmap", "--no-mmap", "-ngl", "--gufo-native-loading", "--nano-queues"}.intersection(sys.argv)
assert not {"--spec-default", "--chat-template-kwargs", "--spec-type"}.intersection(sys.argv)
VISION = ALIAS != "test-text"
assert "--no-mmproj-auto" not in sys.argv
assert sys.argv.count("--speculative") == 1 and sys.argv.count("--mmproj") == int(VISION)
assert sys.argv.count("--mtp-model") + sys.argv.count("--dflash-model") == 1
mode = flag("--speculative")
assert mode in ("mtp", "dflash2") and (not VISION or flag("--mmproj").endswith("mmproj-BF16.gguf"))
assert flag("--mtp-model" if mode == "mtp" else "--dflash-model")
assert ("Qwen" in flag("--model")) == (mode == "dflash2")
assert "LLAMA_API_KEY" not in __import__("os").environ


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, value, code=200):
        data = json.dumps(value).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        assert not self.headers.get("Authorization")
        if self.path == "/v1/slots":
            return self.send({"counting": self.server.counting.wait(timeout=2)})
        if self.path == "/slots":
            return self.send({"cancelled": self.server.cancelled.wait(timeout=2)})
        if self.path == "/ready":
            return self.send({"status": "ready", "model": ALIAS})
        if self.path == "/v1/models":
            return self.send({"data": [{"id": ALIAS, "context_length": CONTEXT,
                                        "architecture": {"input_modalities": ["text", "image"] if VISION else ["text"]}}]})
        if self.path == "/props":
            return self.send({"total_slots": 1, "model_alias": ALIAS, "default_generation_settings": {"n_ctx": CONTEXT}, "modalities": {"vision": VISION}})
        self.send({}, 404)

    def do_POST(self):
        assert not self.headers.get("Authorization")
        raw = self.rfile.read(int(self.headers["Content-Length"]))
        body = json.loads(raw)
        if self.path in ("/v1/responses", "/v1/completions") and body.get("stream"):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            if self.path == "/v1/responses":
                assert body["reasoning"]["effort"] == "max"
                end = b'event: response.completed\ndata: {"type":"response.completed"}\n\n'
            else:
                end = b"data: [DONE]\n\n"
            for part in (b": ping\n\n", end[:5], end[5:], b": ping\n\n"):
                self.wfile.write(b"%x\r\n" % len(part) + part + b"\r\n")
            if body.get("seed") != 85:
                self.wfile.write(b"0\r\n\r\n")
            return
        if self.path == "/v1/chat/completions/input_tokens":
            if body.get("seed") == 81:
                self.server.counting.set()
                self.connection.settimeout(4)
                try:
                    if not self.connection.recv(1):
                        self.server.cancelled.set()
                except ConnectionError:
                    self.server.cancelled.set()
                return
            if body.get("seed") == 82:
                return self.send({"input_tokens": 0})
            if body.get("seed") in (45, 46, 47, 48):
                assert self.server.render == raw
                return self.send({"input_tokens": {45:7381, 46:-1, 47:130000, 48:262144}[body["seed"]]})
            if body.get("seed") == 74:
                self.server.payload = raw
                # The JSON parses, but the upstream transfer did not finish.
                self.send_response(200)
                self.send_header("Content-Length", "100")
                self.end_headers()
                self.wfile.write(b'{"input_tokens":42}')
                return
            count = CONTEXT if body.get("seed") == 9 else 1191
            self.server.payload = raw
            return self.send({"input_tokens": count})
        if self.path == "/v1/chat/completions":
            assert self.server.payload == raw
            if ALIAS == "gufo-nano" and CONTEXT == 8192 and body.get("max_tokens") == 96:
                assert body["chat_template_kwargs"]["enable_thinking"] is False
                assert not os.getenv("OWNGUFO_FIELD_TEST")
                print("event=completed method=POST path=/v1/chat/completions status=200 outcome=completed "
                      "generated_tokens=16 draft_rounds=4 draft_proposed=18 finish=stop", file=sys.stderr, flush=True)
                text = body["messages"][0]["content"].splitlines()[-1]
                return self.send({"choices": [{"message":{"role":"assistant", "content":text},
                                               "finish_reason":"stop"}]})
            if body.get("seed") == 9:
                return self.send({"bad": True}, 500)
            if body.get("seed") == 10:
                return self.send({"error": {"code": "test_rejection"}}, 422)
            seed = body.get("seed")
            if seed == 80:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                self.wfile.write(b"data: 1\n\n")
                self.wfile.flush()
                self.connection.settimeout(4)
                try:
                    if not self.connection.recv(1):
                        self.server.cancelled.set()
                except ConnectionError:
                    self.server.cancelled.set()
                return
            if seed in (73, 74, 75, 76, 77, 79):
                seen = self.server.seen
                if seed in seen:
                    seen.append(seed)
                    return self.send({"error": "unexpected retry"}, 409)
                seen.append(seed)
                self.send_response(200)
                if seed == 75:
                    self.send_header("Content-Length", "50")
                    self.end_headers()
                    self.wfile.write(b'{"partial":true}')
                    return
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("X-Request-ID", f"fake-{seed}")
                if seed in (77, 79):
                    self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()
                if seed in (77, 79):
                    self.wfile.write(b"9\r\ndata: 1\n\n\r\n")  # missing zero chunk
                    if seed == 79:
                        for part in (b"da", b"ta: [DONE]\n", b"\n"):
                            self.wfile.write(b"%x\r\n" % len(part) + part + b"\r\n")
                    return
                self.wfile.write(b'data: {"content":"data: [DONE]"}\n\n')
                if seed == 76:
                    self.wfile.write(b"data: [DONE]\r\n\r\n")
                    self.wfile.flush()
                    self.connection.shutdown(socket.SHUT_WR)
                    os._exit(0)
                return
            if seed == 78:
                return self.send(self.server.seen)
            if seed in (69, 70, 71, 72):
                assert mode == "mtp"
                if seed >= 71:
                    assert getattr(self.server, "failed_step", None) == seed - 2
                    self.server.failed_step = None
                    return self.send(body)
                if getattr(self.server, "failed_step", None) is not None:
                    self.server.failed_step = "replayed"
                    return self.send({"error": "unexpected retry"}, 409)
                self.server.failed_step = seed
                error = json.dumps({"error": {"message": "synthetic GPU wait", "type": "server_error",
                                               "code": "test_step_failed"}}, separators=(",", ":")).encode()
                streaming = body.get("stream")
                self.send_response(200 if streaming else 500)
                self.send_header("Content-Type", "text/event-stream" if streaming else "application/json")
                self.send_header("X-Request-ID", f"fake-{seed}")
                self.end_headers()
                if streaming:
                    self.wfile.write(b'data: {"choices":[{"index":0,"delta":{"content":"partial"}}]}\n\n')
                    self.wfile.flush()
                    self.wfile.write(b"data: " + error + b"\n\ndata: [DONE]\n\n")
                else:
                    self.wfile.write(error)
                return
            if not body.get("stream"):
                return self.send(body)
            assert body["stream_options"] == {"include_usage": True}
            args = body["messages"][1]["tool_calls"][0]["function"]["arguments"]
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for i, part in enumerate((args[:9], args[9:])):
                fn = {"arguments": part}
                call = {"index": 0, "function": fn}
                if not i:
                    fn["name"] = "mock-update"
                    call.update({"id": "test-id", "type": "function"})
                frame = {"choices": [{"index": 0, "delta": {"tool_calls": [call]}}]}
                data = ("data: " + json.dumps(frame, ensure_ascii=False) + "\r\n\r\n").encode()
                for byte in data:
                    self.wfile.write(bytes([byte]))
                time.sleep(.02)
            self.wfile.write(b'data: {"choices":[{"index":0,"delta":{},"finish_reason":"tool_calls"}]}\n\ndata: [DONE]\n\n')
            return
        if self.path in ("/apply-template?studio_tokens=1","/apply-template"):
            if body.get("seed") in (45, 46, 47, 48):
                self.server.render = raw
                return self.send({"prompt": "stock ☀ <image>"})
            if body.get("seed") == 10:
                return self.send({"prompt": "bad", "tokens": None})
            return self.send({"prompt": "☀ / template", "tokens": [1, 0, 262143]})
        if self.path == "/tokenize" and body.get("add_special"):
            return self.send({"error": "invalid_request"}, 400)
        if self.path == "/tokenize" and body.get("parse_special") is False:
            # Gufo 4da5cd87 checks parse_special before with_pieces.
            return self.send({"error": {"code": "invalid_request", "type": "invalid_request_error",
                                        "message": "'parse_special' is supported only as true"}}, 400)
        if self.path in ("/completion", "/tokenize", "/apply-template"):
            return self.send({"content": "ok", "prompt": "prompt", "tokens": [1]})
        self.send({}, 404)


server = ThreadingHTTPServer(("127.0.0.1", int(flag("--port"))), Handler)
server.seen = []
server.counting = threading.Event()
server.cancelled = threading.Event()
server.serve_forever()
