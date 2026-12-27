"""Cross 65536 on the first answer, then require two real prefix hits."""
import hashlib
import json
import unittest

import bridge
import long73
from smoke71 import Stop
from test_long73 import EXPECTED, response, tokens


def turn(index, *, cached=None, generated=20):
    prompt = 65528 + 64 * index
    if cached is None:
        cached = [0, 65536, 65448][index]
    data = response(index, "none" if not cached else "live" if index == 1 else "ram")
    usage = data["usage"]
    usage.update(prompt_tokens=prompt, cached_tokens=cached, completion_tokens=generated,
                 total_tokens=prompt+generated, prompt_tokens_details=dict(cached_tokens=cached))
    fresh = prompt - cached
    usage["gufo"].update(prefill_tokens=fresh, prefill_ms=fresh / 2, ttft_ms=fresh / 2 + 11)
    usage["gufo"]["component_cache"].update(selected_tokens=cached, prefilled_tokens=fresh)
    return data


class Boundary(unittest.TestCase):
    def test_exact_cold_request_and_followups(self):
        for digits in (1, 2, 3, 5):
            with self.subTest(digits=digits):
                result = {"boundary79": True, "target": 130000}
                counted, sent, stages = [], [], []

                def count(raw, remaining):
                    self.assertTrue(0 < remaining <= 30)
                    counted.append(bridge.translate(bridge.COUNT, raw))
                    return tokens(counted[-1], digits)

                def send(step, raw):
                    index = len(sent)
                    self.assertEqual(step, stages[-1])
                    translated = bridge.translate(bridge.CHAT, raw)
                    messages = json.loads(translated)["messages"]
                    if index:
                        self.assertEqual(messages[:-2], sent[-1])
                        self.assertEqual(messages[-2]["content"].strip(), EXPECTED[index-1])
                    else:
                        self.assertEqual(counted[-1], translated)
                        self.assertEqual(tokens(translated, digits), 65528)
                        self.assertEqual(result["fixture_digest"], hashlib.sha256(raw).hexdigest())
                    label = ("ALPHA", "BRAVO", "CHARLIE")[index]
                    self.assertIn("Read the " + label + " seal", messages[-1]["content"])
                    self.assertIn(EXPECTED[index], messages[0]["content"][:256])
                    sent.append(messages)
                    return turn(index, generated=9 if not index else 20)

                long73.exercise(count, send, result, stages.append)
                self.assertEqual(stages, ["long_calibration", "long_cold", "long_followup", "long_return"])
                self.assertLessEqual(len(counted), 16)
                self.assertEqual(result["target"], 65528)
                self.assertEqual(result["counts"][-1], 65528)
                self.assertEqual(result["answers_verified"], 3)
                self.assertTrue(result["reuse_verified"])
                self.assertEqual([x["original_prefix_not_reused"] for x in result["turns"]], [65528, 0, 80])

    def test_only_explicit_true_selects_smaller_input(self):
        for value in (False, None, 1, "true"):
            with self.subTest(value=value):
                result = {"boundary79": value, "target": 65528}
                long73.exercise(lambda data, _: tokens(data),
                                lambda step, _: response(long73.STEPS.index(step), "none" if step == "long_cold" else "live"),
                                result, lambda _: None)
                self.assertEqual(result["target"], 130000)
                self.assertEqual(result["counts"][-1], 130000)
        for value in (65527, 65529, 65536, 65528.0, True):
            with self.assertRaisesRegex(Stop, "long_target"):
                long73.calibrate(self.fail, {}, target=value)

    def test_smaller_or_warm_or_uncrossed_never_reaches_followup(self):
        for change, reason in (({"prompt_tokens": 65527}, "usage_fresh"), ({"prompt_tokens": 65529}, "usage_fresh"),
                               ({"cached_tokens": 1}, "usage_fresh"), ({"completion_tokens": 7}, "boundary_not_crossed"),
                               ({"completion_tokens": 8}, "boundary_not_crossed"), ({"completion_tokens": True}, "usage_invalid")):
            with self.subTest(change=change):
                stages = []
                result = {"boundary79": True}

                def send(step, raw):
                    data = turn(0)
                    data["usage"].update(change)
                    return data

                with self.assertRaisesRegex(Stop, reason):
                    long73.exercise(lambda data, _: tokens(data), send, result, stages.append)
                self.assertEqual(stages, ["long_calibration", "long_cold"])
                self.assertFalse(result["reuse_verified"])

    def test_mutated_target_does_not_change_freshness_rule(self):
        result = {"boundary79": True}

        def send(step, raw):
            result.update(target=130000, boundary79=False)
            result["counts"][-1] = 130000
            return response(0, "none")

        with self.assertRaisesRegex(Stop, "usage_fresh"):
            long73.exercise(lambda data, _: tokens(data), send, result, lambda _: None)
        self.assertEqual(result["answers_verified"], 0)

    def test_reuse_must_exceed_template_on_both_returns(self):
        for affected in (1, 2):
            result = {"boundary79": True}

            def send(step, raw):
                i = long73.STEPS.index(step)
                return turn(i, cached=result["counts"][0] if i == affected else None)

            with self.assertRaisesRegex(Stop, "long_reuse"):
                long73.exercise(lambda data, _: tokens(data), send, result, lambda _: None)
            self.assertEqual(result["answers_verified"], 3)
            self.assertFalse(result["reuse_verified"])

    def test_wrong_second_answer_stops_before_return(self):
        stages, result = [], {"boundary79": True}

        def send(step, raw):
            index = long73.STEPS.index(step)
            data = turn(index)
            if index == 1:
                data["choices"][0]["message"]["content"] = EXPECTED[0]
            return data

        with self.assertRaisesRegex(Stop, "answer"):
            long73.exercise(lambda data, _: tokens(data), send, result, stages.append)
        self.assertEqual(stages, ["long_calibration", "long_cold", "long_followup"])
        self.assertEqual(result["answers_verified"], 1)

    def test_followup_must_be_on_far_side(self):
        data = turn(1, cached=65500)
        data["usage"]["prompt_tokens"] = 65536
        data["usage"]["gufo"].update(prefill_tokens=36)
        data["usage"]["gufo"]["component_cache"]["prefilled_tokens"] = 36
        with self.assertRaisesRegex(Stop, "request_context"):
            long73.record_usage(data, 1, {"turns":[]}, target=65528)
