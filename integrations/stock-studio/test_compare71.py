"""Fresh-work checks with a real adapter and a simulated tokenizer/engine on loopback."""
import hashlib
import http.server
import json
import os
from pathlib import Path
import re
import sys
import threading
import time
from copy import deepcopy
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import bridge
import compare71 as compare
import memory_watch
import probe70 as probe
from test_field70 import run87
from test_evidence73 import DRAFTS, prefill87 as prefill
from test_probe70 import free_port


def count_tokens(data, digits=2):
    text = json.loads(data)["messages"][0]["content"]
    return 17 + len(re.findall(r"\d{1,%d}|[A-Za-z]+|[^\w\s]|\n" % digits, text))


def response(data, generated=140):
    lines = json.loads(data)["messages"][0]["content"].splitlines()
    output = []
    for line in lines:
        if line.startswith("RUSH "):
            status, order, lot, route, crate = line.split()
            output.append(f"{crate} {route} {lot} {order}")
    assert len(output) == 8
    return dict(choices=[dict(finish_reason="stop", message=dict(role="assistant", content="\n".join(output)))],
                usage=dict(completion_tokens=generated, prompt_tokens=6001, cached_tokens=0,
                           draft_tokens=128, draft_tokens_accepted=60, total_tokens=6001+generated,
                           prompt_tokens_details=dict(cached_tokens=0), prompt_tokens_per_second=2000,
                           completion_tokens_per_second=generated/2.4501,
                           gufo=dict(cache_hit=False, cache_disk_hit=False, prefill_tokens=6001, cache_disk_queued_bytes=0,
                                     prefill_ms=3000.5, decode_ms=2450.1, ttft_ms=3100.2, draft_rounds=80,
                                     cache_restore_ms=0, cache_snapshot_bytes=0, cache_restore_bytes=0,
                                     prefill_chunks=2)))


