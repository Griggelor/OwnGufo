"""Actual Studio adapter with deterministic local Nano stand-in."""
import http.server
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import bridge
import continuation88 as c
import test_field70
import test_long73
import test_profile87


def serve(port, mode):
    for line in test_field70.run88():
        if "event=adapter_input" in line:
            break
        print(line.replace("context=8192", "context=131072").replace("context_tokens=8192","context_tokens=131072"))
    calls = []

    class Peer(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            assert "Authorization" not in self.headers
            raw = self.rfile.read(int(self.headers["Content-Length"]))
            data = json.loads(raw)
            assert data["model"] == "gufo-nano" and not data["cache_persist"]
            messages = data["messages"]
            text = messages[0]["content"]
            prompt = (100 + 10 * len(text.splitlines()[6:-2]) +
                      len(text.split("Index: ")[1].splitlines()[0].split())) + 20 * (len(messages)-1)
            if self.path.endswith("/input_tokens"):
                result = {"input_tokens":prompt}
            else:
                i = len(calls)
                assert self.path == "/v1/chat/completions" and data["cache_prompt"] == (i != 6)
                assert len(messages) == (1,3,5,7,3,3,3)[i]
                if i == 4:
                    assert c.CHANGED in text and c.VALUES[1] not in text
                if i in (5,6):
                    assert messages == calls[1]
                if 1 <= i <= 3:
                    assert messages[:-2] == calls[-1] and messages[-2]["content"] == c.VALUES[i-1]
                answer = (*c.VALUES,c.CHANGED,c.VALUES[1],c.VALUES[1])[i]
                if mode == "wrong" and i == 4:
                    answer = c.VALUES[1]
                calls.append(messages)
                fresh = (prompt,10,19,44,prompt,80,prompt)[i]
                if mode == "stale" and i == 4 or mode == "forced" and i == 6:
                    fresh = 10
                cached = prompt - fresh
                source = "none" if not cached else "ram" if i == 5 else "live"
                result = test_long73.response(0, "none")
                result.update(model="gufo-nano",object="chat.completion",cache_persist=False)
                result["choices"][0]["message"]["content"] = answer
                u = result["usage"]
                u.update(prompt_tokens=prompt,total_tokens=prompt+20,cached_tokens=cached,
                         prompt_tokens_details=dict(cached_tokens=cached), draft_tokens=16,
                         prompt_tokens_per_second=fresh*10000, completion_tokens_per_second=100000)
                moved = 65536 if source == "ram" else 0
                met = u["gufo"]
                met.update(prefill_tokens=fresh,prefill_ms=.1,decode_ms=.2,ttft_ms=.2,cache_hit=bool(cached),
                           cache_restore_ms=.1 if moved else 0,cache_restore_bytes=moved,cache_snapshot_ms=.01)
                if cached:
                    for k in ("cache_miss_reason","cache_common_prefix_tokens","cache_checkpoint_tokens"):
                        del met[k]
                met["component_cache"].update(selected_tokens=cached,prefilled_tokens=fresh,
                                             reuse=source,restored_bytes=moved,remapped_bytes=moved)
                for _ in range(7 if mode == "trace" else 8):
                    print(test_profile87.make(2,1,2))
                print("[INFO] [http] request=PRIVATE event=completed method=POST path=/v1/chat/completions "
                      f"status=200 duration_ms=0.5 outcome=completed prompt_tokens={prompt} prefill_tokens={fresh} "
                      f"generated_tokens=20 finish=stop cache={'memory' if cached else 'miss'} cached_tokens={cached} "
                      f"cache_restore_ms={met['cache_restore_ms']} ttft_ms=0.2 prefill_tps={fresh*10000}.0 decode_tps=100000.0 "
                      "draft_accepted=8 draft_proposed=16 draft_rounds=8 cache_schema=component-cache-v1 "
                      f"cache_reuse={source} cache_captures=1 cache_captured_capacity_bytes=2048 cache_global_ledger_bytes=8192 cache_snapshot_bytes=2048")
            raw = json.dumps(result).encode()
            self.send_response(200)
            self.send_header("Content-Type","application/json")
            self.send_header("Content-Length",str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    def phase(name):
        if name == "idle":
            print("G88 event=memory phase=idle gpu_shared_mib=100 peak_since_ready_mib=100")

    args = SimpleNamespace(port=port,ctx_size=131072,reasoning_budget=None,
                           chat_template_kwargs={"enable_thinking":False})
    with http.server.HTTPServer(("127.0.0.1",0),Peer) as native, bridge.StudioServer(
            args,os.environ["LLAMA_API_KEY"]) as adapter:
        adapter.inner = native.server_port
        adapter.proc = SimpleNamespace(pid=os.getpid(),poll=lambda:None)
        adapter.watch = SimpleNamespace(admits=lambda:True,phase=phase)
        adapter.live.set()
        for host in (native,adapter):
            threading.Thread(target=host.serve_forever,args=(.01,),daemon=True).start()
        assert input() == "field-stop"
        adapter.drain_post()
        print("G88 event=field_stopped")
        print("G88 event=memory_summary samples=8 min_ram_free_mib=8192 min_commit_free_mib=8192 "
              "max_gpu_shared_mib=200 max_gpu_dedicated_mib=50000 peak_since_ready_mib=200")
        adapter.shutdown()
        native.shutdown()


def loop(mode):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port = sock.getsockname()[1]
    result = dict(rows=[],engine="0123456789abcdef"*4,hip_runtime_sha256="a"*64)
    c.run([sys.executable,"-B","-u",str(Path(__file__).resolve()),str(port),mode],port,result)
    return result


class Test(unittest.TestCase):
    def test_loopback(self):
        r = loop("ok")
        self.assertEqual(len(r["rows"]),7)
        self.assertEqual(r["comparison"]["fresh_positions"],[10,19,44])
        self.assertTrue(r["comparison"]["restore_observed"])
        self.assertEqual(r["rows"][5]["component_restored_bytes"],65536)
        self.assertIsNone(r["rows"][3]["fresh_target"])
        for row in r["rows"]:
            self.assertEqual(len(row["first_steps"]),2)
            self.assertEqual(row["trace"]["rounds"],8)
        for text in ("PRIVATE", "ALPHA", *c.VALUES, c.CHANGED):
            self.assertNotIn(text,json.dumps(r))

    def test_negative_loopback(self):
        for mode, reason in (("trace","trace_sum"),("wrong","wrong_answer"),("stale","stale_prefix"),
                             ("forced","unexpected_reuse")):
            with self.subTest(mode=mode), self.assertRaisesRegex(c.Stop, reason):
                loop(mode)

    def test_install(self):
        with tempfile.TemporaryDirectory() as d:
            proc = subprocess.run([sys.executable,"-I","-B",str(ROOT/"continuation88.py"),"--check-install"],
                                  cwd=d, capture_output=True, timeout=15)
            self.assertEqual(proc.returncode,0)
            self.assertEqual(list(Path(d).iterdir()),[])
        with self.assertRaises(c.Stop):
            c.main(["--check-install","--model","x"])

    def test_cli_and_failed_report(self):
        import gufo_model as models
        from vision_fixture import write_projector
        profile = models.PROFILES[0]
        with tempfile.TemporaryDirectory(prefix="Nano private 88 ") as d:
            root = Path(d)
            for name in (profile.first,profile.first.replace("-00001-", "-00002-"),profile.mtp):
                (root/name).write_bytes(b"GGUF")
            write_projector(root/models.MMPROJ)
            with patch.object(c,"binding",return_value=("a"*64,"b"*64)), \
                 patch.object(c.api,"ADAPTER",root), \
                 patch.object(c,"run",side_effect=c.Stop("fixture")) as run:
                with self.assertRaisesRegex(c.Stop,"fixture"):
                    c.main(["--model",str(root/profile.first)])
                argv = run.call_args.args[0]
                args = bridge.parse(list(map(str,argv[1:])),require_model=True)
                self.assertEqual(args.ctx_size,131072)
                self.assertTrue(args.strict_vram)
                self.assertEqual(args.cache_ram_mib,2048)
                out, = root.glob("Nano-G88-Fortsetzung-*.json")
                self.assertNotIn(str(root),out.read_text())
                self.assertEqual(json.loads(out.read_text())["verdict"],"failed")

    def test_guard(self):
        for line in ("event=memory_stop", "event=memory_summary min_ram_free_mib=8191",
                     "event=memory_window max_gpu_shared_mib=612", "event=strict_vram result=deny"):
            with self.assertRaises(c.Stop):
                c.guard(["event=memory phase=ready gpu_shared_mib=100",line])


if __name__ == "__main__":
    if len(sys.argv)==3 and sys.argv[1].isdigit():
        serve(int(sys.argv[1]),sys.argv[2])
    else:
        unittest.main()
