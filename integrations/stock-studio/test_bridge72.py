"""Adapter regressions with synthetic Studio requests and Gufo streams."""
import http.client
import json
import unittest
from unittest.mock import Mock, patch

import bridge as b
from test_bridge import BODY, fetch, launch


ROUTES = (b.CHAT, b.COUNT, "/apply-template")
RESPONSES = ("/v1/responses", "/v1/responses/input_tokens")


def tool(name, value):
    return {"type": "function", "function": {"name": name, "parameters": {
        "type": "object", "properties": {"x": {"enum": [value]}}}}}


class Bridge72(unittest.TestCase):
    def test_escaped_mixed_image_rewrite_uses_incremental_writer(self):
        image = {"url":"data:image/png;base64,"+"YQ=="*262144}
        payload = {"messages":[{"role":"user","content":["🙂", image]}]}
        raw = json.dumps(dict(payload, enable_thinking=False)).encode()
        self.assertTrue(raw.isascii())
        expected = b.encode(dict(payload,chat_template_kwargs={"enable_thinking":False}))
        with patch.object(b,"encode",side_effect=AssertionError("full string allocated")):
            self.assertEqual(b.translate(b.CHAT, raw),expected)
            with self.assertRaises(ValueError):
                b.translate(b.CHAT, raw.replace(b"\\ud83d\\ude42",b"\\ud83d"))

    def test_exact_tool_subset(self):
        first, second = tool("one", 1), tool("two", False)
        base = dict(BODY, tools=[first, second])
        for path in ROUTES:
            for visible in ([tool("one", True)], [tool("two", 0)], [first, first], [tool("new", 1)]):
                with self.subTest(path=path, visible=visible), self.assertRaises(ValueError):
                    b.translate(path, b.encode(dict(base, chat_template_kwargs={"tools": visible})))
            # The template may reorder keys, reorder the list or select no tools.
            for visible in ([], [second], [second, dict(reversed(list(first.items())))]):
                raw = b.encode(dict(base, chat_template_kwargs={"tools": visible}))
                result = json.loads(b.translate(path, raw))
                self.assertEqual(result["tools"], visible)
                self.assertEqual(result["messages"], BODY["messages"])

    def test_unmodified_request(self):
        for path in ROUTES + RESPONSES:
            field = "messages" if path in ROUTES else "input"
            raw = json.dumps({field: BODY["messages"], "tools": BODY["tools"]},
                             ensure_ascii=False).encode()
            with self.subTest(path=path):
                self.assertIs(b.translate(path, raw), raw)
            for value in (b'NaN', b'-Infinity', b'1e400', b'"\\ud83d"', b'"\xed\xa0\x80"'):
                with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                    b.translate(path, b'{"value":' + value + b'}')
            # Preserve the old transcoding path for UTF-16 and BOM inputs.
            for encoding in ("utf-16", "utf-8-sig"):
                wire = raw.decode().encode(encoding)
                self.assertEqual(json.loads(b.translate(path, wire).decode()), json.loads(raw))
            self.assertEqual(json.loads(b.translate(path, raw, budget=0))["reasoning_budget_tokens"], 0)

    def test_large_vision_rewrite(self):
        image = {"type": "image_url", "image_url": {"url": "data:image/png;base64," + "A" * (1 << 20)}}
        messages = [{"role": "user", "content": [{"type": "text", "text": "☀🙂"}, image]}]
        body = dict(BODY, messages=messages + BODY["messages"])
        raw = b.encode(dict(body, enable_thinking=False))
        expected = b.encode(dict(body, chat_template_kwargs={"enable_thinking": False}))
        with patch.object(b, "encode", side_effect=AssertionError("full JSON string materialized")):
            for path in ROUTES:
                self.assertEqual(b.translate(path, raw), expected)

    def test_malformed_terminal_is_not_forwarded(self):
        for data in (b'{', b'null', b'{"type":"response.failed"}', b'{"type":\n"response.completed"}',
                     b'{"type":"response.failed","type":"response.completed"}'):
            with self.subTest(data=data):
                wire = b'event: response.completed\r\ndata: ' + data + b'\r\n\r\n'
                res = Mock(length=None)
                res.read1.side_effect = [wire[:15], wire[15:], b""]
                delivered = []
                with self.assertRaises(http.client.IncompleteRead):
                    delivered.extend(b.relay_chunks(res, False, True))
                self.assertEqual(delivered, [])

    def test_reject_mismatch_then_forward_tool_image_and_arguments(self):
        base = dict(BODY, tools=[tool("mock-update", 1)])
        with launch() as port:
            invalid = dict(base, chat_template_kwargs={"tools": [tool("mock-update", True)]})
            self.assertEqual(fetch(port, b.CHAT, invalid)[0], 400)
            status, data = fetch(port, b.CHAT, base)
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(data), base)
