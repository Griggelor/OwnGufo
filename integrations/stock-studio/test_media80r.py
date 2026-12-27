"""Real translation entry point, byte comparisons and hostile document boundaries."""
import json
import random
import unittest
from unittest.mock import patch

import bridge
import transport80 as media

URI = "data:image/jpeg;base64," + "ab/C+00=" * 131072
ROUTES = (bridge.CHAT, bridge.COUNT, "/apply-template", "/v1/responses", "/v1/responses/input_tokens")


class ReadMedia(unittest.TestCase):
    def test_exact_document_and_raw_fast_path(self):
        for route in ROUTES:
            for escaped in (False, True):
                chat = {"messages": [{"content": [{"image_url": {"url": URI}},
                         {"image_url": URI+"AA"}, {"text": "汉🙂Ä/\r\n"}]}], "other": 1.25}
                raw = json.dumps(chat, ensure_ascii=escaped, indent=1).encode()
                notes = []
                observed = []
                with patch.object(bridge, "note", side_effect=notes.append):
                    out = bridge.translate(route, raw, budget=7, report=observed.append)
                expected = dict(chat, reasoning_budget_tokens=7)
                self.assertEqual(out, bridge.encode(expected))
                if not route.startswith("/v1/responses"):
                    self.assertEqual(observed, [expected])
                self.assertIn("event=media_read80", notes[0])
                self.assertIn("images=2 ", notes[0])
                self.assertNotIn("jpeg", " ".join(notes))
                self.assertNotIn("ab/C", " ".join(notes))
                if not escaped:
                    self.assertIs(bridge.translate(route, raw), raw)

    def test_representation_and_fallback(self):
        for i, uri in enumerate((URI + "汉", URI + '"', URI + "\n", URI+"\\", URI+"é", URI)):
            raw = bridge.encode(dict(url=uri, verbose=True, note="\x000" if i==5 else "ok"))
            notes = []
            with patch.object(bridge, "note", side_effect=notes.append):
                out = bridge.translate(bridge.CHAT, raw, report=lambda _:None)
            self.assertFalse(any("event=media_read80" in n for n in notes))
            self.assertEqual(out, bridge.encode(dict(url=uri, note="\x000" if i==5 else "ok")))
        # No placeholders may leak even when a URI is a key or tool argument.
        for value in ({"url": URI, URI: 0}, {"nested": ["\\u00000", "\x000"], "image_url": URI},
                      {"url": URI, "other": URI}, {"url": URI, "tools": [{"url": URI}],
                       "chat_template_kwargs": {"tools":[{"url": URI}]}}):
            raw = bridge.encode(value)
            with patch.object(media,"read_media",return_value=None):
                expected = bridge.translate(bridge.CHAT,raw,budget=2)
            self.assertEqual(bridge.translate(bridge.CHAT,raw,budget=2),expected)

    def test_json_boundaries_and_errors(self):
        raw = bridge.encode(dict(url=URI))
        for bad in (raw[:-1], raw[:-1]+b',"\\u0075rl":0}', raw[:-1]+b',"x":NaN}',
                    raw[:-1]+b',"x":1e999}',raw[:-1]+b',"x":"\\udc00"}',
                    raw.replace(b'"url"',b'\\"url"'),raw[:-2]+b'\xff"}',
                    raw[:-2]+b'\\u1"}',raw[:-2]+b'\\q"}',
                    raw[:-1]+b',"k":"\\u00000","k":null}', raw.replace(b'"url"',b'url')):
            with self.assertRaises((ValueError,TypeError)):
                bridge.translate(bridge.CHAT,bad,budget=3)
        for ctrl in range(32):
            with self.assertRaises(ValueError):
                bridge.translate(bridge.CHAT,raw[:-2]+bytes([ctrl])+raw[-2:])

    def test_identical_replacements_and_placement(self):
        rng = random.Random(801)
        for i in range(16):
            raw = json.dumps([{"url": URI},{"image_url":URI},{"url":URI+"c"}],
                             separators=(",", ":" + rng.choice((" ", "\t", "\n","")))).encode()
            raw = b'{"a":[{"outside":"\\u1234"},'+raw+b'],"x":1.0e2,"verbose":false}'
            expected = json.loads(raw)
            del expected["verbose"]
            self.assertEqual(bridge.translate(bridge.CHAT, raw),bridge.encode(expected))

    def test_selection_bounds(self):
        for n in (262143,262144):
            uri = "data:image/png;base64,".ljust(n,"A")
            raw = bridge.encode({"url": uri,"image_url":URI})
            result = media.read_media(raw,bridge.unique,bridge.finite_number)
            self.assertEqual(result[0],json.loads(raw))
            self.assertEqual(result[1],1+int(n==262144))
        image = {"url":"data:image/png;base64,".ljust(262144,"a")}
        for n in (32,33):
            raw = bridge.encode({"x":[image]*n})
            result = media.read_media(raw,bridge.unique,bridge.finite_number)
            self.assertEqual(result is None,n==33)
        self.assertIsNone(media.read_media(bridge.encode(dict(url=URI, x="a"*(1<<20))),bridge.unique,bridge.finite_number))

    def test_escaped_quote_in_longer_key(self):
        for suffix in ("image_url", "url"):
            for prefix in ("", "pre", "\\"):
                for adjacent in ({}, {"url": URI}):
                    body = {**adjacent, "meta": {prefix + '"' + suffix: URI}}
                    raw = bridge.encode(body)
                    self.assertIs(bridge.translate(bridge.CHAT, raw), raw)
                    self.assertEqual(bridge.translate(bridge.CHAT, raw, budget=3),
                                     bridge.encode(dict(body, reasoning_budget_tokens=3)))

    def test_aggregate_read_log(self):
        from checks.field64 import summarize
        lines = []
        raw = bridge.encode(dict(url=URI, image_url=URI, text="PRIVAT"))
        with patch.object(bridge, "note", side_effect=lines.append):
            bridge.translate(bridge.CHAT, raw, report=lambda _:None)
        good = next(l for l in lines if l.startswith("event=media_read80 "))
        bad = [good + " images=2", good.replace("images=2", "images=1.5"),
               good.replace("images=2", "images=0"), good.replace("images=2", "images=33"),
               good.replace("images=2", "images=30"),
               good.replace(str(2*len(URI)), str(len(raw))),
               good.replace(str(2*len(URI)), "400000"),
               good.replace(str(len(raw)), "134217729"),
               "event=media_read80 images=1 input_bytes=134217728 uri_bytes=1000000"]
        log = summarize(lines + [good + " comment=PRIVAT"] + bad)
        self.assertEqual(log["media_read80"], dict(requests=2, images=4, uri_bytes=4*len(URI),
                                                  input_bytes=2*len(raw), invalid=len(bad)))
        self.assertNotIn("PRIVAT", json.dumps(log))
