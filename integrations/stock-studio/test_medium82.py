"""Public and internal media translation must agree, including invalid input."""
import json
import tempfile
import unittest
from unittest.mock import Mock, patch

import bridge
from checks.field64 import summarize
from lab87.medium import fixture
import transport80 as wire


class Medium82(unittest.TestCase):
    def test_equal_body_and_both_sends(self):
        for sizes in ((144, 176, 196, 228, 432, 468, 536), (220,)*7):
            for last in (False, True):
                with self.subTest(sizes=sizes, last=last):
                    raw, expected = fixture(sizes=sizes, last=last)
                    self.assertEqual((len(raw), len(expected)), (3036383, 3036313))
                    self.assertTrue(bridge.translate(bridge.CHAT, raw) == expected)
                    conn, notes = Mock(), []
                    with patch.object(bridge, "note", notes.append), patch.object(wire.json, "loads", wraps=json.loads) as parse:
                        body = bridge.translate(bridge.CHAT, raw, report=lambda _:None, _wire=True)
                        parse.assert_called_once()
                        self.assertIsInstance(body, wire.WireBody)
                        self.assertEqual(body.images, 7)
                        self.assertEqual(len(body.parts), 15)
                        self.assertTrue(all(v.obj is raw and v.readonly for v in body.parts[1::2]))
                        for route in (bridge.COUNT, bridge.CHAT):
                            bridge.send_native(conn, "POST", route, body)
                            _, path, sent, headers = conn.request.call_args.args
                            self.assertIs(sent, body)
                            self.assertEqual(path, route)
                            self.assertEqual(headers["Content-Length"], str(len(expected)))
                            self.assertNotIn("Transfer-Encoding", headers)
                            self.assertTrue(b"".join(sent) == expected)
                    summary = summarize(notes)
                    self.assertEqual(summary["media_history86"]["structural"]["images"], 7)
                    self.assertEqual(summary["media_read80"]["uri_bytes"], body.covered)
                    self.assertEqual(summary["media_wire81"]["count"]["sends"], 1)
                    self.assertEqual(summary["media_wire81"]["chat"]["sends"], 1)
                    self.assertNotIn("AQ/+", str(notes))
                    self.assertFalse(any("invalid" in item for item in summary.values() if isinstance(item, dict)))

    def test_real_bridge_count_then_chat_with_synthetic_backend(self):
        from test_bridge import launch, fetch
        raw, expected = fixture(sizes=(220,)*7)
        with tempfile.TemporaryFile() as logs:
            with launch(capture=logs) as port:
                status, result = fetch(port, bridge.CHAT, json.loads(raw))
                self.assertEqual(status, 200)
                self.assertTrue(json.loads(result) == json.loads(expected))
            logs.seek(0)
            notes = logs.read()
            self.assertNotIn(b"AQ/+", notes)
            self.assertIn(b"event=media_json80 mode=segments input_bytes=3036383 output_bytes=3036313", notes)
            for route in (b"count", b"chat"):
                self.assertEqual(notes.count(b"event=media_wire81 route=" + route + b" images=7 "), 1)

    def test_wire_only_and_body_limits(self):
        for n, active in ((1 << 20, False), ((5 << 19)-1, False), (5 << 19, True),
                          (4 << 20, True), ((4 << 20)+1, False)):
            with self.subTest(n=n):
                sizes = (128,)*4 if n == 1 << 20 else (224,)*(10 if n >= 4 << 20 else 7)
                raw, expected = fixture(sizes=sizes, total=n, history=1)
                self.assertIsNone(wire.read_media(raw, bridge.unique, bridge.finite_number))
                result = bridge.translate(bridge.CHAT, raw, _wire=True)
                self.assertEqual(isinstance(result, wire.WireBody), active)
                self.assertTrue((b"".join(result) if active else result) == expected)
        raw, expected = fixture(sizes=(220,)*7)
        self.assertTrue(bridge.translate(bridge.CHAT, bytearray(raw), _wire=True) == expected)
        with self.assertRaises(bridge.VisionDisabled):
            bridge.translate(bridge.CHAT, raw, _wire=True, vision=False)
        self.assertIsNot(bridge.translate(bridge.CHAT, raw, _wire=True), raw)
        self.assertIs(bridge.translate(bridge.CHAT, expected, _wire=True), expected)

    def test_coverage_and_uri_boundaries(self):
        for size in (131071, 131072):
            url = "data:image/png;base64,".ljust(size, "A")
            raw = bridge.encode(dict(messages=[{"url":url}]*11, text="x"*1300000, verbose=True))
            result = bridge.translate(bridge.CHAT, raw, _wire=True)
            self.assertEqual(isinstance(result, wire.WireBody), size == 131072)
        base = raw
        for extra in (0, 1):
            # Exactly half of a body, then one byte more outside the URIs.
            covered = 11 * 131072
            raw = base.replace(b"x"*1300000, b"x"*(1300000+2*covered+extra-len(base)))
            result = bridge.translate(bridge.CHAT, raw, _wire=True)
            self.assertEqual(isinstance(result, wire.WireBody), extra == 0)

    def test_validation_controls_and_tools(self):
        raw, _ = fixture(sizes=(220,)*7)
        for bad in (raw[:-1]+b',"messages":[]}', raw[:-1]+b',"z":1e999}',
                    raw[:-1]+b',"z":"\\udc00"}', raw.replace(b"AQAA", b"AA\\q", 1),
                    raw.replace(b"AQAA", b"AA\x00A", 1), raw[:-2],
                    raw[:-1]+b',"tools":[],"chat_template_kwargs":{"tools":[{"type":"function"}]}}'):
            with self.assertRaises((ValueError, TypeError)) as before:
                bridge.translate(bridge.CHAT, bad)
            with self.assertRaises(type(before.exception)):
                bridge.translate(bridge.CHAT, bad, _wire=True)
        for fallback in (raw[:-1]+b',"z":"\\u0000"}', raw.replace(b"AQAA", b"AA\\n", 1),
                         raw.replace(b'"messages":', b'"tools":', 1)):
            self.assertTrue(bridge.translate(bridge.CHAT, fallback, _wire=True) == bridge.translate(bridge.CHAT, fallback))

    def test_impossible_diagnostic_ranges(self):
        lines = [f"event=media_read80 images={images} uri_bytes={covered} input_bytes={n}"
                 for images, covered, n in ((11, 1441791, 2700000), (7, 1500000, 3036383),
                                            (7, 1519000, 2400000), (17, 2228224, 4194305))]
        self.assertEqual(summarize(lines)["media_read80"], {"invalid":4})
