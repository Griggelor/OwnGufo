"""Loopback transport including a real client close, simulated Gufo and Windows counters."""
import base64
import http.server
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zlib

import memory_watch
import probe70 as probe
import smoke71
from test_field70 import run82
from test_evidence73 import drafts81, prefill80 as prefill
from test_probe70 import free_port

HERE = Path(__file__).resolve().parent


def answer(text):
    return {"choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": text}}]}


def tool_message():
    call = {"id": "call_secret", "type": "function",
            "function": {"name": "write-note", "arguments": '{"note":{"text":"2+3=5\\n7-2=5"}}'}}
    return {"choices": [{"finish_reason": "tool_calls",
                         "message": {"role": "assistant", "content": None, "tool_calls": [call]}}]}


def serve(port, scenario):
    lines = run82()
    print(*lines[:next(i for i,s in enumerate(lines) if "event=memory " in s)], sep="\n")
    for line in lines:
        if line.startswith("event=strict_vram ") or any("event="+m+" " in line for m in
                ("nano_plan", "nano_host82", "capacity_plan", "nano_upload", "nano_cache82", "configured", "load_completed", "slot_contract", "engine_contract", "hip_module")):
            print(line)
    completed = next(s for s in lines if "event=completed" in s)
    watch = memory_watch._Watch(SimpleNamespace(pid=112), print, strict=True)

    def sample(phase, t, shared=100):
        with patch.object(memory_watch.time, "time_ns", return_value=t * 1000000):
            watch.record(phase, (9500, 10000, 50, 20, 65000, shared), t/1000)

    sample("load", 100000)
    sample("ready", 100250)

    class Handler(http.server.BaseHTTPRequestHandler):
        def respond(self, obj):
            data = json.dumps(obj).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            assert self.path == "/health"
            self.respond({"status": "ok"})

        def do_POST(self):
            assert self.path == "/v1/chat/completions"
            assert self.headers["Authorization"] == "Bearer " + os.environ["LLAMA_API_KEY"]
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            assert body["temperature"] == 0 and body["max_tokens"] <= 256
            assert body["chat_template_kwargs"]["enable_thinking"] is False
            assert body["reasoning_budget_tokens"] == 0
            n = self.server.count
            self.server.count += 1
            start = 100500 if n == 0 else 165500 + 1000*n
            print(f"G82 event=adapter_input unix_ms={start} route=v1_chat_completions bytes=123")
            print("G82 event=chat_options temperature=0@request enable_thinking=0 reasoning_budget_tokens=0@request")
            print("G82 input_tokens=42 context=8192 count_ms=1.2")
            print(f"G82 event=chat_forward unix_ms={start+5}")
            sample("chat", start+10)
            sample("chat", start+260)
            history = body["messages"]
            assert body.get("stream", False) is (n == 5)
            if n == 0:
                if scenario != "lookup_only":
                    print("event=nano_mtp source=top")
                print("event=nano_lookup hit=1")
                reply = answer(probe.WORDS)
            elif n == 1:
                assert history[0]["content"][0]["image_url"]["url"].startswith("data:image/png;base64,")
                if scenario != "no_encoder":
                    print("event=nano_vision encoded=1")
                self.server.first = history
                reply = answer("Red")
            elif n == 2:
                assert history[:1] == self.server.first and history[1]["content"] == "Red"
                assert history[2]["role"] == "user" and isinstance(history[2]["content"], str)
                reply = answer("blue")
            elif n == 3:
                assert body["tool_choice"] == "required" and body["parallel_tool_calls"] is False
                assert body["tools"][0]["function"]["name"] == "write-note"
                reply = tool_message()
                if scenario == "double":
                    reply["choices"][0]["message"]["tool_calls"] *= 2
            elif n == 4:
                assert history[-1]["tool_call_id"] == history[-2]["tool_calls"][0]["id"] == "call_secret"
                assert body["tool_choice"] == "none"
                reply = answer(json.loads(history[-1]["content"])["receipt"])
            elif n == 5:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.end_headers()
                self.connection.settimeout(4)
                self.wfile.write(b': ping\n\ndata: {"choices":[{"delta":{"role":"assistant"}}]}\n\n')
                self.wfile.write(b'data: {"choices":[{"delta":{"content":"1"},"finish_reason":null}]}\n\n')
                try:
                    assert self.connection.recv(1) == b""
                except ConnectionResetError:
                    pass  # Windows may signal a reset when the client cuts a stream.
                print("G82 event=adapter_incomplete")
            else:
                assert n == 6 and len(history) == 1
                reply = answer("42")
            row = completed
            if n:
                row = row.replace("decode_tps=55.5", "decode_tps=44.4").replace("duration_ms=391.6", "duration_ms=490.5")
            if n == 2:
                # The live prompt has two extra positions after alignment,
                # 40 restored and four freshly processed.
                row = (row.replace("prompt_tokens=42 prefill_tokens=42", "prompt_tokens=44 prefill_tokens=4")
                       .replace("cache=miss cached_tokens=0 cache_restore_ms=0.0",
                                "cache=memory cached_tokens=40 cache_restore_ms=1.2")
                       .replace("prefill_tps=502.3", "prefill_tps=47.8"))
            if n == 5 and scenario != "unconfirmed":
                row = row.replace("outcome=completed", "outcome=disconnected").replace("finish=stop", "finish=cancelled")
            if n in (0, 5) or (n == 3 and scenario == "snapshot_mismatch"):
                row += " cache_snapshot_bytes=8192"
            print(f"G82 event=chat_end unix_ms={start+500}")
            print(prefill(4 if n == 2 else 42))
            print("event=nano_wait final_us=7")
            for draft in drafts81():
                print(draft)
            print(row)
            for i in range(260 if n in (0, 6) else 1):
                sample("idle", start+510+i*250, 612 if scenario == "rise" and i == 30 else 100)
            if n != 5:
                reply["usage"] = dict(prompt_tokens=42, completion_tokens=14, draft_tokens=20,
                                      draft_tokens_accepted=7 if scenario == "usage" else 8,
                                      total_tokens=56, prompt_tokens_details=dict(cached_tokens=0),
                                      prompt_tokens_per_second=42000/83.612,
                                      completion_tokens_per_second=14/(0.3153 if n else 0.25225),
                                      cached_tokens=0, gufo=dict(prefill_ms=83.612, decode_ms=315.3 if n else 252.25,
                                      cache_disk_queued_bytes=0,
                                      cache_hit=False, cache_disk_hit=False, cache_restore_bytes=0,
                                      cache_snapshot_bytes=8192 if n == 0 else 0,
                                      cache_restore_ms=0, draft_rounds=6, prefill_tokens=42, prefill_chunks=1,
                                      ttft_ms=135.2, extra="secret"))
                if n == 2:
                    reply["usage"].update(prompt_tokens=44, cached_tokens=40, total_tokens=58,
                                          prompt_tokens_details=dict(cached_tokens=40), prompt_tokens_per_second=4000/83.612)
                    reply["usage"]["gufo"].update(prefill_tokens=4, cache_hit=True,
                                                  cache_restore_ms=1.2, cache_restore_bytes=4096)
                if scenario == "missing_usage":
                    del reply["usage"]
                self.respond(reply)

    with http.server.HTTPServer(("127.0.0.1", port), Handler) as server:
        server.count = 0
        while server.count < 7:
            server.handle_request()
        assert input() == "field-stop"
        print("G82 event=field_stopped")
        watch.flush_window()
        with patch.object(memory_watch.time, "time_ns", return_value=237002000000):
            watch.emit("idle", watch.extrema, summary=True)


