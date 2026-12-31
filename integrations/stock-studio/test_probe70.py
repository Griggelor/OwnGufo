import json
import os
from pathlib import Path
import socket
import sys
import tempfile
import unittest
from unittest.mock import patch

import probe70 as p
import gufo_model as g
from test_evidence73 import run86
import test_g66 as previous

HERE = Path(__file__).parent.resolve()


def free_port():
    with socket.socket() as sock:
        sock.bind((p.HOST, 0))
        return sock.getsockname()[1]


class Host(unittest.TestCase):
    setUp = previous.Launch.setUp

    def test_nested_child_and_control(self):
        port = free_port()
        cmd = p.command(self.root / g.MODEL, port)
        self.assertIn("--strict-vram", cmd)
        cmd.remove("--strict-vram")  # external stub, no HIP
        if packed := os.getenv("TEST_G63_PACKED"):
            cmd[0] = Path(packed) / "llama-server.exe"
        else:
            code = ("import sys,pathlib; sys.path.insert(0,sys.argv[1]); import bridge as b;"
                    "orig=b.command; b.command=lambda *a:[sys.executable,sys.argv[2]]+orig(*a)[1:];"
                    "sys.exit(b.main(sys.argv[4:],pathlib.Path(sys.argv[3])))")
            cmd[:1] = [sys.executable, "-B", "-c", code, HERE, HERE / "fake_backend.py", self.root]
        result = p.run(cmd, self.root, port, idle=.1)
        self.assertEqual(result["verdict"], "fail")
        self.assertEqual(result.get("draft_proposed"), 18, result)
        self.assertGreater(result["idle_ms"], 0, result)
        self.assertNotIn("stop_error", result["reasons"])


