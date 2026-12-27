"""Large Vision histories must remain byte-exact, including fallback and mutation."""
from io import BytesIO
import json
import unittest
from unittest.mock import patch

import bridge
import transport80 as media

URI = "data:image/png;base64," + "ab/C+00=" * 131072


class MediaReuse(unittest.TestCase):
    def test_selected_only_for_the_original_object(self):
        for route in (bridge.CHAT, bridge.COUNT, "/apply-template",
                      "/v1/responses", "/v1/responses/input_tokens"):
            body = {"input" if route.startswith("/v1/responses") else "messages": [
                {"url": URI}, {"image_url": URI}, {"text": "汉🙂Ä"}, {"url": URI + "A"}]}
            raw = bridge.encode(body)
            borrowed = []

            class Observe(BytesIO):
                def write(self, data):
                    if isinstance(data, memoryview) and data.obj is raw:
                        borrowed.append(len(data))
                    return super().write(data)

            with patch.object(media, "BytesIO", Observe):
                out = bridge.translate(route, raw, budget=3)
                self.assertEqual(out, bridge.encode(dict(body, reasoning_budget_tokens=3)))
                self.assertEqual(sum(borrowed), 3 * len(URI) + 1)
                self.assertIs(bridge.translate(route, raw), raw)

    def test_changed_string_cannot_reuse_old_span(self):
        raw = bridge.encode({"url": URI, "image_url": URI, "verbose": True})
        replacement = URI[:-1] + '"\\\n汉🙂'

        def change(payload):
            payload["url"] = replacement

        with patch.object(bridge, "note"):
            out = bridge.translate(bridge.CHAT, raw, report=change)
        self.assertEqual(out, bridge.encode({"url": replacement, "image_url": URI}))

    def test_chunk_edges_and_partial_fallback(self):
        for pos in (262143, 262144, 262145, len(URI) - 1):
            for char in ('"', '\\', '\n', '汉', '🙂', '\x00'):
                body = {"url": URI, "image_url": URI[:pos] + char + URI[pos:]}
                raw = bridge.encode(body)
                self.assertEqual(bridge.translate(bridge.CHAT, raw, budget=7),
                                 bridge.encode(dict(body, reasoning_budget_tokens=7)))
            bad = bridge.encode({"url": URI}).replace(URI.encode(), URI[:pos].encode() + b'\x1f' + URI[pos:].encode())
            with self.assertRaises(ValueError):
                bridge.translate(bridge.CHAT, bad, budget=2)

    def test_zero_markers_do_not_redirect_spans(self):
        for key in ("url", "image_url", "text", "汉"):
            for value in ("\x000", "\x001", "\\u00000"):
                body = {"url": URI, "other": {key: value}, "image_url": URI + "B"}
                raw = json.dumps(body).encode()
                self.assertEqual(bridge.translate(bridge.CHAT, raw, budget=1),
                                 bridge.encode(dict(body, reasoning_budget_tokens=1)))

    def test_failed_validation_never_publishes_partial_spans(self):
        for suffix in ("汉", '"', "\\"):
            raw = bridge.encode({"first": {"url": URI}, "second": {"url": URI + suffix}})
            literals = {}
            self.assertIsNone(media.read_media(raw, bridge.unique, bridge.finite_number,
                                               literals=literals))
            self.assertEqual(literals, {})

    def test_count_and_chat_receive_same_translated_bytes(self):
        # The synthetic backend asserts byte equality before echoing the chat.
        from test_bridge import launch, fetch
        content = [{"type": "text", "text": "汉🙂" + " agent" * 80000},
                   {"type": "image_url", "image_url": {"url": URI}}]
        body = {"messages": [{"role": "user", "content": content}]}
        with launch() as port:
            status, data = fetch(port, bridge.CHAT, dict(body, verbose=True))
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(data) == body)
