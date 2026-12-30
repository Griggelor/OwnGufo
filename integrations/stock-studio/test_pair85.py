"""Count only an exact, current HTTPX request, still using the original body."""
import hashlib
import json
import time
import unittest
from unittest.mock import Mock, patch

import bridge as b
from test_control85 import PROBE


def pair_for(text):
    pair = (hashlib.sha256(text.encode()).digest(), b"original", time.monotonic()+5)
    return b.bind85(pair, b.encode({"prompt": text}))


class Pair(unittest.TestCase):
    def test_exact_and_drift(self):
        for text in ("", "☀🚀<image>\x00\r\n\t\\\"<s>", '"},"add_special":true}', "Grüße" * 130000):
            pair = pair_for(text)
            raw = b.encode(dict(content=text, add_special=True))
            self.assertTrue(b.exact85(pair, raw))
            for bad in (raw[:-1], raw + b' ', raw.replace(b'true}',b'null}'),
                        raw.replace(b'true}', b'true,"add_special":true}'),raw.replace(b'content',b'Content')):
                self.assertFalse(b.exact85(pair, bad))
            self.assertFalse(b.exact85(pair[:3], raw))
            with patch.object(time,"monotonic",return_value=pair[2]):
                self.assertFalse(b.exact85(pair,raw))
                self.assertIsNone(b.Handler.paired_count(None,pair,json.loads(raw)))

    def test_equal_escapes_use_parser(self):
        text = "☀"
        raw = json.dumps(dict(add_special=True, content=text)).encode()
        pair = pair_for(text)
        self.assertFalse(b.exact85(pair,raw))
        with patch.object(b,"note"), patch.object(b,"request_json",return_value=(200,dict(input_tokens=42))) as req:
            h = Mock()
            self.assertEqual(b.Handler.paired_count(h,pair,json.loads(raw))[0], 200)
            req.assert_called_once_with(h.server, b.COUNT, b"original", 180, client=None)

    def test_different_probe_response_or_late_reply_closes(self):
        pair = pair_for("x")
        good = dict(code="invalid_request", type="invalid_request_error",
                    message="'parse_special' is supported only as true")
        for status, error, lag in ((400, good, 0), (400, dict(good, message="other"), -1),
                                   (200, good, -1), (400, dict(good, code="other"), -1)):
            h = b.Handler.__new__(b.Handler)
            h.previous, h.can_pair, h.connection, h.server = pair, lambda: True, Mock(), Mock()
            h.server.probe84 = None
            h.close_connection = True
            with patch.object(b,"request_json",return_value=(status,dict(error=error))), \
                    patch.object(time,"monotonic",side_effect=[pair[2]-1,pair[2]+lag]):
                self.assertEqual(h.control_probe(PROBE,b"probe")[0],status)
                self.assertIsNone(h.server.probe84)
                self.assertTrue(h.close_connection)
                h.connection.settimeout.assert_not_called()
