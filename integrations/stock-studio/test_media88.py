"""Repeated image candidates never alter the bytes consumed by the engine."""
import json
import unittest
from unittest.mock import patch

import bridge
import media88
from checks.field64 import summarize

URL = "data:image/png;base64,AAAABBBB"
A = dict(type="image_url",image_url={"url":URL})
B = dict(type="image_url",image_url={"url":URL.replace("AAAB","AAAC")})
T = dict(type="text",text=URL)


def body(*parts):
    return {"messages":[{"role":"user","content":list(parts)}]}


def counts(payload):
    log=media88.survey(payload)
    return summarize(iter(["G88 "+log]))["image88"]


class Repeats(unittest.TestCase):
    def test_exact_uri_only_no_carry(self):
        for parts, n, r, a in (
            ([A,A],2,1,1), ([A,B],2,0,0), ([B,A,A],3,1,1),
            ([A,T,A],2,1,0), ([A,B,A],3,1,0), ([A],1,0,0),
            ([A,{"type":"image_url","image_url":"https://example.invalid"},A],2,1,0)):
            v=counts(body(*parts))
            self.assertEqual((v["images"],v["repeats"],v["adjacent"]),(n,r,a))
            self.assertEqual(v["repeat_bytes"],len(URL)*r)
            self.assertNotIn(URL,json.dumps(v))
        self.assertIsNone(media88.survey(body(T)))
        v=counts(dict(messages=body(A)["messages"]*2))
        self.assertEqual((v["repeats"],v["adjacent"]),(1,0))
        v=counts(body(*([A]*65)))
        self.assertEqual((v["images"],v["capped"]),(64,1))

    def test_wire_and_ordinary_json(self):
        for length in (4,1<<20):
            part=dict(type="image_url",image_url={"url":URL+"a"*length})
            raw=json.dumps(body(part,part,T,part)).encode()
            def data(x):
                return b"".join(x.parts) if hasattr(x,"parts") else x
            with patch.object(bridge,"note") as report:
                a=data(bridge.translate(bridge.CHAT,raw,budget=2,_wire=True))
                report.assert_not_called()
                b=data(bridge.translate(bridge.CHAT,raw,budget=2,_wire=True,survey88=True))
                self.assertEqual(a,b)
                v=summarize([c.args[0] for c in report.call_args_list])["image88"]
                self.assertEqual((v["images"],v["repeats"],v["adjacent"]),(3,2,1))
                report.reset_mock()
                bridge.translate(bridge.COUNT,raw,_wire=True,survey88=True)
                report.assert_not_called()

    def test_invalid_markers(self):
        good=media88.survey(body(A,A))
        for bad in (good+" leak=1",good.replace("repeats=1","repeats=3"),
                    good.replace("adjacent=1","adjacent=9"),good+" "+good):
            self.assertEqual(summarize([bad])["image88"],dict(scope="log", invalid=True))