class Run(unittest.TestCase):
    def simulate(self, bad=False, studio=False):
        lines = run86()
        if studio:
            from test_generation86 import add_evidence
            lines = add_evidence(lines)
            opts = p.config.request_settings(json.loads(p.studio_payload()), {})
            lines = ["G86 "+opts if "event=chat_options" in line else line for line in lines]
            lines.insert(next(i for i,s in enumerate(lines) if "event=completed" in s),
                         "event=nano_minp85 result=compact")
        i = next(i for i, line in enumerate(lines) if "event=adapter_input" in line)
        j = next(i for i, line in enumerate(lines) if "event=field_idle begin" in line)
        last = ("event=memory_window phase=idle samples=20 gpu_pairs=20 min_ram_free_mib=9500 "
                "min_commit_free_mib=10000 max_gpu_dedicated_mib=65000 max_gpu_shared_mib=100 min_gpu_dedicated_mib=65000\n"
                "G86 event=memory_summary unix_ms=166002 pid=112 adapter_pid="+str(os.getpid())+
                " phase=idle samples=264 min_ram_free_mib=9500 min_commit_free_mib=10000 "
                "max_gpu_dedicated_mib=65000 max_gpu_shared_mib=480")
        script = """
import os, sys, json, http.server
assert "GPU_MAX_HW_QUEUES" not in os.environ and "GUFO_PRIVATE" not in os.environ
key = os.environ["LLAMA_API_KEY"]
assert key != "private" and key not in str(sys.argv)
class H(http.server.BaseHTTPRequestHandler):
    def respond(self, obj):
        self.send_response(200)
        data = json.dumps(obj).encode()
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        assert self.path == "/health"
        self.respond({"status":"ok"})
    def do_POST(self):
        assert self.headers["Authorization"] == "Bearer "+key
        assert self.path == "/v1/chat/completions"
        assert not self.server.sent
        self.server.sent = True
        query = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert query["temperature"] == int(studio) and query["stream"] is False
        print(*active, sep="\\n")
        self.respond({"choices":[{"finish_reason":"stop","message":{"role":"assistant","content":answer}}],
            "usage": dict(prompt_tokens=42, completion_tokens=14, draft_tokens=20, draft_tokens_accepted=8,
                          total_tokens=56, prompt_tokens_details=dict(cached_tokens=0), cached_tokens=0,
                          prompt_tokens_per_second=42000/83.612, completion_tokens_per_second=14/0.25225,
                          gufo=dict(prefill_tokens=42, prefill_chunks=1, draft_rounds=6, cache_disk_queued_bytes=0,
                          cache_hit=False, cache_disk_hit=False, cache_restore_ms=0, cache_restore_bytes=0,
                          cache_snapshot_bytes=0, prefill_ms=83.612, decode_ms=252.25, ttft_ms=135.2))})
s = http.server.HTTPServer(("127.0.0.1", int(sys.argv[1])), H)
s.sent = False
print(*initial, sep="\\n")
while not s.sent:
    s.handle_request()
assert input() == 'field-stop'
print(*idle, sep="\\n")
print("G86 event=field_stopped")
print(last)
"""
        params = dict(initial=lines[:i], active=lines[i:j], idle=lines[j+1:-1],
                      last=last, studio=studio,
                      answer="SecretReply" if bad else "\n".join(" ".join(row.split()[::-1])
                                  for row in p.compare71.RUSH) if studio else p.WORDS)
        script = "\n".join(f"{n}={v!r}" for n, v in params.items())+"\n"+script
        port = free_port()
        with patch.object(p.time, "perf_counter_ns", side_effect=[0,400_000_000]), \
                patch.object(p, "now_ms", side_effect=[101001,166001]), \
             patch.dict(os.environ, LLAMA_API_KEY="private", GUFO_PRIVATE="1", GPU_MAX_HW_QUEUES="3"):
            result = p.run([sys.executable, "-u", "-c", script, str(port)], HERE, port, idle=.05, studio_sample=studio)
        for secret in ("secret", "private", "pid", p.WORDS):
            self.assertNotIn(secret, json.dumps(result).lower())
        return result

    def test_sampling_no_content_in_report(self):
        report = self.simulate(studio=True)
        self.assertEqual(report["verdict"], "pass", report["reasons"])
        self.assertEqual(report["studio_sample"]["verified_fields"], 32)
        self.assertEqual(report["native85"]["compact"], 1)
        self.assertNotIn("719406", json.dumps(report))
        self.assertIn("answer", self.simulate(studio=True, bad=True)["reasons"])

    def test_complete(self):
        report = self.simulate()
        self.assertEqual(report["verdict"], "pass", report)
        self.assertEqual(report["decode_tps"], 55.5)
        self.assertEqual(report["idle_samples"], 260)

    def test_wrong_answer(self):
        report = self.simulate(True)
        self.assertEqual(report["verdict"], "fail")
        self.assertIn("answer", report["reasons"])

    def test_startup_error(self):
        code = 'print("event=memory_preflight result=blocked reason=dedicated_low,private ram_free_bytes=12")'
        result = p.run([sys.executable, "-c", code], HERE, free_port())
        self.assertIn("startup", result["reasons"])
        self.assertEqual(result["ram_free_bytes"], 12)
        self.assertEqual(result["preflight"], ["dedicated_low"])
        self.assertNotIn("private", json.dumps(result))

    def test_other_model(self):
        with tempfile.TemporaryDirectory() as td:
            for profile in g.PROFILES[1:]:
                path = Path(td)/profile.first
                path.touch()
                with self.assertRaisesRegex(p.Stop, "nano_only"):
                    p.command(path, 5000)

    def test_clock_quantization_and_regression(self):
        lines = ["G86 event=chat_end unix_ms=1000"]
        with patch.object(p, "now_ms", side_effect=[985, 995, 1002]):
            self.assertEqual(p.idle_start(lines), 1002)
        with patch.object(p, "now_ms", return_value=980), self.assertRaisesRegex(p.Stop, "clock_order"):
            p.idle_start(lines)

    def test_wrong_owner(self):
        with patch.object(p.http.client.HTTPConnection, "connect"), \
             patch.object(p.http.client.HTTPConnection, "request") as send, \
             patch.object(p, "owns_listener", return_value=False):
            with self.assertRaisesRegex(p.Stop, "listener_owner"):
                p.request(None, 5000, "private")
            send.assert_not_called()
