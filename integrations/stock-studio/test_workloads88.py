import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import test_compare87 as ref
import workloads88 as w


def answer(name):
    msg=w.CASES[name][1]
    result={}
    result.update(model="nano-local",choices=[dict(finish_reason="stop",
                  message=dict(role="assistant",content=msg if isinstance(msg,str) else json.dumps(msg),
                               reasoning_content="not-for-export"))],
                  usage=dict(prompt_tokens=500,completion_tokens=300,total_tokens=800,
                             cached_tokens=12,draft_tokens=210,draft_tokens_accepted=143,
                             gufo=dict(draft_rounds=106,prefill_tokens=488)))
    return result


class Mix(unittest.TestCase):
    def test_real_loopback(self):
        for name in w.CASES:
            with ref.loopback(answer(name)) as (port,seen):
                row=w.measure(name,port,"/api/v1","nano-local")
                self.assertTrue(row["verified"])
                self.assertNotIn("not-for-export",json.dumps(row))
                self.assertEqual(len(seen),1)
                self.assertEqual(seen[0][0],"/api/v1/chat/completions")
                self.assertEqual(json.loads(seen[0][2])["model"],"nano-local")
                self.assertEqual(row["accepted"],143)
                self.assertEqual(row["prefill_tokens"],488)

    def test_quality_and_usage(self):
        for name in w.CASES:
            data=answer(name)
            content=data["choices"][0]["message"]["content"]
            self.assertFalse(w.verify(name,content+"\n0"))
            self.assertFalse(w.verify(name,content.replace("26","27",1) if name=="code" else content[:-3]))
            data["usage"]["cached_tokens"]=100
            with patch.object(w.api,"post",return_value=(data,1000)),self.assertRaises(w.Stop):
                w.measure(name,13305,"/v1","nano-local")
        self.assertFalse(w.verify("json",'{"summen":[],"summen":'+json.dumps(w.COUNTS)+'}'))
        self.assertFalse(w.verify("code",w.CODE+"\nprint(0)"))

    def test_report_and_cut(self):
        for fail in (False,True):
            responses=[(answer(k),2000) for k in w.CASES]
            if fail:
                responses[1]=OSError()
            with tempfile.TemporaryDirectory() as d,patch.object(w.api,"post",side_effect=responses):
                if fail:
                    with self.assertRaises(OSError):
                        w.run(d,1234,"/v1","nano-local")
                else:
                    self.assertEqual(w.run(d,1234,"/v1","nano-local"),0)
                path,=Path(d).glob("*.json")
                raw=path.read_text()
                self.assertNotIn("not-for-export",raw)
                self.assertNotIn("nano-local",raw)
                self.assertNotIn("Kiste",raw)
                r=json.loads(raw)
                self.assertEqual(r["status"],"incomplete" if fail else "verified")
                self.assertEqual(len(r["runs"]),1 if fail else 4)
                self.assertFalse(r["comparable"])
