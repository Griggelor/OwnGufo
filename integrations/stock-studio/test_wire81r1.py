"""Production forwarding must avoid duplicating a complete Vision URI on rewrite."""
from io import BytesIO
import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import bridge
import transport80
from test_bridge import launch, fetch

URI = "data:image/png;base64," + "A+/b" * (1 << 18)


class Wire(unittest.TestCase):
    def test_handler_replays_identical_body_without_a_second_image(self):
        body = {"messages": [{"content": [{"image_url": {"url": URI}}, {"text": "汉🙂"}]}]}
        raw = bridge.encode(dict(body, verbose=True))
        expected = bridge.encode(body)
        handler = Mock(command="POST", path=bridge.CHAT, rfile=BytesIO(raw))
        handler.headers.get_all.return_value = [str(len(raw))]
        service = Mock(args=SimpleNamespace(chat_template_kwargs=None, reasoning_budget=None,
                                            ctx_size=131072), sampling={})
        class Response:
            chunked = False
            status = 200
            length = 0
            def getheader(self, key, default=None): return default
            def read(self, *args): return b'{"input_tokens":1234}'
            def read1(self, *args): return b""
        connection = Mock()
        connection.getresponse.return_value = Response()
        sent, notes = [], []
        def send(method, route, payload, headers):
            packets = [payload] if type(payload) is bytes else list(payload)
            self.assertEqual(b"".join(packets), expected)
            self.assertEqual(sum(len(x) for x in packets if isinstance(x, memoryview) and x.obj is raw), len(URI))
            self.assertEqual(headers["Content-Length"], str(len(expected)))
            self.assertNotIn("Transfer-Encoding", headers)
            sent.append((route, payload))
        connection.request.side_effect = send
        with patch.object(bridge, "connect", return_value=connection), patch.object(bridge, "CancelWatch"), \
                patch.object(bridge, "cpu_snapshot", return_value=None), patch.object(bridge, "note", side_effect=notes.append), \
                patch.object(bridge.select, "select", return_value=([], [], [])):
            bridge.Handler.forward(handler, service, None, bridge.CHAT)
        self.assertEqual([x[0] for x in sent], [bridge.COUNT, bridge.CHAT])
        self.assertIs(sent[0][1], sent[1][1])
        self.assertFalse(any("image/png" in line or "A+/b" in line for line in notes))
        self.assertEqual(sum("event=media_wire81 " in line for line in notes), 2)

    def test_exact_payload_and_no_borrow_for_non_message_fields(self):
        for route in (bridge.CHAT, bridge.COUNT, "/apply-template", "/v1/responses", "/v1/responses/input_tokens"):
            root = "input" if route.startswith("/v1/responses") else "messages"
            for ascii_only in (True, False):
                data = {root: [{"text": '🙂汉\r"\\', "url": URI}, {"image_url": URI+"C"}]}
                raw = json.dumps(data, ensure_ascii=ascii_only, indent=1).encode()
                out = bridge.translate(route, raw, budget=0, _wire=True)
                self.assertIsInstance(out, transport80.WireBody)
                self.assertEqual(len(out.parts), 5)
                for _ in range(2):
                    self.assertEqual(b"".join(out), bridge.encode(dict(data, reasoning_budget_tokens=0)))
                if not ascii_only:
                    self.assertIs(bridge.translate(route, raw, _wire=True), raw)
        for data in ({"url": URI}, {"tools": [{"url": URI}], "chat_template_kwargs": {"tools":[{"url":URI}]}},
                     {"messages":[{"url": URI}], "x": [{"url":URI}]},
                     {"messages":[{"url":URI}]+[None]*1024}, {"input":[{"url":URI+"汉"}]},
                     {"input":[{"url":URI+"\n"}]}, {"input":[{"url":URI}], "z":"\0000"}):
            raw = bridge.encode(data)
            self.assertEqual(bridge.translate(bridge.CHAT, raw, budget=0, _wire=True),
                             bridge.translate(bridge.CHAT, raw, budget=0))

    def test_long_history_one_parse_and_strict_tools(self):
        for route, key in ((bridge.CHAT,"messages"), ("/v1/responses","input")):
            function = {"name":"write","strict":True,"parameters":{"type":"object","additionalProperties":False}}
            tool = (dict(type="function",function=function) if key=="messages" else dict(type="function",**function))
            for n in (1,400):
                data = {key:[{"role":"user","content":[{"image_url":URI}]}]+
                        [{"role":"user","content":"history"}]*n, "tools":[tool]}
                raw = bridge.encode(data)
                with patch.object(transport80.json,"loads",wraps=json.loads) as loads:
                    result = bridge.translate(route,raw,budget=2,_wire=True)
                    loads.assert_called_once()
                self.assertIsInstance(result,transport80.WireBody)
                self.assertEqual(result if type(result) is bytes else b"".join(result),bridge.encode(dict(data,reasoning_budget_tokens=2)))

    def test_hostile_boundaries_and_errors(self):
        raw = bridge.encode({"messages":[{"url":URI}]})
        for bad in (raw[:-1], raw[:-1]+b',"extra":1e999}', raw[:-1]+b',"z":"\\udc00"}',
                    raw[:-1]+b',"messages":[]}', raw.replace(b'+/b', b'\xff/b', 1),
                    raw.replace(b'+/b', b'\x00/b', 1), raw.replace(b'+/b', b'\\qb', 1)):
            with self.assertRaises((ValueError,TypeError)):
                bridge.translate(bridge.CHAT, bad, budget=7, _wire=True)
        changed = bytearray(raw)
        out = bridge.translate(bridge.CHAT, changed, budget=1, _wire=True)
        changed[:] = b""
        self.assertEqual(out, bridge.translate(bridge.CHAT, raw, budget=1))
        # A failed transfer must not receive a completion counter or retry.
        conn = Mock()
        conn.request.side_effect = BrokenPipeError
        with patch.object(bridge,"note") as trace, self.assertRaises(BrokenPipeError):
            bridge.send_native(conn, "POST", bridge.CHAT, bridge.translate(bridge.CHAT,raw,budget=2,_wire=True))
        trace.assert_not_called()
        conn.request.assert_called_once()

    def test_incomplete_count_no_chat_and_recovery(self):
        body = {"messages": [{"content": [{"image_url": {"url": URI}}, {"text": "汉🙂"}]}]}
        with launch() as port:
            for seed, code in ((74,502),(9,400),(82,502),(1,200)):
                status, data = fetch(port, bridge.CHAT, dict(body, verbose=True, seed=seed))
                self.assertEqual(status,code)
                if status==200:
                    self.assertEqual(json.loads(data),dict(body,seed=seed))

    def test_summary_privacy_and_duplicate_counters(self):
        from checks.field64 import summarize
        line = "event=media_wire81 route=chat images=1 uri_bytes=1048598 output_bytes=1049000"
        bad = [line+" images=1",line.replace("route=chat","route=PRIVATE"),
               line.replace("images=1","images=5"),line.replace("1049000","1048598")]
        out = summarize([line, line+" secret=PRIVATE", *bad])
        self.assertNotIn("PRIVATE", json.dumps(out))
        self.assertEqual(out["media_wire81"], dict(chat=dict(sends=2, images=2, uri_bytes=2097196,
                                                              output_bytes=2098000), invalid=4))
