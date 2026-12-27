"""Differential checks against compact stdlib JSON through the Studio adapter."""
from io import BytesIO
import json
import random
import unittest
from unittest.mock import patch

import bridge
import transport80 as writer


IMAGE = "data:image/png;base64," + "A" * (1 << 20)


class TransportTests(unittest.TestCase):
    def test_exact_bytes_and_validated_routes(self):
        for path in (bridge.CHAT, bridge.COUNT, "/apply-template", "/v1/responses",
                     "/v1/responses/input_tokens"):
            key = "input" if path.startswith("/v1/responses") else "messages"
            body = {key: [{"role": "user", "content": ["Hallo 🙂", {"url": IMAGE}]}]}
            expected = bridge.encode(dict(body, reasoning_budget_tokens=5))
            for escaped in (False, True):
                with self.subTest(path=path, escaped=escaped):
                    raw = json.dumps(body, ensure_ascii=escaped).encode()
                    with patch.object(writer, "_emit", wraps=writer._emit) as emit:
                        self.assertEqual(bridge.translate(path, raw, budget=5), expected)
                        self.assertTrue(emit.called)
                    if not escaped:
                        self.assertIs(bridge.translate(path, raw), raw)

    def test_boundaries_and_arbitrary_string_content(self):
        rng = random.Random(80)
        controls = ''.join(map(chr, range(32))) + '"\\/\x7f\u2028\u2029汉🙂'
        for delta in (-1, 0, 1):
            for chars in (controls, "🙂", "\\", '"', "\x00"):
                text = "a" * (65536 + delta) + chars + "".join(rng.choices(controls, k=100))
                body = {"image": IMAGE + text, text: [text, {}, [], None, True, False,
                        -0.0, 1e-300, -999, 2**65, {"nested": [text]}]}
                self.assertEqual(writer.encode_large(body, b""), bridge.encode(body))

    def test_invalid_values_and_buffer_cleanup(self):
        for invalid in ("\ud800", "\udfff", "a" * 65535 + "\ud800", float("inf"), float("nan")):
            output = BytesIO()
            with patch.object(writer, "BytesIO", return_value=output), self.assertRaises(ValueError):
                writer.encode_large({"image": IMAGE, "tail": invalid}, b"")
            self.assertTrue(output.closed)
        raw = bridge.encode({"image": IMAGE})[:-1]
        for suffix in (b',"image":1}', b',"n":NaN}', b',"n":1e999}', b',"x":"\\udc00"}',
                       b',"continue_final_message":true}', b',"enable_thinking":42}'):
            with self.assertRaises(ValueError):
                bridge.translate(bridge.CHAT, raw + suffix, budget=1)

    def test_structure_limit_and_deep_input(self):
        small = {"image": "data:image/png;base64,AA==", "text": "a" * (1 << 20)}
        deep = {}
        for _ in range(70):
            deep = [deep]
        for body in (small, {"image": IMAGE, "depth": deep},
                     {"image": IMAGE, "array": list(range(1024))},
                     {"image": IMAGE, "object": dict.fromkeys(map(str, range(1024)), "🙂")}):
            raw = bridge.encode(dict(body, verbose=True))
            with patch.object(writer, "_emit", side_effect=AssertionError("unexpected chunked path")):
                self.assertEqual(bridge.translate(bridge.CHAT, raw), bridge.encode(body))
        wire = bridge.encode({"image": IMAGE, "note": "🙂"})[:-1] + b',"data":' + b'['*2000 + b']'*2000 + b'}'
        with self.assertRaises(RecursionError):
            bridge.translate(bridge.CHAT, wire, budget=1)

    def test_activation_threshold(self):
        prefix = "data:image/png;base64,"
        self.assertFalse(writer._eligible([prefix.ljust(262143, "A")]))
        self.assertTrue(writer._eligible([prefix.ljust(262144, "A")]))
        self.assertTrue(writer._eligible([IMAGE] + [None] * 1023))
        self.assertFalse(writer._eligible([IMAGE] + [None] * 1024))
        for size in (1048575, 1048576, 1048577):
            base = bridge.encode(dict(image=prefix, verbose=True))
            raw = base.replace(b"base64,", b"base64," + b"A" * (size - len(base)))
            with patch.object(writer, "encode_large", wraps=writer.encode_large) as selected:
                out = bridge.translate(bridge.CHAT, raw)
                self.assertEqual(selected.called, size >= 1048576)
                self.assertEqual(out, raw.replace(b',"verbose":true', b''))


if __name__ == "__main__":
    unittest.main()


class Telemetry(unittest.TestCase):
    def test_exact_choice_after_validation(self):
        from checks.field64 import summarize
        lines = []
        for mode, extra in (("chunked", {"verbose":True}), ("unchanged", {}),
                            ("fallback", {"verbose":True, "numbers":[0]*1024})):
            raw = bridge.encode(dict(image=IMAGE, private="PRIVATE", **extra))
            with patch.object(bridge,"note",side_effect=lines.append):
                out = bridge.translate(bridge.CHAT,raw,report=lambda _: None)
            self.assertEqual(lines[-1],
                 f"event=media_json80 mode={mode} input_bytes={len(raw)} output_bytes={len(out)}")
            self.assertEqual(json.loads(out)["private"],"PRIVATE")
        self.assertEqual(len(lines),3)
        info = summarize(lines+["event=media_json80 mode=PRIVATE input_bytes=4 output_bytes=1",
                                "event=media_json80 mode=unchanged input_bytes=1048576 output_bytes=2"])
        self.assertEqual(info["media_json80"]["invalid"],2)
        self.assertNotIn("PRIVATE",json.dumps(info))
        for mode in ("chunked","unchanged","fallback"):
            self.assertEqual(info["media_json80"][mode]["requests"],1)
