"""One real temporary effect; simulated Nano tokens, image interpretation and generation."""
import base64
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zlib

import agent73
import bridge
import long73
import probe70
import smoke71
from test_long73 import response

EXPECTED = ("719406 512189 483302 244571 142307 380952 657142 896254 "
            "642035 672105 830975 193264 523971 195823 304627 458261 "
            "880315 541287 354977 617439 397021 221560 436517 803612 "
            "506848 633723 971652 190745 473618 527451 937402 182935")


def tool_message():
    return dict(role="assistant", content=None, tool_calls=[dict(
        id="private_call_id", type="function", function=dict(
            name="write-note", arguments='{"note":{"text":"2+3=5\\n7-2=5"}}'))])


def count_input(raw):
    request = json.loads(raw)
    image, text = request["messages"][0]["content"]
    # Model independent stand-in for template, image grid, schema and rows.
    assert image["type"] == "image_url" and len(request["tools"]) == 1
    lines = text["text"].splitlines()
    tags = next(s for s in lines if s.startswith("Index:"))
    return 256 + len(json.dumps(request["tools"])) + 14 * len(lines) + len(tags.split()) - 1


class Agent(unittest.TestCase):
    def simulate(self, scenario="ok"):
        self.result, self.trace, self.steps, self.effects = {}, {}, [], []
        counted, history, stages, catalog = [], [], [], []
        temporary = tempfile.TemporaryDirectory
        with temporary() as outer:
            root = Path(outer)

            def count(raw, remaining):
                self.assertTrue(0 < remaining <= 30)
                self.assertFalse(history)
                counted.append(bridge.translate(bridge.COUNT, raw, {"enable_thinking": False}))
                return count_input(counted[-1])

            def send(step, raw):
                i = len(history)
                self.steps.append(step)
                self.assertEqual(step, ("long_cold", "long_followup", "long_return")[i])
                self.assertEqual(stages[-1], step)
                translated = bridge.translate(bridge.CHAT, raw, {"enable_thinking": False})
                request = json.loads(translated)
                self.assertEqual(request["max_tokens"], (320, 128, 24)[i])
                self.assertEqual(request["tool_choice"], ("auto", "required", "auto")[i])
                self.assertFalse(request["parallel_tool_calls"])
                self.assertFalse(request["stream"])
                self.assertFalse(request["chat_template_kwargs"]["enable_thinking"])
                self.assertEqual(request["reasoning_budget_tokens"], 0)
                self.assertEqual(request["temperature"], 0)
                messages = request["messages"]
                self.assertEqual(len(messages), (1, 3, 5)[i])
                self.assertEqual(raw.count(b"data:image/png;base64,"), 1)
                self.assertEqual(raw.count(b'"image_url":'), 1)
                if i:
                    self.assertEqual(messages[:-2], history[-1])
                    self.assertEqual(request["tools"], catalog)
                else:
                    self.assertEqual(translated, counted[-1])
                    self.assertEqual(count_input(translated), 130000)
                    catalog.extend(request["tools"])
                    self.assertEqual([x["function"]["name"] for x in catalog], ["write-note"])
                    image, text = messages[0]["content"]
                    png = base64.b64decode(image["image_url"]["url"].split(",")[1], validate=True)
                    self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
                    pixels = zlib.decompress(png[png.index(b"IDAT")+4:])
                    self.assertEqual(pixels, (b"\x00"+bytes((255,0,0))*192+bytes((0,0,255))*192)*256)
                    self.assertNotIn("red blue", text["text"].lower())
                    self.assertIn("ALPHA seal: 719406 512189 483302 244571", text["text"][:256])
                history.append(messages)
                reply = response(i, ("none", "live", "ram")[i])
                choice = reply["choices"][0]
                if not i:
                    colors = "blue red" if scenario == "colors" else "Red Blue"
                    choice["message"]["content"] = colors+" "+EXPECTED
                    self.assertTrue(text["text"].endswith("Item 28: 182935"))
                    if scenario != "too_short":
                        reply["usage"].update(completion_tokens=140, total_tokens=130140, completion_tokens_per_second=350)
                    if scenario == "late_marker":
                        choice["message"]["content"] = colors+" "+EXPECTED[:-1]+"0"
                    if scenario == "marker":
                        choice["message"]["content"] = colors+" "+EXPECTED.replace("244571", "244570")
                elif i == 1:
                    self.assertFalse(list(root.iterdir()))
                    self.assertEqual(messages[1]["content"], "Red Blue "+EXPECTED)
                    choice.update(finish_reason="tool_calls", message=tool_message())
                    call = choice["message"]["tool_calls"][0]
                    if scenario == "wrong_tool":
                        call["function"]["name"] = "run"
                    elif scenario == "double":
                        choice["message"]["tool_calls"].append(call)
                    elif scenario == "extra_argument":
                        call["function"]["arguments"] = '{"path":"private","note":{"text":"2+3=5\\n7-2=5"}}'
                    elif scenario == "padding":
                        call["function"]["arguments"] += " " * 300
                    elif scenario == "bad_usage":
                        reply["usage"]["gufo"]["component_cache"]["selected_tokens"] = 0
                    elif scenario == "short_hit":
                        u = reply["usage"]
                        u.update(cached_tokens=1, prompt_tokens_details={"cached_tokens": 1})
                        u["gufo"].update(prefill_tokens=130063, prefill_ms=65031.5, ttft_ms=65050)
                        u["gufo"]["component_cache"].update(selected_tokens=1, prefilled_tokens=130063)
                    reply["usage"].update(completion_tokens=80, total_tokens=130144, completion_tokens_per_second=200)
                else:
                    self.assertEqual(messages[3], tool_message())
                    self.assertEqual(messages[4]["tool_call_id"], "private_call_id")
                    self.assertEqual(messages[4]["role"], "tool")
                    receipt = json.loads(messages[4]["content"])["receipt"]
                    self.assertRegex(receipt, r"^[0-9a-f]{8}$")
                    path, = root.glob("*/note.json")
                    self.assertEqual(json.loads(path.read_bytes()),
                                     {"note":{"text":"2+3=5\n7-2=5"}, "receipt":receipt})
                    self.effects.append(receipt)
                    if scenario == "changed":
                        path.write_text("{}", encoding="utf-8")
                    choice["message"]["content"] = "wrong" if scenario == "receipt" else receipt
                if scenario == ("early_tool", "", "late_tool")[i]:
                    choice.update(finish_reason="tool_calls", message=tool_message())
                with patch.object(probe70, "request", return_value=reply):
                    return probe70.chat(None, None, None, self.trace, step, raw)

            with patch.object(smoke71.tempfile, "TemporaryDirectory",
                              side_effect=lambda **kw: temporary(dir=root, **kw)) as directory:
                try:
                    agent73.exercise(count, send, self.result, stages.append)
                finally:
                    self.directories = directory.call_count
                    self.assertFalse(list(root.iterdir()))
                    summary = json.dumps([self.trace, self.result], allow_nan=False)
                    for field in ("private_call_id", "PRIVATE", "719406", "2+3=5", "image/png", str(root), *self.effects):
                        self.assertNotIn(field, summary)
        self.assertEqual(stages, ["long_calibration", "long_cold", "long_followup", "long_return"])

    def test_real_effect_and_receipt(self):
        self.simulate()
        self.assertEqual(self.directories, 1)
        self.assertEqual(len(self.effects), 1)
        self.assertEqual(self.result["answers_verified"], 3)
        import hashlib
        self.assertEqual(self.result["cold_image_answer_digest"],
                         hashlib.sha256(("Red Blue "+EXPECTED).encode("ascii")).hexdigest())
        for flag in ("multimodal", "vision_answer", "readback", "tool_cleanup", "reuse_verified"):
            self.assertIs(self.result[flag], True)
        self.assertEqual([x["reuse"] for x in self.result["turns"]], ["none", "live", "ram"])
        self.assertEqual(self.result["counts"][-1], 130000)
        self.assertFalse(any("usage_mismatch" in r for r in self.trace["observations"]))

    def test_no_write_on_first_or_second_turn_violation(self):
        for scenario, reason in (("colors", "vision_answer"), ("marker", "vision_answer"),
                                 ("late_marker", "vision_answer"), ("too_short", "output_length"),
                                 ("early_tool", "finish"), ("wrong_tool", "tool_identity"),
                                 ("double", "tool_count"), ("extra_argument", "tool_arguments"),
                                 ("padding", "tool_arguments"), ("bad_usage", "usage_cache")):
            with self.subTest(scenario=scenario), self.assertRaisesRegex(smoke71.Stop, reason):
                self.simulate(scenario)
            self.assertEqual(self.directories, 0)
            self.assertFalse(self.effects)

    def test_cleanup_without_retries_after_write(self):
        for scenario, reason in (("changed", "tool_changed"), ("late_tool", "finish"),
                                 ("receipt", "answer"), ("short_hit", "long_reuse")):
            with self.subTest(scenario=scenario), self.assertRaisesRegex(smoke71.Stop, reason):
                self.simulate(scenario)
            self.assertEqual(self.directories, 1)
            self.assertEqual(len(self.effects), 1)
            self.assertEqual(tuple(self.steps), long73.STEPS)
            self.assertIs(self.result["reuse_verified"], False)


if __name__ == "__main__":
    unittest.main()
