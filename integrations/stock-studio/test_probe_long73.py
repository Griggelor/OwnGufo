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
import long73
import memory_watch
import probe70 as probe
from test_evidence73 import COUNT, prefill80 as prefill
from test_long73 import response, tokens
from test_probe70 import free_port


def schedule(scenario):
    if scenario.startswith("switch"):
        # Allow B its own prefill and a second complete 130k pass on a miss.
        return (101000, 167000, 173000), (166500, 172000, 238750 if scenario == "switch_miss" else 173750)
    return (101000, 167000, 168000), (166500, 167750, 168750)


def serve(port, scenario):
    from test_field70 import run83
    from test_smoke71 import answer, tool_message
    from test_agent73 import EXPECTED

    mode = int(os.environ.get("OWNGUFO_FILTER_CONTROL80") != "single")
    target = 65528 if scenario == "boundary" else 130000
    multimodal = scenario.startswith("agent")

    def count_input(raw):
        if not multimodal:
            return tokens(raw)
        message = json.loads(raw)["messages"][0]
        assert message["content"][0]["image_url"]["url"].startswith("data:image/png;base64,")
        return 160 + tokens(json.dumps(dict(messages=[dict(content=message["content"][1]["text"])])))


    assert sys.argv[4:] == ["-c", "131072", "--cache-ram-mib", "2048"]
    for line in run83():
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
    starts, ends = schedule(scenario)
    switch = scenario.startswith("switch")

    def sample(phase, t):
        clock.ms = t
        shared = 612 if phase == "idle" and ((scenario == "switch_growth" and len(history) == 2)
                       or (scenario == "agent_late_growth" and len(history) == 3)) else 100
        watch.record(phase, (9500, 10000, 50, 20, 65000, shared), t/1000)

    def phase(name):
        if name == "chat":
            sample("chat", starts[len(history)])
        elif name == "idle" and len(history) == 3:
            for i in range(260):
                sample("idle", ends[-1] + 10 + 250*i)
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
                offset = (0, 0, 64) if switch else (0, 62, 128)
                payload = dict(input_tokens=count_input(raw) + offset[turn])
                print(COUNT)
            else:
                assert self.path == bridge.CHAT and counted[-1] == raw
                if switch and turn == 1:
                    assert len(messages) == 1 and messages[0]["role"] == "user"
                    lines = messages[0]["content"].splitlines()
                    assert lines[0] == "Independent depot. DELTA seal: " + long73.SWITCH_KEY
                    assert sum(line.startswith("bin ") for line in lines) == 256
                    assert "ALPHA" not in messages[0]["content"]
                    assert "Opening register" not in messages[0]["content"]
                elif switch and turn == 2:
                    assert len(messages) == 3 and messages[:1] == history[0]
                    assert messages[1]["role"] == "assistant"
                    assert messages[1]["content"].strip() == "719406 512189 483302 244571"
                    assert messages[2]["role"] == "user" and "CHARLIE" in messages[2]["content"]
                    assert "DELTA" not in str(messages) and long73.SWITCH_KEY not in str(messages)
                elif turn:
                    assert messages[:len(history[-1])] == history[-1]
                else:
                    assert counted[-2] == raw and count_input(raw) == target
                history.append(messages)
                reuse = ("none", "live", "ram")[turn]
                if switch and (turn == 1 or scenario == "switch_miss"):
                    reuse = "none"
                payload = response(turn, reuse, target=target)
                if switch and turn:
                    if turn == 1:
                        # BRAVO is a valid reply to the ordinary follow-up, never to B.
                        if scenario != "switch_wrong":
                            payload["choices"][0]["message"]["content"] = long73.SWITCH_KEY
                        assert 0 < count_input(raw) <= 8192
                    usage = payload["usage"]
                    metrics = usage["gufo"]
                    prompt = count_input(raw) if turn == 1 else 130064
                    fresh = prompt - usage["cached_tokens"]
                    usage.update(prompt_tokens=prompt, total_tokens=prompt + usage["completion_tokens"])
                    metrics.update(prefill_tokens=fresh, prefill_ms=fresh / 2, ttft_ms=fresh / 2 + 11)
                    metrics["component_cache"]["prefilled_tokens"] = fresh
                    if turn == 1:
                        metrics["cache_common_prefix_tokens"] = 3
                if multimodal:
                    request = json.loads(raw)
                    assert request["tool_choice"] == ("required" if turn == 1 else "auto")
                    if not turn:
                        if scenario != "agent_no_image":
                            print("event=nano_vision encoded=1")
                        payload.update(answer("red blue " + EXPECTED))
                        payload["usage"].update(completion_tokens=140, total_tokens=130140,
                                                prompt_tokens_per_second=2080)
                        payload["usage"]["gufo"].update(decode_ms=2800, prefill_ms=62500, ttft_ms=62511)
                    elif turn == 1:
                        payload.update(tool_message())
                    else:
                        assert messages[-1]["role"] == "tool" and messages[-1]["tool_call_id"] == "call_secret"
                        payload.update(answer(json.loads(messages[-1]["content"])["receipt"]))
                usage = payload["usage"]
                metrics = usage["gufo"]
                usage.update(draft_tokens=20, draft_tokens_accepted=8)
                metrics.update(draft_rounds=6, prefill_chunks=1 if turn else (target + 32767)//32768)
                if switch and turn:
                    metrics["prefill_chunks"] = (metrics["prefill_tokens"] + 32767) // 32768
                for t in range(starts[turn]+250, ends[turn], 250):
                    sample("chat", t)
                clock.ms = ends[turn]
                if not turn:
                    print("event=nano_wide result=allocated bytes=10000000000")
                    split = int(os.environ.get("OWNGUFO_Q8_CONTROL80") != "original")
                    if scenario != "agent_missing_add":
                        print(f"event=nano_q8_80 split={split} xh=1 add=1 stage=submitted")
                    print(f"event=nano_q8_80 split={split} xh=1 add=0 stage=submitted")
                    print(f"event=nano_q8_80 split={split} xh=0 add=0 stage=submitted")
                    pos = 0
                    for n in ((32768, 32760) if target == 65528 else (32768, 32768, 32768, 31696)):
                        print(prefill(n, True, pos=pos, enabled=mode))
                        pos += n
                    print("event=nano_mtp source=top")
                    print("event=nano_lookup hit=1")
                elif switch:
                    remaining = metrics["prefill_tokens"]
                    while remaining:
                        n = min(32768, remaining)
                        print(prefill(n, n > 8192, pos=usage["prompt_tokens"] - remaining, enabled=mode))
                        remaining -= n
                else:
                    # Only the last submitted row count is corrupted. All text,
                    # timings, HTTP usage and completion counters stay correct.
                    print(prefill(48 if turn == 1 else 207 if scenario == "lost_row" else 208,
                                  pos=usage["prompt_tokens"]-metrics["prefill_tokens"], enabled=mode))
                print("event=nano_wait final_us=7")
                from test_evidence73 import drafts81
                for event in drafts81(int(os.environ.get("OWNGUFO_HOST_CONTROL81") != "original")):
                    if event.startswith(("event=nano_cost79 ", "event=nano_drafts ")):
                        print(event)
                line = (f"event=completed method=POST path={bridge.CHAT} status=200 outcome=completed "
                        f"prompt_tokens={usage['prompt_tokens']} prefill_tokens={metrics['prefill_tokens']} "
                        f"generated_tokens={usage['completion_tokens']} finish=stop cache={'memory' if metrics['cache_hit'] else 'miss'} "
                        f"cached_tokens={usage['cached_tokens']} cache_restore_ms={metrics['cache_restore_ms']} "
                        f"duration_ms={ends[turn]-starts[turn]} ttft_ms={metrics['ttft_ms']} "
                        "acceptance_pct=40.0 draft_rounds=6 draft_proposed=20 draft_accepted=8 "
                        f"prefill_tps={usage['prompt_tokens_per_second']:.1f} decode_tps=50.0 cache_snapshot_bytes=2048 "
                        f"cache_schema=component-cache-v1 cache_reuse={reuse} cache_captures=1 "
                        "cache_captured_capacity_bytes=2048 cache_global_ledger_bytes=8192")
                if not metrics["cache_hit"]:
                    line += (f" cache_miss_reason={metrics['cache_miss_reason']} "
                             f"common_prefix_tokens={metrics['cache_common_prefix_tokens']} nearest_checkpoint_tokens=0")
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
        print("G83 event=field_stopped")
        watch.flush_window()
        clock.ms = ends[-1] + 65002
        watch.emit("idle", watch.extrema, summary=True)
        adapter.shutdown()
        native.shutdown()


class LongController(unittest.TestCase):
    def simulate(self, scenario, *, single=False, q8_base=False, host_base=False):
        port = free_port()
        script = Path(__file__).resolve()
        cmd = [sys.executable, "-B", "-u", script, "--serve", str(port), scenario, "-c", "131072"]
        starts, ends = schedule(scenario)
        end = ends[-1]
        # The child uses a simulated native clock. Give the measuring client
        # a matching enclosing interval, or inject a contradictory observation.
        ticks = [t * 1_000_000 for a, b in zip(starts, ends) for t in (a-1, b+1)]
        if scenario == "agent_bad_clock":
            ticks[1] = ticks[0] + 45_000_000
        with patch.object(probe.time, "perf_counter_ns", side_effect=ticks), \
                patch.object(probe, "now_ms", side_effect=[end + 1, end + 65001]):
            report = probe.run(cmd, script.parent, port, idle=.08, context=131072, long_test=True,
                               multimodal=scenario.startswith("agent"), switch_test=scenario.startswith("switch"),
                               boundary=scenario == "boundary", single=single, q8_base=q8_base, host_base=host_base)
        safe = json.dumps(report, allow_nan=False)
        for word in ("PRIVATE", "ALPHA", "719406", "Authorization", "Opening register", "unix_ms"):
            self.assertNotIn(word, safe)
        if scenario.startswith("switch"):
            self.assertNotIn(long73.SWITCH_KEY, safe)
            self.assertNotIn("Independent depot", safe)
        return report

    def test_boundary(self):
        r = self.simulate("boundary")
        self.assertEqual((r["verdict"], r["reasons"]), ("pass", []))
        self.assertEqual(r["long_test"]["target"], 65528)
        self.assertEqual(r["prefix_analysis"]["prefix_tokens"], 65528)
        self.assertEqual([x["prompt_tokens"] for x in r["requests"]], [65528, 65592, 65656])
        self.assertEqual(r["prefill_passes"]["wide"]["rows"], 65528)

    def test_return_after_independent_chat(self):
        for case, source in (("switch", "ram"), ("switch_miss", "none")):
            with self.subTest(case=case):
                r = self.simulate(case)
                self.assertEqual(r["verdict"], "pass", r["reasons"])
                test = r["long_test"]
                self.assertTrue(test["switch_test"])
                self.assertEqual(test["fixture"], 3)
                self.assertEqual(test["answers_verified"], 3)
                self.assertIs(test["reuse_verified"], source == "ram")
                analysis = r["switch_analysis"]
                self.assertEqual(analysis["status"], "observed")
                self.assertNotIn("prefix_analysis", r)
                self.assertIs(analysis["ram_register_reused"], source == "ram")
                self.assertEqual(analysis["followups"]["prefix_prefilled_tokens"], 80 if source == "ram" else 130000)
                self.assertEqual([x["cache_reuse"] for x in r["requests"]], ["none", "none", source])
                a, b, back = r["requests"]
                self.assertEqual(a["prefill_tokens"], 130000)
                self.assertTrue(0 < b["prefill_tokens"] == b["prompt_tokens"] <= 8192)
                self.assertEqual(back["prefill_tokens"], 144 if source == "ram" else 130064)
                self.assertEqual(analysis["followups"]["prefill_tokens"], back["prefill_tokens"])
                self.assertEqual(back["cache_restore_bytes"], 65536 if source == "ram" else 0)

    def test_wrong_depot_answer_stops_before_return(self):
        r = self.simulate("switch_wrong")
        self.assertEqual(r["verdict"], "fail")
        self.assertIn("answer", r["reasons"])
        self.assertEqual(r["chats"], 2)

    def test_growth_stops_before_second_long_prefill(self):
        r = self.simulate("switch_growth")
        self.assertEqual(r["verdict"], "fail")
        self.assertIn("shared_growth", r["reasons"])
        self.assertEqual(r["chats"], 2)

    def test_image_readback_and_reject_missing_encoding(self):
        for case in ("agent", "agent_no_image"):
            r = self.simulate(case)
            self.assertTrue(r["long_test"]["tool_cleanup"] and r["long_test"]["readback"])
            self.assertNotIn("call_secret", json.dumps(r))
            self.assertEqual(r["verdict"], "pass" if case == "agent" else "fail", r["reasons"])
            self.assertEqual(r["reasons"], [] if case == "agent" else ["long_vision"])
            if case == "agent":
                sample = r["cold_image_sample"]
                self.assertEqual(sample["mtp_first_dispatch"], ["top"])
                self.assertEqual(r["verification_profile"][0]["planner80"]["tree_draft_calls"], 9)
                self.assertEqual(sample["verified_rounds"], dict(tree=2, mtp=2, lookup=1, guided=1))
                self.assertNotIn("mtp_first_dispatch", r["requests"][1])
                self.assertEqual((sample["prefill_tps"], sample["decode_tps"],sample["generated"]), (2080,50,140))
                budget = sample["time_budget81"]
                self.assertEqual(budget["eligible_handoffs"], 0)
                self.assertEqual((budget["guided_calls"], budget["greedy_calls"]), (9,0))
                self.assertEqual(budget["skipped_syncs"], 2)
                self.assertEqual(budget["handoff_scope"], "no_greedy_calls")
                self.assertEqual(budget["inner_transitions_upper_bound"],dict(guided=7,coupled=0,greedy=0))
                self.assertEqual(budget["tree_wait_including_gpu_us"], 9)
                self.assertEqual(budget["targets"]["2500_100"], dict(
                    prefill_ms_to_save=10500, decode_ms_to_save=1400,
                    required_us_per_handoff_if_only_change=None,
                    required_us_if_every_guided_transition_saved=200000, exceeds_all_recorded_tree_wait=True))
                self.assertEqual(budget["targets"]["3000_130"]["decode_ms_to_save"], 1723.077)
                self.assertTrue(sample["at_least_2000_50"])
                self.assertFalse(sample["at_least_2000_70"])
            else:
                self.assertNotIn("cold_image_sample", r)

    def test_impossible_image_time_and_missing_q8_do_not_score(self):
        for case, reason in (("agent_bad_clock", "request_clock"), ("agent_missing_add", "q8_dispatch"),
                             ("agent_late_growth", "shared_growth")):
            with self.subTest(case=case):
                r = self.simulate(case)
                self.assertEqual(r["long_test"]["codes_verified"], 32)
                self.assertTrue(r["long_test"]["readback"])
                self.assertEqual(r["verdict"], "fail")
                self.assertIn(reason, r["reasons"])
                self.assertNotIn("cold_image_sample", r)

    def test_long_completed(self):
        r = self.simulate("ok")
        self.assertEqual(r["verdict"], "pass", r["reasons"])
        self.assertEqual((r["chats"], r["idle_ms"], r["generation"]), (3, 65000, 83))
        self.assertEqual(r["count_completions"], len(r["long_test"]["counts"]) + 3)
        self.assertTrue(r["long_test"]["reuse_verified"])
        self.assertEqual([x["cache_reuse"] for x in r["requests"]], ["none", "live", "ram"])
        self.assertEqual([x["count_delta"] for x in r["requests"]], [0, 2, 0])
        self.assertEqual([x["cache_restore_bytes"] for x in r["requests"]], [0, 0, 65536])
        self.assertEqual([x["prefill_tokens"] for x in r["requests"]], [130000, 48, 208])
        self.assertEqual(r["prefill_passes"]["wide"]["rows"], 130000)
        self.assertEqual(r["prefill_passes"]["narrow"]["rows"], 256)
        self.assertEqual(r["draft_sources"]["mtp"]["rounds"], 6)
        self.assertNotIn("cold_image_sample", r)
        self.assertEqual(r["prefix_analysis"]["status"], "observed")
        self.assertEqual(r["prefix_analysis"]["followups"]["prefix_prefilled_tokens"], 80)

    def test_one_missing_row_blocks_qualification_despite_valid_answers(self):
        r = self.simulate("lost_row")
        self.assertEqual(r["verdict"], "fail")
        self.assertCountEqual(r["reasons"], ["filter80_rows", "prefill_passes_mismatch"])
        self.assertEqual(r["long_test"]["answers_verified"], 3)
        self.assertTrue(r["requests"][2]["prefill_passes_mismatch"])
        self.assertEqual(r["requests"][2]["prefill_tokens"], 208)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--serve"]:
        serve(int(sys.argv[2]), sys.argv[3])
    else:
        unittest.main()
