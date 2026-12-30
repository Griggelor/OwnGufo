"""Escaped image URIs must behave like ordinary stdlib JSON on both sends."""
import json
import unittest
from unittest.mock import Mock, patch

import bridge
import transport80 as media

URI = b"data:image/png;base64," + b"AQ/+" * (1 << 18)


def request(uri, root=b"messages", extra=b',"verbose":true'):
    return b'{"' + root + b'":[{"url":"' + uri + b'"}]' + extra + b'}'


def read(raw):
    info = media.WireInfo()
    result = media.read_media(raw, bridge.unique, bridge.finite_number, wire=info)
    return info, result


class Media85(unittest.TestCase):
    def test_slash_wire_replay_and_small_parse(self):
        for root, route in ((b"messages", bridge.CHAT), (b"input", "/v1/responses")):
            for uri in (URI.replace(b"/", br"\/"), URI.replace(b"/", br"\/", 1),
                        URI[:-4] + br"\/w==", URI[:-4] + br"\/\/8="):
                raw = request(uri, root, b',"verbose":true,"text":"\\ud83d\\ude42"')
                with patch.object(media, "read_media", return_value=None):
                    expected = bridge.translate(route, raw, budget=3)
                with patch.object(media.json, "loads", wraps=json.loads) as parse:
                    body = bridge.translate(route, raw, budget=3, _wire=True)
                self.assertIsInstance(body, media.WireBody)
                parse.assert_called_once()
                self.assertLess(len(parse.call_args.args[0]), 512)
                self.assertEqual(body.covered, len(uri.replace(br"\/", b"/")))
                self.assertIs(type(body.parts[1].obj), bytes)
                self.assertTrue(body.parts[1].readonly)
                conn = Mock()
                for path in (bridge.COUNT, route):
                    bridge.send_native(conn, "POST", path, body)
                    _, _, sent, headers = conn.request.call_args.args
                    self.assertIs(sent, body)
                    self.assertEqual(headers["Content-Length"], str(len(expected)))
                    self.assertTrue(b"".join(sent) == expected)
                self.assertEqual(read(raw)[0].detail85, "normalized")

    def test_mixed_ownership_and_unchanged(self):
        escaped = URI.replace(b"/", br"\/")
        raw = request(escaped, extra=b'')
        self.assertIs(bridge.translate(bridge.CHAT, raw, _wire=True), raw)
        raw = raw[:-2] + b',{"image_url":"' + URI + b'"}],"verbose":true}'
        body = bridge.translate(bridge.CHAT, raw, _wire=True)
        self.assertIsInstance(body, media.WireBody)
        self.assertIs(body.parts[3].obj, raw)
        self.assertEqual(body.images, 2)
        expected = json.loads(raw)
        del expected["verbose"]
        self.assertTrue(b"".join(body) == bridge.encode(expected))

    def test_reject_other_escapes_and_invalid_base64(self):
        for tail, reason in ((br"\nAA", "escape"), (br"\\/A", "escape"),
                             (br"\u002F", "escape"), (b"\x1f", "control"),
                             ("ü".encode(), "nonascii"), (b"AA=", "base64"),
                             (b"AA=A", "base64"), (b"AA!A", "base64"),
                             (b"AB==", "base64"), (b"AAB=", "base64")):
            raw = request(URI.replace(b"/", br"\/", 1) + tail)
            info, result = read(raw)
            self.assertIsNone(result)
            self.assertEqual((info.skip84, info.detail85), ("unsafe", reason))
            if reason == "control":
                with self.assertRaises(ValueError):
                    bridge.translate(bridge.CHAT, raw, _wire=True)
            else:
                self.assertTrue(bridge.translate(bridge.CHAT, raw, _wire=True)
                                == bridge.translate(bridge.CHAT, raw))

    def test_structural_validation_and_marker_collision(self):
        uri = URI.replace(b"/", br"\/")
        for suffix in (br',"x":"\q"', b',"messages":[]', b',"v":1e999',
                       br',"\u006dessages":[]', br',"x":"\ud800"'):
            with self.assertRaises(ValueError):
                bridge.translate(bridge.CHAT, request(uri, extra=suffix), _wire=True)
        raw = request(uri, extra=br',"x":"\u00000"')
        self.assertEqual(read(raw)[0].detail85, "marker")
        self.assertTrue(bridge.translate(bridge.CHAT, raw, _wire=True)
                        == bridge.translate(bridge.CHAT, raw))
        self.assertEqual(read(request(uri + br"\q"))[0].detail85, "escape")
        with self.assertRaises(ValueError):
            bridge.translate(bridge.CHAT, request(uri + br"\q"), _wire=True)

    def test_limits_apply_to_normalized_bytes_too(self):
        dense = request(b"data:image/png;base64," + br"\/" * (1 << 20))
        info, result = read(dense)
        self.assertIsNone(result)
        self.assertEqual((info.skip84, info.detail85), ("coverage", "side"))
        small = request(URI[:1024], extra=b',"x":"' + b"x" * (1 << 20) + b'"')
        self.assertEqual(read(small)[0].detail85, "small")
        with patch.object(media, "_SCAN84", return_value=0):
            self.assertEqual(read(request(URI))[0].detail85, "scanner")

    def test_strict_oracle_and_native_rejection(self):
        import base64
        import random
        rng = random.Random(85)
        for size in range(1, 130):
            data = rng.randbytes(size)
            uri = b"data:image/jpeg;base64," + base64.b64encode(data)
            escaped = uri.replace(b"/", br"\/")
            span, error = media._slash85(escaped, 0, len(escaped), media.WireInfo(), len(uri))
            self.assertIsNone(error)
            self.assertEqual(bytes(span), json.loads(b'"' + escaped + b'"').encode())
            self.assertEqual(base64.b64decode(bytes(span).split(b",")[1], validate=True), data)
        raw = request(URI.replace(b"/", br"\/", 1))
        with patch.object(media, "_SCAN84", return_value=0) as scan:
            info, result = read(raw)
            self.assertIsNone(result)
            self.assertEqual(info.detail85, "scanner")
            self.assertEqual(scan.call_count, 2)

    def test_diagnostics_and_placement(self):
        raw = request(URI.replace(b"/", br"\/", 1), root=b"tools")
        info, result = read(raw)
        self.assertEqual((info.skip84, info.detail85), ("placement", "normalized"))
        self.assertFalse(info.active)
        self.assertIsInstance(result[0]["tools"][0]["url"], str)
        self.assertEqual(read(request(URI).replace(b'"url"', br'"a\"url"'))[0].detail85,
                         "key_escape")
        self.assertEqual(read(request(URI, extra=b'')[:-4])[0].detail85, "unterminated")
        self.assertEqual(read(bytearray(request(URI)))[0].detail85, "mutable")
