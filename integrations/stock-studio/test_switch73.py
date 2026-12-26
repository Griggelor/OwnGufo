"""A -> independent B -> A through the real request translation, simulated Nano."""
import json
import unittest
from unittest.mock import patch

import bridge
import long73
import probe70
from smoke71 import Stop
from test_long73 import EXPECTED, response, tokens

DELTA = "617532 405189 932647 786214"


def usage_for(reply, prompt, cached):
    usage = reply["usage"]
    metrics = usage["gufo"]
    fresh = prompt - cached
    usage.update(prompt_tokens=prompt, total_tokens=prompt+usage["completion_tokens"],
                 cached_tokens=cached, prompt_tokens_details=dict(cached_tokens=cached))
    metrics.update(prefill_tokens=fresh, prefill_ms=fresh / 2, ttft_ms=fresh / 2 + 11)
    metrics["component_cache"].update(selected_tokens=cached, prefilled_tokens=fresh)
    if not cached:
        metrics.update(cache_common_prefix_tokens=0, cache_miss_reason="no_checkpoint")


class Switch(unittest.TestCase):
    def simulate(self, source="ram", *, other=None, other_hit=0, reuse=None, wrong=-1, corrupt=False):
        self.result, self.trace, self.steps = {}, {}, []
        requests, stages, counted = [], [], []

        def count(raw, remaining):
            self.assertFalse(requests)
            self.assertTrue(0 < remaining <= 30)
            counted.append(bridge.translate(bridge.COUNT, raw, {"enable_thinking":False}))
            if source == "none":
                return tokens(counted[-1])
            text = json.loads(counted[-1])["messages"][0]["content"]
            return 118 + 14 * text.count("\n") + len(text.split("Index: ")[1].split("\n")[0].split())

        def send(step, raw):
            index = len(requests)
            self.steps.append(step)
            self.assertEqual(step, stages[-1])
            translated = bridge.translate(bridge.CHAT, raw, {"enable_thinking":False})
            request = json.loads(translated)
            self.assertEqual(request["max_tokens"], 64)
            self.assertFalse(request["stream"])
            self.assertEqual(request["temperature"], 0)
            messages = request["messages"]
            requests.append(messages)
            if index == 0:
                self.assertEqual(translated, counted[-1])
                if source == "none":
                    self.assertEqual(tokens(translated), 130000)
                self.assertEqual(len(messages), 1)
                self.assertIn("ALPHA seal: " + EXPECTED[0], messages[0]["content"])
                self.assertNotIn(DELTA, messages[0]["content"])
                answer = response(0, "none")
            elif index == 1:
                self.assertEqual([m["role"] for m in messages], ["user"])
                content = messages[0]["content"]
                self.assertTrue(content.startswith("Independent depot. DELTA seal: " + DELTA))
                self.assertEqual(content.count("\nbin "), 256)
                self.assertLess(len(raw), 8192)
                for secret in EXPECTED:
                    self.assertNotIn(secret, content)
                self.assertNotIn("Opening register", content)
                answer = response(1, "live" if other_hit else "none")
                answer["choices"][0]["message"]["content"] = DELTA
                usage_for(answer, tokens(raw) if other is None else other, other_hit)
                if corrupt:
                    answer["usage"]["gufo"]["component_cache"]["selected_tokens"] += 1
            else:
                self.assertEqual([m["role"] for m in messages], ["user", "assistant", "user"])
                self.assertEqual(messages[:1], requests[0])
                self.assertEqual(messages[1]["content"], " " + EXPECTED[0] + "\n")
                self.assertIn("CHARLIE", messages[2]["content"])
                for label in (DELTA, "DELTA", "Independent depot", "bin "):
                    self.assertNotIn(label, translated.decode())
                answer = response(2, source)
                if reuse is not None:
                    usage_for(answer, 130128, reuse)
            if index == wrong:
                answer["choices"][0]["message"]["content"] = EXPECTED[0] if index == 1 else DELTA
            with patch.object(probe70, "request", return_value=answer):
                return probe70.chat(None, None, None, self.trace, step, raw)

        try:
            long73.switch_exercise(count, send, self.result, stages.append)
        finally:
            report = json.dumps([self.result, self.trace], allow_nan=False)
            for label in (DELTA, "DELTA", "PRIVATE", "Independent depot", *EXPECTED):
                self.assertNotIn(label, report)
        self.assertEqual(stages, ["long_calibration", "long_cold", "long_followup", "long_return"])
        self.assertEqual(self.result["fixture"], 3)
        self.assertIs(self.result["switch_test"], True)
        self.assertEqual(self.result["answers_verified"], 3)
        self.assertEqual(self.result["empty_fixture_tokens"], self.result["counts"][0])
        self.assertEqual(self.result["counts"][-1], 130000)
        self.assertIsNone(self.result["turns"][1]["original_prefix_not_reused"])
        self.assertFalse(any("usage_mismatch" in r for r in self.trace["observations"]))

    def test_return_hit_and_separate_history(self):
        self.simulate()
        self.assertTrue(self.result["reuse_verified"])
        self.assertEqual([r["reuse"] for r in self.result["turns"]], ["none", "none", "ram"])
        self.assertEqual(self.result["turns"][2]["original_prefix_not_reused"], 80)
        self.assertEqual(self.trace["observations"][2]["cache_restore_bytes"], 65536)

    def test_miss_is_observed_even_when_b_hits(self):
        self.simulate("none", other_hit=2)
        self.assertIs(self.result["reuse_verified"], False)
        self.assertEqual(self.result["turns"][2]["original_prefix_not_reused"], 130000)
        self.assertEqual(self.trace["observations"][2]["prefill_tokens"], 130128)
        self.assertEqual(self.trace["observations"][2]["cache_miss_reason"], "no_compatible_boundary")

    def test_threshold_uses_only_return(self):
        self.simulate("live", other=8192)
        empty = self.result["counts"][0]
        for cached in (empty-1, empty, empty+1):
            self.simulate("ram", reuse=cached)
            self.assertIs(self.result["reuse_verified"], cached > empty)

    def test_wrong_conversation_is_not_accepted(self):
        for index in range(3):
            with self.subTest(index=index), self.assertRaisesRegex(Stop, "answer"):
                self.simulate(wrong=index)
            self.assertEqual(self.result["answers_verified"], index)
            self.assertEqual(len(self.steps), index+1)

    def test_short_turn_bounds_and_usage(self):
        self.simulate(other=1)
        for kwargs, expected in ((dict(other=0), "request_context"), (dict(other=8193), "request_context"),
                                 (dict(other=100, other_hit=100), "request_context"),
                                 (dict(corrupt=True), "usage_cache")):
            with self.subTest(kwargs=kwargs), self.assertRaisesRegex(Stop, expected):
                self.simulate(**kwargs)
            self.assertEqual(len(self.steps), 2)
            self.assertEqual(self.result["answers_verified"], 1)


if __name__ == "__main__":
    unittest.main()
