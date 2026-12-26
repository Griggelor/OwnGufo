"""Field controller, child, adapter and watcher on loopback; model and Windows samples simulated."""
import http.server
import json
import os
from pathlib import Path
import sys
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import bridge
import memory_watch
import probe70 as probe
from test_evidence73 import COUNT, DRAFTS, prefill
from test_long73 import response, tokens
from test_probe70 import free_port


def serve(port, scenario):
    from test_field70 import run73
    from test_smoke71 import answer, tool_message

    multimodal = scenario.startswith("agent")

    def count_input(raw):
        if not multimodal:
            return tokens(raw)
        message = json.loads(raw)["messages"][0]
        assert message["content"][0]["image_url"]["url"].startswith("data:image/png;base64,")
        return 160 + tokens(json.dumps(dict(messages=[dict(content=message["content"][1]["text"])])))


    assert sys.argv[4:] == ["-c", "131072", "--cache-ram-mib", "2048"]
    for line in run73():
        if "event=adapter_input" in line:
            break
        if "event=memory " in line or "event=memory_window" in line:
            continue
        if "event=load_completed" in line and "disk_cache=" not in line:
            line += " disk_cache=off"
        print(line.replace("context=8192", "context=131072").replace("context_tokens=8192", "context_tokens=131072"))

    process = SimpleNamespace(pid=os.getpid(), poll=lambda: None)
    watch = memory_watch._Watch(process, bridge.note, strict=True)
    clock = SimpleNamespace(ms=100000, monotonic=time.monotonic, process_time=time.process_time)
    clock.time_ns = lambda: clock.ms * 1_000_000
    bridge.time = memory_watch.time = clock
    history = []
    counted = []
    starts = (101000, 167000, 168000)
    ends = (166500, 167750, 168750)

    def sample(phase, t):
        clock.ms = t
        watch.record(phase, (9500, 10000, 50, 20, 65000, 100), t/1000)

    def phase(name):
        if name == "chat":
            sample("chat", starts[len(history)])
        elif name == "idle" and len(history) == 3:
            for i in range(260):
                sample("idle", 168760 + 250*i)
        else:
            sample(name, clock.ms + 4)

    class Native(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            assert not self.headers.get("Authorization")
            raw = self.rfile.read(int(self.headers["Content-Length"]))
            messages = json.loads(raw)["messages"]
            turn = len(history)
            if self.path == bridge.COUNT:
                counted.append(raw)
                # The live continuation aligns two positions past the template count.
                payload = dict(input_tokens=count_input(raw) + (0, 62, 128)[turn])
                print(COUNT)
            else:
                assert self.path == bridge.CHAT and counted[-1] == raw
                if turn:
                    assert messages[:len(history[-1])] == history[-1]
                else:
                    assert counted[-2] == raw and count_input(raw) == 130000
                history.append(messages)
                reuse = ("none", "live", "ram")[turn]
                payload = response(turn, reuse)
                if multimodal:
                    request = json.loads(raw)
                    assert request["tool_choice"] == ("required" if turn == 1 else "auto")
                    if not turn:
                        if scenario != "agent_no_image":
                            print("event=nano_vision encoded=1")
                        payload.update(answer("red blue " + payload["choices"][0]["message"]["content"].strip()))
                    elif turn == 1:
                        payload.update(tool_message())
                    else:
                        assert messages[-1]["role"] == "tool" and messages[-1]["tool_call_id"] == "call_secret"
                        payload.update(answer(json.loads(messages[-1]["content"])["receipt"]))
                usage = payload["usage"]
                metrics = usage["gufo"]
                usage.update(draft_tokens=20, draft_tokens_accepted=8)
                metrics.update(draft_rounds=6, prefill_chunks=1 if turn else 4)
                for t in range(starts[turn]+250, ends[turn], 250):
                    sample("chat", t)
                clock.ms = ends[turn]
                if not turn:
                    print("event=nano_wide result=allocated bytes=10000000000")
                    for n in (32768, 32768, 32768, 31696):
                        print(prefill(n, True))
                    print("event=nano_mtp source=top")
                    print("event=nano_lookup hit=1")
                else:
                    # Only the last submitted row count is corrupted. All text,
                    # timings, HTTP usage and completion counters stay correct.
                    print(prefill(48 if turn == 1 else 207 if scenario == "lost_row" else 208))
                print(*DRAFTS, sep="\n")
                line = (f"event=completed method=POST path={bridge.CHAT} status=200 outcome=completed "
                        f"prompt_tokens={usage['prompt_tokens']} prefill_tokens={metrics['prefill_tokens']} "
                        f"generated_tokens=20 finish=stop cache={'memory' if turn else 'miss'} "
                        f"cached_tokens={usage['cached_tokens']} cache_restore_ms={metrics['cache_restore_ms']} "
                        f"duration_ms={ends[turn]-starts[turn]} ttft_ms={metrics['ttft_ms']} "
                        "acceptance_pct=40.0 draft_rounds=6 draft_proposed=20 draft_accepted=8 "
                        "prefill_tps=2000.0 decode_tps=50.0 cache_snapshot_bytes=2048 "
                        f"cache_schema=component-cache-v1 cache_reuse={reuse} cache_captures=1 "
                        "cache_captured_capacity_bytes=2048 cache_global_ledger_bytes=8192")
                if not turn:
                    line += " cache_miss_reason=no_checkpoint common_prefix_tokens=0 nearest_checkpoint_tokens=0"
                print(line)
            data = json.dumps(payload).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    sample("load", 100000)
    sample("ready", 100250)
    args = SimpleNamespace(port=port, ctx_size=131072, chat_template_kwargs={"enable_thinking": False},
                           reasoning_budget=None)
    with http.server.HTTPServer(("127.0.0.1", 0), Native) as native, \
            bridge.StudioServer(args, os.environ["LLAMA_API_KEY"]) as adapter:
        adapter.inner = native.server_port
        adapter.proc = process
        adapter.watch = SimpleNamespace(admits=lambda: True, phase=phase)
        adapter.live.set()
        for host in (native, adapter):
            threading.Thread(target=host.serve_forever, args=(.02,), daemon=True).start()
        assert input() == "field-stop"
        adapter.drain_post()
        assert len(history) == 3
        print("G73 event=field_stopped")
        watch.flush_window()
        clock.ms = 233752
        watch.emit("idle", watch.extrema, summary=True)
        adapter.shutdown()
        native.shutdown()


class LongController(unittest.TestCase):
    def simulate(self, scenario):
        port = free_port()
        script = Path(__file__).resolve()
        cmd = [sys.executable, "-B", "-u", script, "--serve", str(port), scenario, "-c", "131072"]
        with patch.object(probe, "now_ms", side_effect=[168751, 233751]):
            report = probe.run(cmd, script.parent, port, idle=.08, context=131072, long_test=True,
                               multimodal=scenario.startswith("agent"))
        safe = json.dumps(report, allow_nan=False)
        for word in ("PRIVATE", "ALPHA", "719406", "Authorization", "Opening register", "unix_ms"):
            self.assertNotIn(word, safe)
        return report

    def test_image_readback_and_reject_missing_encoding(self):
        for case in ("agent", "agent_no_image"):
            r = self.simulate(case)
            self.assertTrue(r["long_test"]["tool_cleanup"] and r["long_test"]["readback"])
            self.assertNotIn("call_secret", json.dumps(r))
            self.assertEqual(r["verdict"], "pass" if case == "agent" else "fail", r["reasons"])
            self.assertEqual(r["reasons"], [] if case == "agent" else ["long_vision"])

    def test_long_completed(self):
        r = self.simulate("ok")
        self.assertEqual(r["verdict"], "pass", r["reasons"])
        self.assertEqual((r["chats"], r["idle_ms"], r["generation"]), (3, 65000, 73))
        self.assertEqual(r["count_completions"], len(r["long_test"]["counts"]) + 3)
        self.assertTrue(r["long_test"]["reuse_verified"])
        self.assertEqual([x["cache_reuse"] for x in r["requests"]], ["none", "live", "ram"])
        self.assertEqual([x["count_delta"] for x in r["requests"]], [0, 2, 0])
        self.assertEqual([x["cache_restore_bytes"] for x in r["requests"]], [0, 0, 65536])
        self.assertEqual([x["prefill_tokens"] for x in r["requests"]], [130000, 48, 208])
        self.assertEqual(r["prefill_passes"]["wide"]["rows"], 130000)
        self.assertEqual(r["prefill_passes"]["narrow"]["rows"], 256)
        self.assertEqual(r["draft_sources"]["mtp"]["rounds"], 6)
        self.assertEqual(r["prefix_analysis"]["status"], "observed")
        self.assertEqual(r["prefix_analysis"]["followups"]["prefix_prefilled_tokens"], 80)

    def test_one_missing_row_blocks_qualification_despite_valid_answers(self):
        r = self.simulate("lost_row")
        self.assertEqual(r["verdict"], "fail")
        self.assertEqual(r["reasons"], ["prefill_passes_mismatch"])
        self.assertEqual(r["long_test"]["answers_verified"], 3)
        self.assertTrue(r["requests"][2]["prefill_passes_mismatch"])
        self.assertEqual(r["requests"][2]["prefill_tokens"], 208)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--serve"]:
        serve(int(sys.argv[2]), sys.argv[3])
    else:
        unittest.main()
