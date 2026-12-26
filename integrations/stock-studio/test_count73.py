"""Wire parity and bounded memory for the private Studio count response."""
import hashlib
import unittest
from unittest.mock import patch

import bridge


class StudioCountTests(unittest.TestCase):
    def test_wire_parity(self):
        for count in (1, 2, 6001, 12287, 12288, 12289, 24577, 130000, 262144, 1048576):
            with self.subTest(count=count):
                expected = bridge.encode(dict(tokens=[None]*count, input_tokens=count, studio_count_only=True))
                actual = bridge.StudioCount(count)
                pieces = []
                actual.send(pieces.append)
                self.assertEqual(len(expected), len(actual))
                self.assertEqual(expected, b"".join(pieces))
                self.assertLessEqual(max(map(len, pieces)), 65536)
                if count >= 130000:
                    self.assertIs(pieces[1], pieces[2])

    def test_invalid(self):
        for bad in (-1, 0, False, 1.0, "1", None, 1048577):
            with self.assertRaises(ValueError):
                bridge.StudioCount(bad)

    def test_isolated_and_not_retried(self):
        for reply in (dict(tokens=[1, 2]), dict(input_tokens=42, studio_count_only=True), True):
            self.assertNotIsInstance(reply, bridge.StudioCount)
        with patch.object(bridge,"request_json", return_value=(200,dict(input_tokens=130000))), \
                patch.object(bridge, "note"):
            status, data = bridge.Handler.paired_count(type("H", (), {"server":None})(),
                (hashlib.sha256(b"x").digest(), b"{}", float("inf")), dict(content="x", add_special=True))
        self.assertEqual(status, 200)
        count = 0

        def interrupted(part):
            nonlocal count
            count += 1
            if count == 2:
                raise BrokenPipeError

        with self.assertRaises(BrokenPipeError):
            data.send(interrupted)
        self.assertEqual(count, 2)
