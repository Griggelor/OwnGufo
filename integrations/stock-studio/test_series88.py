from copy import deepcopy
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

import profile88
import series88
from test_profile88 import simulate,series


def fixture(report,exp,idx,ms):
    sid=f"{idx:024x}"
    runs=series(report,exp)
    for i,r in enumerate(runs):
        t=(idx*20+i)*1000
        r["run_info"].update(series_id=sid,id=f"{i+idx*20:024x}",started_ms=t,ended_ms=t+999)
        if r["trial88"]=="group":
            row,=r["requests"]
            row["client_ms"]+=ms
            row["decode_ms"]+=ms
            row["decode_tps"]=round(1000*row["generated_tokens"]/row["decode_ms"],1)
    return dict(order=profile88.plan(exp),experiment=exp,id=sid, generation=88,adapter_revision="G88",
                model="e"*64,engine="1"*64,display_driver="deviceA",verdict="pass",
                weights=dict.fromkeys(("first","second","mtp","projector"),"a"*64),requested_context=8192,
                runs=runs,comparison=profile88.comparison(runs,exp))


class Series(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report=simulate()

    def test_strict_screen(self):
        ctrl=fixture(self.report,"noise",1,0)
        for ms in (-10,0,10):
            trial=fixture(self.report,"group",2,ms)
            result=series88.evaluate(ctrl,trial)
            self.assertEqual(result["repeat_candidate"],ms<0)
            self.assertFalse(result["automatic_promotion"])
        ctrl["runs"][1]["requests"][0]["client_ms"]+=11
        ctrl["comparison"]=profile88.comparison(ctrl["runs"],"noise")
        self.assertFalse(series88.evaluate(ctrl,fixture(self.report,"group",2,-10))["repeat_candidate"])

    def test_expert_activation(self):
        ctrl=fixture(self.report,"noise",1,0)
        trial=fixture(self.report,"group",2,-10)
        for key in ("experts","main","mx","width"):
            damaged = deepcopy(trial)
            del damaged["runs"][1]["native88"]["gpu"][key]
            with self.assertRaises(ValueError):
                series88.evaluate(ctrl,damaged)
        trial["runs"][1]["native88"]["gpu"]["mx"] = {"0.0":{"n":6}}
        with self.assertRaises(ValueError):
            series88.evaluate(ctrl,trial)

    def test_package_binding(self):
        a,b = fixture(self.report,"noise",1,0),fixture(self.report,"group",2,-10)
        b["runs"][7]["package_version"] = "G777"
        with self.assertRaises(ValueError):
            series88.evaluate(a,b)
        for r in b["runs"]:
            r.pop("package_version",None)
            r["native88"].pop("gpu_pairs",None)
        with self.assertRaises(ValueError):
            series88.evaluate(a,b)
        for r in a["runs"]:
            r.pop("package_version",None)
            r["native88"].pop("gpu_pairs",None)
        self.assertTrue(series88.evaluate(a,b)["repeat_candidate"])
        b["package_version"] = "G89"
        with self.assertRaises(ValueError):
            series88.evaluate(a,b)

    def test_tampering(self):
        ctrl=fixture(self.report,"noise",1,0)
        trial=fixture(self.report,"group",2,-10)
        for path,value in [(("weights","mtp"),"e"*64),(("comparison","count"),11),
                (("runs",3,"run_info","started_ms"),1),(("runs",3,"run_info","id"),trial["runs"][4]["run_info"]["id"]),
                (("runs",3,"native87","by_rows"),{}),(("runs",3,"requests",0,"client_ms"),50),
                (("runs",0,"verdict"),"fail"),(("display_driver",),"other")]:
            altered=deepcopy(trial)
            target=altered
            for key in path[:-1]:
                target=target[key]
            target[path[-1]]=value
            with self.subTest(path=path),self.assertRaises(ValueError):
                series88.evaluate(ctrl,altered)

    def test_streaming_weight_identity(self):
        with tempfile.TemporaryDirectory() as d:
            paths=[Path(d)/k for k in ("w-00001-x","w-00002-x","d","p")]
            for p in paths:
                p.write_bytes(b"abc")
            parts=SimpleNamespace(model=paths[0],draft=paths[2],mmproj=paths[3])
            before=series88.content(parts)
            paths[1].write_bytes(b"def")
            after=series88.content(parts)
            self.assertEqual([k for k in before if before[k]!=after[k]],["second"])
            self.assertNotIn(d,str(after))
            paths[2].write_bytes(b"")
            with self.assertRaises(ValueError):
                series88.content(parts)