class Loopback(unittest.TestCase):
    def simulate(self, scenario="ok"):
        port = free_port()
        cmd = [sys.executable, "-B", "-u", Path(__file__).resolve(), "--serve", str(port), scenario]
        with patch.object(probe.time, "perf_counter_ns", side_effect=range(0,14_000_000_000,1_000_000_000)), \
                patch.object(probe, "now_ms", side_effect=[101001,166001,172001,237001]):
            result = probe.run(cmd, HERE, port, idle=.06, plus=True)
        safe = dict(result)
        # Only the loaded public SDK DLL has a permitted full file hash.
        self.assertEqual(safe.pop("loaded_hip_sha256", None), "a"*64)
        for key in ("secret", "pid", "sha256", "unix_ms", probe.WORDS, "image/png", "2+3", "write-note"):
            self.assertNotIn(key, json.dumps(safe, allow_nan=False))
        return result

    def test_all_steps(self):
        r = self.simulate()
        self.assertEqual(r["verdict"], "pass", r)
        self.assertTrue(r["short_gate"] and r["readback"] and r["tool_cleanup"])
        self.assertEqual(r["chats"], 7)
        self.assertEqual((r["short_idle_ms"], r["idle_ms"]), (65000,65000))
        self.assertEqual([x["finish"] for x in r["requests"]], ["stop"]*5 + ["cancelled","stop"])
        self.assertEqual(r["decode_tps"], 55.5)
        self.assertEqual(r["requests"][-1]["decode_tps"], 44.4)
        self.assertEqual(r["requests"][2]["decode_ms"], 315.3)
        self.assertEqual(r["requests"][1]["vision_encoded"], 1)
        self.assertTrue(r["lookup_hit"])
        self.assertEqual(r["mtp_sources"], ["top"])
        followup = r["requests"][2]
        self.assertEqual(followup["step"], "followup")
        self.assertEqual((followup["count_delta"], followup["cached_tokens"], followup["prefill_tokens"]), (2, 40, 4))
        self.assertEqual((followup["cache"], followup["cache_restore_bytes"]), ("memory", 4096))
        self.assertNotIn("decode_ms", r["requests"][5])
        self.assertEqual(r["requests"][0]["cache_snapshot_bytes"], 8192)
        # A controlled disconnect has only the native counters.
        self.assertEqual(r["requests"][5]["cache_snapshot_bytes"], 8192)

    def test_missing_execution_or_usage_blocks_later_work(self):
        for scenario, reason, chats in (("no_encoder", "vision_execution", 2),
                                        ("lookup_only", "mtp_execution", 1),
                                        ("snapshot_mismatch", "usage_mismatch", 4),
                                        ("missing_usage", "usage_missing", 1)):
            with self.subTest(scenario=scenario):
                report = self.simulate(scenario)
                self.assertEqual(report["verdict"], "fail")
                self.assertIn(reason, report["reasons"])
                self.assertEqual(report["chats"], chats)
                self.assertNotIn("readback", report)

    def test_usage_mismatch_stops_after_copy(self):
        r = self.simulate("usage")
        self.assertIn("usage_mismatch", r["reasons"])
        self.assertEqual(r["chats"], 1)
        self.assertNotIn("short_gate", r)

    def test_gate_before_vision(self):
        r = self.simulate("rise")
        self.assertIn("shared_growth", r["reasons"])
        self.assertNotIn("short_gate", r)
        self.assertEqual(r["chats"], 1)

    def test_no_followup_without_cancellation(self):
        r = self.simulate("unconfirmed")
        self.assertIn("cancel_unconfirmed", r["reasons"])
        self.assertEqual(r["chats"], 6)
        self.assertTrue(r["readback"])

    def test_double_call_cannot_apply(self):
        r = self.simulate("double")
        self.assertIn("tool_count", r["reasons"])
        self.assertNotIn("readback", r)
        self.assertEqual(r["chats"], 4)


