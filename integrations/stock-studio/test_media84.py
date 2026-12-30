"""Measure eligibility on URI bytes, then verify both production sends."""
import json
import tempfile
import unittest
from unittest.mock import Mock, patch

import bridge
from checks.field64 import summarize
from lab87.medium import fixture
import transport80 as wire


MIXED = (64, 80, 96, 112, 256, 384, 600)


def body(sizes, total):
    urls = [{"url": "data:image/png;base64,".ljust(n, "A")} for n in sizes]
    raw = bridge.encode(dict(messages=urls, verbose=True, text=""))
    assert total >= len(raw)
    return raw[:-2] + b"x"*(total-len(raw)) + raw[-2:]


def choice(raw):
    info = wire.WireInfo()
    result = wire.read_media(raw, bridge.unique, bridge.finite_number, wire=info)
    return info.skip84, result[1] if info.active else None


class Media84(unittest.TestCase):
    def test_both_sends(self):
        for last in (False, True):
            raw, expected = fixture(sizes=MIXED, last=last)
            self.assertTrue(bridge.translate(bridge.CHAT, raw) == expected)
            notes, conn = [], Mock()
            with patch.object(bridge, "note", notes.append), patch.object(wire.json, "loads", wraps=json.loads) as parse:
                payload = bridge.translate(bridge.CHAT, raw, report=lambda _:None, _wire=True)
                parse.assert_called_once()
                self.assertIsInstance(payload, wire.WireBody)
                self.assertEqual(payload.images, 7)
                self.assertTrue(all(v.obj is raw and v.readonly for v in payload.parts[1::2]))
                for route in (bridge.COUNT, bridge.CHAT):
                    bridge.send_native(conn, "POST", route, payload)
                    method, path, sent, headers = conn.request.call_args.args
                    self.assertIs(sent, payload)
                    self.assertEqual((method, path), ("POST", route))
                    self.assertEqual(headers["Content-Length"], str(len(expected)))
                    self.assertNotIn("Transfer-Encoding", headers)
                    self.assertTrue(b"".join(sent) == expected)
            self.assertFalse(any("skip84" in s or "AQ/+" in s for s in notes))

    def test_exact_boundaries(self):
        sizes = [65536, 196608] + [131072]*9
        n = 2*sum(sizes)
        self.assertEqual(choice(body(sizes, n)), (None, 11))
        for lengths, total in ((sizes, n+1), ([65535, 196609]+sizes[2:], n),
                               ([65536, 196607]+sizes[2:], n-2), ([131071]*11, n-22)):
            self.assertEqual(choice(body(lengths, total)), ("coverage", None))
        for total, active in ((2621439, False), (2621440, True), (4194304, True), (4194305, False)):
            # Use smaller large ranges so the old selection misses half.
            large = total // 2 // 8 - 1
            raw = body([65536]+[large]*8, total)
            self.assertEqual(choice(raw)[1], 9 if active else None)

    def test_legacy_priority(self):
        # Even 26 extra small images cannot displace seven eligible views.
        raw, expected = fixture(sizes=(64,)*26+(260,)*7, total=3600000, history=1)
        for data in (raw, raw.replace(b"AQ/+", b"AA\\n", 1)):
            self.assertEqual(choice(data), (None, 7))
            out = bridge.translate(bridge.CHAT, data, _wire=True)
            self.assertTrue(b"".join(out) == bridge.translate(bridge.CHAT, data))
        self.assertTrue(b"".join(bridge.translate(bridge.CHAT, raw, _wire=True)) == expected)

    def test_declined_and_invalid(self):
        raw, _ = fixture(sizes=MIXED)
        for reason, data in (
            ("missing", raw.replace(b'"url"', b'"src"')),
            ("coverage", fixture(sizes=(127,)*12)[0]),
            ("limit", fixture(sizes=(68,)*33)[0]),
            ("unsafe", raw.replace(b"AQ/+", b"AA\\n", 1)),
            ("unsafe", raw[:-1]+b',"extra":"\\u0000"}'),
            ("placement", raw.replace(b'"messages":', b'"tools":', 1)),
        ):
            self.assertEqual(choice(data), (reason, None))
            notes = []
            with patch.object(bridge, "note", notes.append):
                out = bridge.translate(bridge.CHAT, data, report=lambda _:None, _wire=True)
            self.assertTrue(out == bridge.translate(bridge.CHAT, data))
            self.assertEqual(summarize(notes)["studio84"], {"scope": "log", "media_"+reason: 1})
            self.assertNotIn("AQ/+", str(notes))
        for data in (raw[:-1], raw.replace(b"AQ/+", b"AA\\q", 1), raw[:-1]+b',"messages":[]}'):
            with self.assertRaises(ValueError):
                bridge.translate(bridge.CHAT, data, _wire=True)

    def test_loopback(self):
        from test_bridge import launch, fetch
        raw, expected = fixture(sizes=MIXED)
        with tempfile.TemporaryFile() as logs:
            with launch(capture=logs) as port:
                status, result = fetch(port, bridge.CHAT, json.loads(raw))
                self.assertEqual(status, 200)
                self.assertTrue(json.loads(result) == json.loads(expected))
            logs.seek(0)
            notes = logs.read()
            self.assertNotIn(b"AQ/+", notes)
            for route in (b"count", b"chat"):
                self.assertEqual(notes.count(b"event=media_wire81 route=" + route + b" images=7 "), 1)
