"""Long Studio history rewrites preserve identity, order and the full JSON contract."""
import json
import unittest
from unittest.mock import patch

import bridge
from checks.field64 import summarize
import transport80 as wire

URI = "data:image/png;base64,"+"ABC+"*(1<<18)
HISTORY = [{"role":"user","content":"🙂汉 Grüße \r\t \\\""}]*400


class History(unittest.TestCase):
    def rewrite(self, data, route=bridge.CHAT, expected=True, defaults=None):
        raw = bridge.encode(data)
        notes = []
        with patch.object(bridge,"note",side_effect=notes.append), \
                patch.object(wire.json,"loads",wraps=json.loads) as parse:
            body = bridge.translate(route,raw,defaults=defaults,budget=2,report=lambda _:None,_wire=True)
            parse.assert_called_once()
        oracle = bridge.translate(route,raw,defaults=defaults,budget=2)
        if expected:
            self.assertIsInstance(body,wire.WireBody)
            self.assertEqual(len(body),len(oracle))
            for _ in range(2):
                self.assertTrue(b"".join(body)==oracle)
            for view in body.parts[1::2]:
                self.assertTrue(view.readonly and view.obj is raw)
        else:
            self.assertIs(type(body),bytes)
            self.assertTrue(body==oracle)
        self.assertNotIn("ABC+",str(notes))
        return body, notes

    def test_equal_length_and_duplicate_values_different_locations(self):
        for route in (bridge.CHAT,bridge.COUNT,"/apply-template","/v1/responses","/v1/responses/input_tokens"):
            key = "input" if route.startswith("/v1/responses") else "messages"
            items = [{"content":[{"image_url":{"url":URI}}]}]+HISTORY+[
                {"image_url":URI[:-1]+"z","url":URI},{"content":[{"image_url":URI}]}]
            body, notes = self.rewrite({key:items},route)
            self.assertTrue(body.scaffold)
            self.assertEqual(len(body.parts),9)
            self.assertIn("path=scaffold images=4",str(notes))

    def test_collision_and_private_summary(self):
        for default in ("\0", r"\u0000"):
            body, notes = self.rewrite({"messages":HISTORY+[{"url":URI}]},defaults={"label":default})
            self.assertFalse(body.scaffold)
            line = next(s for s in notes if "event=media_history86 " in s)
            invalid = [line+" images=1",line.replace("structural","PRIVATE"),
                       line.replace("images=1","images=33"),line.replace(str(len(URI)),"1")]
            result = summarize([line,*invalid])
            self.assertEqual(result["media_history86"],dict(invalid=4,structural=dict(
                requests=1,images=1,uri_bytes=len(URI))))
            self.assertNotIn("PRIVATE",str(result))

    def test_single_unowned_image_disables_all_borrowing(self):
        for extra in ({"tools":[{"url":URI}]},{"z":{"image_url":URI}},
                      {"input":[{"custom":{"url":URI}}]}):
            self.rewrite(dict(messages=HISTORY+[{"image_url":URI}],**extra),expected=False)

    def test_length_and_mutability_boundaries(self):
        for n in (16383,16384):
            self.rewrite({"input":[{}]*n+[{"url":URI}]},route="/v1/responses",expected=n==16383)
        raw = bridge.encode({"messages":HISTORY+[{"url":URI}]})
        self.assertIs(bridge.translate(bridge.CHAT,raw,_wire=True),raw)
        self.assertIs(type(bridge.translate(bridge.CHAT,bytearray(raw),budget=2,_wire=True)),bytes)

    def test_reject_ambiguous_or_damaged_json(self):
        raw = bridge.encode({"messages":HISTORY+[{"url":URI}]})
        for bad in (raw[:-1]+b',"messages":[]}',raw[:-1]+b',"x":1e999}',
                    raw[:-1]+b',"x":"\\udcff"}',raw.replace(b'ABC+',b'AB\\q',1)):
            with self.assertRaises((ValueError,TypeError)):
                bridge.translate(bridge.CHAT,bad,budget=2,_wire=True)

    def test_changed_tools_stay_outside_borrowed_region(self):
        tool = {"type":"function","function":{"name":"f","strict":True}}
        payload = dict(messages=HISTORY+[{"url":URI}],tools=[tool],chat_template_kwargs={"tools":[]})
        self.rewrite(payload)
        payload["chat_template_kwargs"]["tools"] = [{"type":"function","function":{"name":"g"}}]
        with self.assertRaisesRegex(ValueError,"catalogues"):
            bridge.translate(bridge.CHAT,bridge.encode(payload),budget=2,_wire=True)