def serve(port, scenario):
    studio = scenario == "studio-long"
    context = int(sys.argv[5])
    assert context in (8192, 131072)
    assert sys.argv[4:] == ["-c", str(context), "--cache-ram-mib", "0"]
    for line in run87(requested=0, selected=0):
        if context == 131072:
            line = line.replace("context=8192", "context=131072").replace("context_tokens=8192", "context_tokens=131072")
        if "event=adapter_input" in line:
            break
        if "event=memory " not in line and "event=memory_window" not in line:
            if "event=load_completed" in line:
                line += " disk_cache=off"
            print(line)
    process = SimpleNamespace(pid=os.getpid(), poll=lambda: None)
    watch = memory_watch._Watch(process, bridge.note, strict=True)
    clock = SimpleNamespace(ms=100000, monotonic=time.monotonic, process_time=time.process_time)
    clock.time_ns = lambda: clock.ms*1000000
    bridge.time = clock
    memory_watch.time = clock

    def sample(phase, t):
        clock.ms = t
        watch.record(phase, (9500, 10000, 50, 20, 65000, 100), t/1000)

    cancellation = scenario == "prefill-cancel"

    def phase(name):
        if name == "prepare":
            sample("prepare", clock.ms + 4)
        elif name == "chat":
            sample("chat", 100750 if cancellation and native.sent else 100500)
        elif cancellation and clock.ms == 100500:
            sample("idle", 100600)
        elif clock.ms < 100500:
            sample("idle", clock.ms + 4)
        else:
            for i in range(260):
                sample("idle", 101010 + 250*i)

    class Native(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            assert not self.headers.get("Authorization")
            raw = self.rfile.read(int(self.headers["Content-Length"]))
            body = json.loads(raw)
            if cancellation and self.server.sent:
                self.recover(raw, body)
                return
            assert body["stream"] is False and body["temperature"] == int(studio)
            assert body["chat_template_kwargs"]["enable_thinking"] is studio
            if studio:
                assert context == 131072 and body["max_tokens"] == 2048
                assert body["seed"] == 85 and body["reasoning_effort"] == "high"
                assert body["min_p"] == .01 and body["top_k"] == 0 and body["top_p"] == 1
                assert body["presence_penalty"] == 1 and "reasoning_budget_tokens" not in body
            else:
                assert body["max_tokens"] == 320 and body["reasoning_budget_tokens"] == 0
            if self.path == bridge.COUNT:
                assert not self.server.sent
                self.server.counted.append(raw)
                value = 5900 if scenario == "stuck" else count_tokens(raw)
                obj = dict(input_tokens=value)
                print("event=completed method=POST path=/v1/chat/completions/input_tokens status=200 outcome=completed")
            else:
                assert self.path == bridge.CHAT and not self.server.sent
                # Last calibration, the adapter's own count, actual inference.
                assert self.server.counted[-2:] == [raw, raw] and count_tokens(raw) == (128000 if studio else 6001)
                self.server.sent = True
                if cancellation:
                    # No status line, headers or body. Release only once the
                    # adapter closes the upstream socket on client disconnect.
                    print(prefill(5632))
                    self.connection.settimeout(4)
                    try:
                        assert self.connection.recv(1) == b""
                    except ConnectionResetError:
                        pass
                    # A single write, like Gufo. Adapter shutdown is logged
                    # concurrently and stdout/stderr share the same pipe.
                    sys.stdout.write(
                        "event=completed method=POST path=/v1/chat/completions status=499 "
                        "outcome=disconnected prompt_tokens=6001 prefill_tokens=0 generated_tokens=0 "
                        "finish=cancelled cache=miss cached_tokens=0 draft_rounds=0 draft_proposed=0 draft_accepted=0\n")
                    return
                obj = response(raw)
                if scenario == "corrupt":
                    obj["choices"][0]["message"]["content"] = "private"
                if scenario == "cached":
                    obj["usage"]["cached_tokens"] = 1
                if scenario == "stale":
                    obj["usage"]["gufo"]["prefill_tokens"] = 5999
                if scenario == "missing":
                    del obj["usage"]["gufo"]["prefill_tokens"]
                print("event=nano_lookup hit=1" if scenario == "lookup_only" else "event=nano_mtp source=lanes")
                if studio:
                    obj["usage"].update(prompt_tokens=128000, total_tokens=128140)
                    obj["usage"]["gufo"].update(prefill_tokens=128000, prefill_ms=64000, prefill_chunks=4, ttft_ms=64100)
                    print("event=nano_wide result=allocated bytes=10000000000")
                    print("event=nano_minp85 result=compact")
                    print("event=nano_mtp86 k=32 phase=launch")
                    pos = 0
                    for n in (32768, 32768, 32768, 29696):
                        print(prefill(n, True, pos=pos))
                        pos += n
                else:
                    print(prefill(5632))
                    print(prefill(369, pos=5632))
                print("event=nano_wait final_us=7")
                for i in range(80):
                    depth = 1 + (i < 48)
                    if studio:
                        print(f"event=nano_verify86 source=mtp rows={depth+1} listed={depth+1} overflow=0 "
                              f"reuse={depth+1} compact={1+int(i<48)} full=0 bonus_compact={int(48<=i<60)} bonus_full=0")
                    print(f"event=nano_cost79 source=mtp proposed={depth} accepted={int(i<60)} rows={depth+1} "
                          f"depth={depth} draft_us=20 wait_us=10 verify_us=60 round_us=100 mode=0 "
                          f"direct={depth} inline_ids=1 fast81=1 probe81=0 skip81=0 greedy81=0 guided81=0 possible81=0")
                    print(f"event=nano_drafts source=mtp proposed={1+(i<48)} accepted={int(i<60)} us=100 expanded=0")
                sample("chat", 100750)
                clock.ms = 101000
                done = ("event=completed method=POST path=/v1/chat/completions status=200 outcome=completed "
                      "prompt_tokens=6001 prefill_tokens=6001 generated_tokens=140 finish=stop "
                      "cache=miss cached_tokens=0 cache_restore_ms=0.0 acceptance_pct=46.9 draft_rounds=80 draft_proposed=128 draft_accepted=60 "
                      "duration_ms=5655.2 ttft_ms=3100.2 prefill_tps=2000.0 decode_tps=57.1")
                if studio:
                    done = done.replace("=6001 ", "=128000 ").replace("5655.2", "66650.2").replace("3100.2", "64100.0")
                print(done)
            self.answer(obj)

        def recover(self, raw, body):
            assert not self.server.recovered and not body.get("stream") and "tools" not in body
            assert body["messages"] == [{"role": "user", "content": "What is 23 plus 19? Answer with the number only."}]
            assert body["max_tokens"] == 24 and body["temperature"] == 0
            tokens = count_tokens(raw)
            if self.path == bridge.COUNT:
                assert self.server.recount is None
                self.server.recount = raw
                print("event=completed method=POST path=/v1/chat/completions/input_tokens status=200 outcome=completed")
                self.answer(dict(input_tokens=tokens))
                return
            assert self.path == bridge.CHAT and raw == self.server.recount
            self.server.recovered = True
            print(prefill(tokens))
            print("event=nano_wait final_us=9")
            clock.ms = 101000
            print("event=completed method=POST path=/v1/chat/completions status=200 outcome=completed "
                  f"prompt_tokens={tokens} prefill_tokens={tokens} generated_tokens=1 finish=stop "
                  "cache=miss cached_tokens=0 cache_restore_ms=0.0 draft_rounds=0 draft_proposed=0 draft_accepted=0 "
                  f"duration_ms=250.0 ttft_ms=200.0 prefill_tps={tokens*5}.0 decode_tps=20.0")
            self.answer(dict(choices=[dict(finish_reason="stop", message=dict(role="assistant", content="42"))],
                             usage=dict(prompt_tokens=tokens, completion_tokens=1, total_tokens=tokens+1,
                                        draft_tokens=0, draft_tokens_accepted=0, cached_tokens=0,
                                        prompt_tokens_details=dict(cached_tokens=0), prompt_tokens_per_second=tokens*5,
                                        completion_tokens_per_second=20, gufo=dict(
                                            cache_hit=False, cache_disk_hit=False, prefill_tokens=tokens,
                                            prefill_ms=200, decode_ms=50, ttft_ms=200, draft_rounds=0,
                                            cache_restore_ms=0, cache_snapshot_bytes=0, cache_restore_bytes=0,
                                            cache_disk_queued_bytes=0, prefill_chunks=1))))

        def answer(self, obj):
            data = json.dumps(obj).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    sample("load", 100000)
    sample("ready", 100250)
    args = SimpleNamespace(port=port, ctx_size=context, chat_template_kwargs={"enable_thinking": studio},
                           reasoning_budget=None)
    with http.server.HTTPServer(("127.0.0.1", 0), Native) as native, \
            bridge.StudioServer(args, os.environ["LLAMA_API_KEY"]) as adapter:
        native.counted = []
        native.sent = native.recovered = False
        native.recount = None
        adapter.inner = native.server_port
        adapter.proc = process
        adapter.watch = SimpleNamespace(admits=lambda: True, phase=phase)
        adapter.live.set()
        for host in (native, adapter):
            threading.Thread(target=host.serve_forever, args=(.02,), daemon=True).start()
        assert input() == "field-stop"
        adapter.drain_post()
        assert native.sent and (not cancellation or native.recovered)
        print("G87 event=field_stopped")
        watch.flush_window()
        clock.ms = 166002
        watch.emit("idle", watch.extrema, summary=True)
        adapter.shutdown()
        native.shutdown()


class Calibration(unittest.TestCase):
    def test_six_tokenizer_shapes_and_determinism(self):
        for digits in range(1,7):
            calls = []
            def count(raw, remaining):
                self.assertGreater(remaining, 0)
                calls.append(raw)
                return count_tokens(raw, digits)
            state = {}
            payload = compare.calibrate(count, state)
            self.assertEqual(payload, calls[-1])
            self.assertEqual(state["fixture_digest"], hashlib.sha256(payload).hexdigest())
            self.assertEqual(state["counts"][-1], 6001)
            self.assertLessEqual(len(calls), 16)
            self.assertEqual(len(set(calls)), len(calls))
            self.assertEqual(payload, compare.calibrate(count, {}))
            prompt = json.loads(payload)["messages"][0]["content"].splitlines()
            self.assertEqual(prompt[4], "RUSH 719406 512189 483302 244571")
            self.assertEqual(prompt[-3], "RUSH 473618 527451 937402 182935")
            self.assertEqual(len(prompt[4:-2]), len(set(prompt[4:-2])))
            data = response(payload)
            self.assertTrue(data["choices"][0]["message"]["content"].startswith("244571 483302 512189 719406\n"))
            compare.verify(data)

    def test_impossible_count_timeout_and_bad_values(self):
        for invalid in (True, 0, -1, "6001", 6001.0, None, 1000001):
            with self.assertRaisesRegex(probe.Stop, "count_invalid"):
                compare.calibrate(lambda *_: invalid, {})
        state = {}
        with self.assertRaisesRegex(probe.Stop, "count_unreachable"):
            compare.calibrate(lambda raw, _: count_tokens(raw)//2*2, state)
        self.assertLessEqual(len(state["counts"]), 16)
        with patch.object(compare.time, "monotonic", side_effect=[0,0,31,31]), \
                self.assertRaisesRegex(probe.Stop, "count_timeout"):
            compare.calibrate(lambda *_: 6001, {})

    def test_reply_semantics_and_fresh_usage(self):
        valid = response(compare.payload(compare.records()[:160], 0))
        for n in (65, 140, 320):
            valid["usage"]["completion_tokens"] = n
            compare.verify(valid)
        for key, value in (("cached_tokens", 1), ("cached_tokens", False), ("prompt_tokens", 6000),
                           ("completion_tokens", 64), ("completion_tokens", 321), ("completion_tokens", True)):
            bad = deepcopy(valid)
            bad["usage"][key] = value
            with self.assertRaises(probe.Stop):
                compare.verify(bad)
        for key, value in (("prefill_tokens", 6000), ("cache_hit", True), ("cache_disk_hit", True),
                           ("decode_ms", 0), ("ttft_ms", float("nan")), ("prefill_ms", None),
                           ("ttft_ms", 200), ("cache_restore_ms", 12), ("cache_restore_bytes", 1)):
            bad = deepcopy(valid)
            bad["usage"]["gufo"][key] = value
            with self.assertRaises(probe.Stop):
                compare.verify(bad)
        for line in (0, 3, 7):
            bad = deepcopy(valid)
            msg = bad["choices"][0]["message"]
            lines = msg["content"].splitlines()
            lines[line] = lines[line][::-1]
            msg["content"] = "\n".join(lines)
            with self.assertRaisesRegex(probe.Stop, "answer"):
                compare.verify(bad)

    def test_modes_exclusive_before_launch(self):
        with patch.object(probe, "child") as proc, self.assertRaisesRegex(probe.Stop, "exclusive_mode"):
            probe.run([], None, 1, plus=True, compare=True)
        proc.assert_not_called()


class Comparison(unittest.TestCase):
    def simulate(self, scenario, context=8192):
        port = free_port()
        cmd = [sys.executable, "-B", "-u", Path(__file__).resolve(), "--serve", str(port), scenario, "-c", str(context)]
        studio = scenario == "studio-long"
        with patch.object(probe.time, "perf_counter_ns", side_effect=[0,67_000_000_000 if studio else 5_800_000_000]), \
                patch.object(probe, "now_ms", side_effect=[101001,166001]):
            result = probe.run(cmd, Path(__file__).resolve().parent, port, idle=.1, compare=not studio, studio_sample=studio, context=context)
        for private in ("secret", "private", "pid", "719406", "RUSH", "manifest", "Authorization"):
            self.assertNotIn(private, json.dumps(result, allow_nan=False))
        return result

    def test_studio_long_86(self):
        report = self.simulate("studio-long", 131072)
        self.assertEqual(report["verdict"], "pass", report["reasons"])
        self.assertEqual(report["studio_sample"]["verified_fields"], 32)
        self.assertEqual(report["studio_calibration"]["counts"][-1], 128000)
        self.assertEqual(report["studio_calibration"]["fixture_digest"], report["studio_sample"]["fixture_digest"])
        self.assertEqual(report["native86"]["total"]["reused_passes"], 80)
        self.assertEqual(report["native86"]["total"]["reuse"], 208)
        self.assertEqual(report["requests"][0]["native86"]["total"]["bonus_compact"], 12)

    def test_calibrated_prefill_cancel_and_recovery(self):
        port = free_port()
        cmd = [sys.executable, "-B", "-u", Path(__file__).resolve(), "--serve", str(port),
               "prefill-cancel", "-c", "8192"]
        with patch.object(probe, "now_ms", side_effect=[101001, 166001]):
            r = probe.run(cmd, Path(__file__).resolve().parent, port,
                          idle=.1, prefill_cancel=True, context=8192)
        self.assertEqual(r["verdict"], "pass", r)
        self.assertEqual((r["generation"], r["context"], r["chats"], r["generated_tokens"]), (87, 8192, 2, 1))
        counts = r["cancel_calibration"]["counts"]
        self.assertEqual(counts[-1], 6001)
        self.assertEqual((r["calibration_requests"], r["count_completions"]), (len(counts), len(counts)+2))
        cut, recovered = r["requests"]
        self.assertEqual((cut["finish"], recovered["finish"]), ("cancelled", "stop"))
        self.assertEqual(cut["prefill_passes"]["narrow"]["rows"], 5632)
        self.assertEqual(recovered["generated_tokens"], 1)
        self.assertTrue(r["shutdown_confirmed"])
        test = r["cancel_test"]
        self.assertTrue(test["before_headers"] and test["native_cancelled"] and test["recovery_ok"])
        self.assertEqual(test["generated_tokens"], 0)
        self.assertIsNone(test["gpu_stop_ms"])
        self.assertGreaterEqual(r["chat_samples"], 2)
        self.assertGreater(r["prepare_samples"], 0)
        self.assertGreaterEqual(r["idle_samples"], 260)
        self.assertEqual(r["idle_ms"], 65000)
        for private in ("719406", "RUSH", "Authorization", "23 plus 19"):
            self.assertNotIn(private, json.dumps(r, allow_nan=False))

    def test_one_generation_after_counts(self):
        r = self.simulate("ok")
        self.assertEqual(r["verdict"], "pass", r)
        self.assertTrue(r["comparison"]["answer_verified"])
        self.assertEqual(r["chats"], 1)
        self.assertEqual(r["generated_tokens"], 140)
        self.assertEqual(r["requests"][0]["prefill_tokens"], 6001)
        self.assertGreater(r["prepare_samples"], 0)
        self.assertEqual(r["calibration_requests"], len(r["comparison"]["counts"]))
        self.assertEqual(r["count_completions"], r["calibration_requests"] + 1)

    def test_lookup_only_preserves_measurements_without_mtp_qualification(self):
        report = self.simulate("lookup_only")
        self.assertEqual(report["verdict"], "incomplete", report)
        self.assertEqual(report["reasons"], ["mtp_execution"])
        self.assertTrue(report["lookup_hit"])
        self.assertTrue(report["comparison"]["answer_verified"])
        self.assertEqual(report["requests"][0]["prefill_tps"], 2000.0)

    def test_explicit_long_capacity_same_task(self):
        r = self.simulate("ok", 131072)
        self.assertEqual(r["verdict"], "pass", r)
        self.assertEqual((r["requested_context"], r["context"], r["load"]["context_tokens"]), (131072,)*3)
        self.assertEqual(r["comparison"]["target"], 6001)
        self.assertEqual((r["comparison"]["fixture"], r["comparison"]["max_tokens"]), (1, 320))
        row, = r["requests"]
        self.assertEqual((row["cached_tokens"], row["prompt_tokens"], row["prefill_tokens"]), (0, 6001, 6001))

    def test_long_http_counter_mismatch_or_missing(self):
        for scenario in ("cached", "stale", "missing"):
            with self.subTest(scenario=scenario):
                r = self.simulate(scenario, 131072)
                self.assertEqual(r["verdict"], "fail")
                self.assertIn("usage_fresh", r["reasons"])
                if scenario != "missing":
                    self.assertIn("usage_mismatch", r["reasons"])

    def test_no_generation_on_stalled_count(self):
        r = self.simulate("stuck")
        self.assertIn("count_invalid", r["reasons"])
        self.assertEqual(r["chats"], 0)

    def test_answer_failure_no_retry(self):
        r = self.simulate("corrupt")
        self.assertIn("answer", r["reasons"])
        self.assertEqual(r["chats"], 1)
        self.assertNotIn("answer_verified", r["comparison"])


if __name__ == "__main__":
    if sys.argv[1:2] == ["--serve"]:
        serve(int(sys.argv[2]), sys.argv[3])
    else:
        unittest.main()