class Adapter(unittest.TestCase):
    def test_disconnect_crosses_both_sockets_and_next_count_works(self):
        import bridge
        closed = threading.Event()
        routes = []
        logs = []

        class Native(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_POST(self):
                raw = self.rfile.read(int(self.headers["Content-Length"]))
                routes.append((self.path, raw, self.headers.get("Authorization")))
                self.send_response(200)
                if self.path == bridge.COUNT:
                    self.end_headers()
                    self.wfile.write(b'{"input_tokens":42}')
                elif json.loads(raw).get("stream"):
                    self.send_header("Content-Type", "text/event-stream")
                    self.end_headers()
                    self.wfile.write(b'data: {"choices":[{"delta":{"content":"1"}}]}\n\n')
                    self.connection.settimeout(4)
                    try:
                        if not self.connection.recv(1):
                            closed.set()
                    except ConnectionResetError:
                        closed.set()
                else:
                    self.end_headers()
                    self.wfile.write(json.dumps(answer("42")).encode())

        process = SimpleNamespace(pid=os.getpid(), poll=lambda: None)
        args = SimpleNamespace(port=0, ctx_size=8192, chat_template_kwargs={}, reasoning_budget=None)
        with http.server.HTTPServer(("127.0.0.1", 0), Native) as native, \
                bridge.StudioServer(args, "temporary") as server, patch.object(bridge, "note", logs.append):
            server.proc = process
            server.watch = SimpleNamespace(admits=lambda: True, phase=lambda *_: None)
            server.live.set()
            server.inner = native.server_port
            for host in (native, server):
                threading.Thread(target=host.serve_forever, args=(.02,), daemon=True).start()
            try:
                body = smoke71.body([smoke71.user("Count to 200")], 256, stream=True)
                probe.request(process, server.server_port, "temporary", body=body, cancel=True)
                self.assertTrue(closed.wait(5))
                server.drain_post()
                recovery = smoke71.body([smoke71.user("23+19")])
                data = probe.request(process, server.server_port, "temporary", body=recovery)
                server.drain_post()
                self.assertEqual(data, answer("42"))
            finally:
                server.shutdown()
                native.shutdown()
        self.assertEqual([r[0] for r in routes], [bridge.COUNT, bridge.CHAT]*2)
        self.assertEqual(routes[0][1], routes[1][1])
        self.assertEqual(routes[2][1], routes[3][1])
        self.assertTrue(all(r[2] is None for r in routes))
        self.assertEqual(sum(s.startswith("event=chat_end ") for s in logs), 2)
        self.assertNotIn("event=adapter_drain_timeout", logs)


class Contracts(unittest.TestCase):
    def test_image_is_two_panels(self):
        raw = base64.b64decode(smoke71.image_url().split(",")[1], validate=True)
        self.assertEqual(raw[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack_from(">IIBB", raw, 16), (384,256,8,2))
        n = struct.unpack_from(">I", raw, 33)[0]
        self.assertEqual(raw[37:41], b"IDAT")
        data = zlib.decompress(raw[41:41+n])
        for i in range(256):
            row = data[i*1153:(i+1)*1153]
            self.assertEqual(row[0], 0)
            self.assertEqual(row[1:577], bytes([255,0,0])*192)
            self.assertEqual(row[577:], bytes([0,0,255])*192)

    def test_multiple_or_untrusted_calls(self):
        for delta in (dict(name="other"), dict(arguments='{"note":{"text":"wrong"}}'),
                      dict(arguments='{"note":{"text":"2+3=5\\n7-2=5"},"path":"extra"}'),
                      dict(arguments='{"note":{},"note":{"text":"2+3=5\\n7-2=5"}}')):
            data = tool_message()
            data["choices"][0]["message"]["tool_calls"][0]["function"].update(delta)
            with self.assertRaises(smoke71.Stop), patch.object(tempfile,"TemporaryDirectory") as tmp:
                try:
                    smoke71.check_effect(lambda *args: data, {})
                finally:
                    tmp.assert_not_called()

    def test_mutated_file_and_cleanup(self):
        with tempfile.TemporaryDirectory() as root:
            with patch.object(tempfile, "tempdir", root), patch.object(Path, "read_bytes", return_value=b"{}"):
                with self.assertRaisesRegex(smoke71.Stop, "tool_readback"):
                    smoke71.check_effect(lambda *args: tool_message(), {})
            self.assertEqual(list(Path(root).iterdir()), [])


if __name__ == "__main__":
    if sys.argv[1:2] == ["--serve"]:
        serve(int(sys.argv[2]), sys.argv[3])
    else:
        unittest.main()
