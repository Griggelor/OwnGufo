"""Synthetic Nano long-session contract through the adapter and HTTP usage parser."""
import http.server
import json
import os
import threading
from types import SimpleNamespace
import re
import unittest
from unittest.mock import patch

import bridge
import long73
import probe70
from smoke71 import Stop

EXPECTED = ["719406 512189 483302 244571", "142307 380952 657142 896254", "642035 672105 830975 193264"]


def tokens(raw, digits=2):
    text = json.loads(raw)["messages"][0]["content"]
    return 17 + len(re.findall(r"\d{1,%d}|[A-Za-z]+|[^\w\s]|\n" % digits, text))


def response(index, source, *, target=130000):
    prompt = target + index * 64
    cached = {"none": 0, "live": target + 16, "ram": target - 80}[source]
    fresh = prompt - cached
    moved = 65536 if source == "ram" else 0
    metrics = dict(prefill_tokens=fresh, prefill_ms=fresh / 2, ttft_ms=fresh / 2 + 11,
                   prefill_chunks=1, decode_ms=400, draft_rounds=8, cache_hit=bool(cached),
                   cache_restore_ms=2 if moved else 0, cache_restore_bytes=moved, cache_disk_hit=False,
                   cache_snapshot_bytes=2048, cache_disk_queued_bytes=0,
                   component_cache=dict(schema="component-cache-v1", reuse=source, captures=1,
                                        captured_capacity_bytes=2048, global_ledger_bytes=8192,
                                        captured_checkpoint_ids=["PRIVATE"], selected_tokens=cached,
                                        prefilled_tokens=fresh, restored_bytes=moved, remapped_bytes=moved))
    if not cached:
        metrics.update(cache_miss_reason="no_compatible_boundary" if index else "no_checkpoint",
                       cache_common_prefix_tokens=129999 if index else 0, cache_checkpoint_tokens=0)
    return dict(choices=[dict(finish_reason="stop", message=dict(role="assistant",
                                                                 content=" " + EXPECTED[index] + "\n"))],
                usage=dict(prompt_tokens=prompt, cached_tokens=cached, completion_tokens=20,
                           total_tokens=prompt+20, draft_tokens=12, draft_tokens_accepted=8,
                           prompt_tokens_details=dict(cached_tokens=cached), prompt_tokens_per_second=2000,
                           completion_tokens_per_second=50, gufo=metrics))


