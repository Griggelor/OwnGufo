"""Verify the scanner boundary and distinguish actual use from availability."""
import unittest
from unittest.mock import patch, Mock

import bridge
import transport80 as wire


class Scan84(unittest.TestCase):
    def forward(self, fn, *, bypass=False):
        url = "data:image/png;base64,"+"ABCD"*(1<<18)
        messages = [{"content":[{"image_url":{"url":url}},{"text":"Bild 🙂"}]}]
        raw = bridge.encode(dict(messages=messages,verbose=True))
        events = []
        fallback = wire._span84
        def choose(raw,a,b,w):
            with patch.object(wire,"_SCAN84",None):
                return fallback(raw,a,b,w)
        with patch.object(wire,"_SCAN84",fn), patch.object(bridge,"note",events.append), \
                patch.object(wire,"_span84",choose if bypass else fallback):
            out = bridge.translate(bridge.CHAT,raw,report=lambda _:None,_wire=True)
            self.assertTrue((out if type(out) is bytes else b"".join(out)) == bridge.encode(dict(messages=messages)))
        return [s for s in events if s.startswith("event=media_scan84 ")]

    def test_used(self):
        fn=Mock(return_value=1)
        self.assertEqual(self.forward(fn),["event=media_scan84 path=sse2 images=1 uri_bytes=1048598"])
        self.assertEqual(fn.call_count,1)
        raw,n,a,b=fn.call_args.args
        self.assertEqual((type(raw),n,raw[a:a+22],raw[b]),(bytes,len(raw),b"data:image/png;base64,",34))

    def test_unavailable_and_bypassed(self):
        fn=Mock(return_value=1)
        expected = ["event=media_scan84 path=python images=1 uri_bytes=1048598"]
        self.assertEqual(self.forward(None),expected)
        self.assertEqual(self.forward(fn,bypass=True),expected)
        fn.assert_not_called()

    def test_declined(self):
        fn=Mock(return_value=0)
        self.assertEqual(self.forward(fn),[])
        self.assertEqual(fn.call_count,1)

    def test_only_immutable_wire(self):
        fn=Mock(side_effect=AssertionError)
        with patch.object(wire,"_SCAN84",fn):
            for value, info in ((b"abc",None),(bytearray(b"abc"),wire.WireInfo())):
                self.assertTrue(wire._span84(value,0,3,info))
                self.assertFalse(wire._span84(value+b"\x1f",0,4,info))
        fn.assert_not_called()