class LongSession(unittest.TestCase):
    def test_exact_input_under_multiple_tokenizers(self):
        for digits in (1, 2, 3, 5):
            result = {}
            raw = long73.calibrate(lambda b, t: tokens(b, digits), result)
            self.assertEqual(tokens(raw, digits), 130000)
            self.assertLessEqual(len(result["counts"]), 16)
            self.assertLess(max(result["counts"]), 131072)
            if digits == 2:
                self.assertEqual(result["fixture_digest"],
                                 "c75807bf9c9576d67cfa73b3db4535a775e0182a492eac714d391f4cf632d715")

    def test_bad_count_never_generates(self):
        for value in (False, None, 0, 1000001, -1, 130000, 10.1, 700):
            result = {}
            with self.assertRaisesRegex(Stop, "count_invalid"):
                long73.exercise(lambda *_: value, self.fail, result, lambda _: None)
            self.assertLessEqual(len(result["counts"]), 2)
        with patch.object(long73.time, "monotonic", side_effect=[0, 1, 120, 121]), \
                self.assertRaisesRegex(Stop, "count_timeout"):
            long73.exercise(lambda *_: 44, self.fail, {}, lambda _: None)
        with patch.object(long73, "MAX_COUNTS", 2), self.assertRaisesRegex(Stop, "count_unreachable"):
            long73.exercise(lambda b, _: len(b), self.fail, {}, lambda _: None)

    def simulate(self, sources, result, observations):
        stages, sent, counted = [], [], []

        def count(raw, remaining):
            self.assertTrue(0 < remaining <= 30)
            counted.append(bridge.translate(bridge.COUNT, raw, {"enable_thinking": False}))
            return tokens(counted[-1])

        def send(step, raw):
            index = len(sent)
            self.assertEqual(step, stages[-1])
            translated = bridge.translate(bridge.CHAT, raw, {"enable_thinking": False})
            if not index:
                self.assertEqual(translated, counted[-1])
            data = json.loads(translated)
            self.assertFalse(data["stream"])
            self.assertEqual(data["max_tokens"], 64)
            self.assertEqual(data["reasoning_budget_tokens"], 0)
            self.assertFalse(data["chat_template_kwargs"]["enable_thinking"])
            messages = data["messages"]
            self.assertEqual(len(messages), 2*index+1)
            if index:
                self.assertEqual(messages[:-2], sent[-1])
                self.assertEqual(messages[-2], {"role":"assistant", "content":" " + EXPECTED[index-1] + "\n"})
            text = messages[0]["content"]
            label = ("ALPHA", "BRAVO", "CHARLIE")[index]
            self.assertIn(f"Read the {label} seal", messages[-1]["content"])
            self.assertIn(f"{label} seal: {EXPECTED[index]}", text[:256])
            self.assertEqual(text.count(EXPECTED[index]), 1)
            sent.append(messages)
            with patch.object(probe70, "request", return_value=response(index, sources[index])):
                return probe70.chat(None, None, None, observations, step, raw)

        long73.exercise(count, send, result, stages.append)
        self.assertEqual(stages, ["long_calibration", "long_cold", "long_followup", "long_return"])

    def test_loopback_adapter_counts_each_real_body(self):
        requests, notes, result, state = [], [], {}, {}

        class Native(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_POST(self):
                raw = self.rfile.read(int(self.headers["Content-Length"]))
                requests.append((self.path, raw, self.headers.get("Authorization")))
                index = len(json.loads(raw)["messages"]) // 2
                if self.path == bridge.COUNT:
                    payload = {"input_tokens": tokens(raw) + index*64}
                else:
                    payload = response(index, ("none", "live", "ram")[index])
                encoded = json.dumps(payload).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(encoded)))
                self.end_headers()
                self.wfile.write(encoded)

        args = SimpleNamespace(port=0, ctx_size=131072, chat_template_kwargs={"enable_thinking": False},
                               reasoning_budget=None)
        process = SimpleNamespace(pid=os.getpid(), poll=lambda: None)
        with http.server.HTTPServer(("127.0.0.1", 0), Native) as native, \
                bridge.StudioServer(args, "field-fixture") as adapter, \
                patch.object(bridge, "note", side_effect=notes.append), \
                patch.object(bridge, "child_cpu_seconds", return_value=0):
            adapter.inner = native.server_port
            adapter.watch = SimpleNamespace(admits=lambda: True, phase=lambda _: None)
            adapter.proc = process
            adapter.live.set()
            for host in (native, adapter):
                threading.Thread(target=host.serve_forever, args=(.02,), daemon=True).start()

            def count(raw, remaining):
                data = probe70.request(process, adapter.server_port, "field-fixture", body=raw, count_timeout=remaining)
                return data["input_tokens"]

            def send(step, raw):
                return probe70.chat(process, adapter.server_port, "field-fixture", state, step, raw)

            try:
                long73.exercise(count, send, result, lambda _: None)
                adapter.drain_post()
            finally:
                adapter.shutdown()
                native.shutdown()
        n = len(result["counts"])
        self.assertEqual([path for path, _, _ in requests], [bridge.COUNT]*n + [bridge.COUNT, bridge.CHAT]*3)
        self.assertFalse(any(auth for _, _, auth in requests))
        self.assertEqual(requests[n-1][1], requests[n][1])
        for i in range(n, n+6, 2):
            self.assertEqual(requests[i][1], requests[i+1][1])
        self.assertEqual(sum("event=chat_end " in note for note in notes), 3)
        self.assertNotIn("719406", json.dumps([notes, result, state]))

    def test_live_and_ram_are_distinguishable(self):
        result, state = {}, {}
        self.simulate(("none", "live", "ram"), result, state)
        self.assertTrue(result["reuse_verified"])
        self.assertEqual(result["answers_verified"], 3)
        self.assertEqual([x["original_prefix_not_reused"] for x in result["turns"]], [130000, 0, 80])
        rows = state["observations"]
        self.assertEqual([x["cache_reuse"] for x in rows], ["none", "live", "ram"])
        self.assertEqual([x["cache_restore_bytes"] for x in rows], [0, 0, 65536])
        self.assertEqual([x["prefill_tokens"] for x in rows], [130000, 48, 208])
        self.assertEqual([x["ttft_ms"] for x in rows], [65011, 35, 115])
        self.assertFalse(any("usage_mismatch" in x for x in rows))
        for forbidden in ("PRIVATE", "ALPHA", "719406", "Opening register"):
            self.assertNotIn(forbidden, json.dumps([result, state]))

    def test_miss_keeps_boundary_evidence_and_checks_next_turn(self):
        result, state = {}, {}
        with self.assertRaisesRegex(Stop, "long_reuse"):
            self.simulate(("none", "none", "live"), result, state)
        self.assertFalse(result["reuse_verified"])
        self.assertEqual(result["answers_verified"], 3)
        row = state["observations"][1]
        self.assertEqual(row["cache_miss_reason"], "no_compatible_boundary")
        self.assertEqual(row["common_prefix_tokens"], 129999)
        self.assertEqual(row["nearest_checkpoint_tokens"], 0)

    def test_hit_only_on_header_is_not_a_long_prefix(self):
        for cached in (1, 118, 119):
            result = {}

            def send(step, _):
                index = long73.STEPS.index(step)
                data = response(index, "live" if index else "none")
                if index == 1:
                    usage = data["usage"]
                    fresh = usage["prompt_tokens"] - cached
                    usage["cached_tokens"] = cached
                    usage["gufo"].update(prefill_tokens=fresh, prefill_ms=fresh / 2, ttft_ms=fresh / 2 + 11)
                    usage["gufo"]["component_cache"].update(selected_tokens=cached, prefilled_tokens=fresh)
                return data

            def run():
                long73.exercise(lambda b, _: tokens(b), send, result, lambda _: None)

            if cached <= 118:
                with self.assertRaisesRegex(Stop, "long_reuse"):
                    run()
            else:
                run()
            self.assertEqual(result["empty_fixture_tokens"], 118)
            self.assertEqual(result["reuse_verified"], cached > 118)

    def test_wrong_answer_stops_without_replay(self):
        for answer in (EXPECTED[0], EXPECTED[1][:-1], EXPECTED[1]+" PRIVATE", " "*65+EXPECTED[1]):
            data = response(1, "live")
            data["choices"][0]["message"]["content"] = answer
            result = {"answers_verified": 1}
            with self.assertRaisesRegex(Stop, "answer"):
                long73._verify(data, 1, result)
            self.assertEqual(result, {"answers_verified": 1})

    def test_reject_inconsistent_evidence(self):
        for section, key, bad in (
                ("usage", "cached_tokens", True), ("usage", "prompt_tokens", 131009),
                ("usage", "completion_tokens", 65), ("usage", "cached_tokens", 10),
                ("gufo", "component_cache", None), ("gufo", "cache_hit", False),
                ("gufo", "cache_disk_hit", True), ("gufo", "ttft_ms", 1),
                ("gufo", "prefill_ms", float("nan")), ("component", "selected_tokens", 1),
                ("component", "captures", -1), ("component", "restored_bytes", 0),
                ("component", "prefilled_tokens", 0), ("component", "reuse", "live"),
                ("component", "reuse", "PRIVATE")):
            with self.subTest(section=section, key=key):
                data = response(2, "ram")
                usage = data["usage"]
                metrics = usage["gufo"]
                {"usage":usage, "gufo":metrics, "component":metrics["component_cache"]}[section][key] = bad
                with self.assertRaises(Stop):
                    long73._verify(data, 2, dict(answers_verified=2, turns=[]))
        data = response(0, "none")
        data["usage"].update(prompt_tokens=129999)
        with self.assertRaisesRegex(Stop, "usage_fresh"):
            long73._verify(data, 0, dict(answers_verified=0, turns=[]))


if __name__ == "__main__":
    unittest.main()
