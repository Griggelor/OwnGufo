"""Cross-check the actual long-test report shapes, then corrupt one field at a time."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from checks import compare79 as diff
import test_probe_long73


def series(g, cases):
    # Remap the synthetic loopback clock to match the long native times.
    runs = []
    sid = str(g)*12
    for i, capacity in enumerate((8192,8192,131072,131072,131072)):
        if i>=3:
            run = deepcopy(cases[i-3])
            run["requests"][0]["client_ms"] = 70000
        else:
            n = 7 if i==0 else 1
            run = dict(chats=n, requests=[{}]*n, requested_context=capacity,context=capacity,
                       plus=not i,readback=True,tool_cleanup=True,
                       comparison=dict(answer_verified=True,target=6001),load=dict(speculative="mtp",sessions=1),
                       temperature=0,reasoning_budget_tokens=0,initial_shared_mib=1,phases={},idle_ms=65000,
                       verdict="pass",reasons=[])
        start = g*1000000+200000*i
        run.update(generation=g,run_info=dict(started_ms=start,ended_ms=start+180000,
                    series_id=sid,id=f"{g*100+i:024x}", unchanged=True, scheme="balanced",scheme_end="balanced",
                    model_stat="b"*64,engine=diff.ENGINE73 if g==73 else "a"*64))
        if g==79:
            run.update(hip_module_status="verified",loaded_hip_sha256=diff.RUNTIME)
        else:
            for k in ("loaded_hip_sha256","hip_module_status","verification_profile"):
                run.pop(k,None)
        runs.append(run)
    return dict(id=sid,model="b"*64,stage="complete",verdict="pass",generation=g,runs=runs)


class HistoricalComparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        controller=test_probe_long73.LongController()
        cls.cases = [controller.simulate(k) for k in ("ok","agent")]

    def setUp(self):
        self.a, self.b = (series(g,self.cases) for g in (73,79))

    def compute(self):
        return diff.compare(self.a,self.b,"a"*64)

    def test_scoped_signed_deltas(self):
        self.b["runs"][4]["requests"][0]["client_ms"] -= 50
        out=self.compute()
        self.assertEqual(out["status"],"exploratory")
        for case, delta in (("text",0),("image",-50)):
            self.assertEqual(out[case]["metrics"]["client_ms"]["g79_minus_g73"],delta)
            self.assertEqual(out[case]["metrics"]["followup_prefix_recomputed"]["g79"],80)
        self.assertFalse(out["token_identity_verified"])

    def test_never_mix_different_work(self):
        for i in (3,4):
            self.b["runs"][i]["long_test"]["fixture_digest"]="0"*64
            out=self.compute()
            self.assertEqual(out["text"],{"status":"different_work"})
            self.assertEqual(out["status"],"exploratory" if i==3 else "no_pair")

    def test_corruption(self):
        for where,key,value in (
                ((), "verdict", "fail"), ((), "model", "a"*64), (("runs",3),"loaded_hip_sha256","f"*64),
                (("runs",4,"long_test"),"readback",False), (("runs",2,"run_info"),"unchanged",False),
                (("runs",3,"run_info"),"engine",diff.ENGINE73), (("runs",4,"run_info"),"scheme_end","unknown"),
                (("runs",1,"run_info"),"started_ms",1), (("runs",3,"requests",0),"cached_tokens",1),
                (("runs",4,"requests",0),"client_ms",20), (("runs",4,"cold_image_sample"),"decode_tps",9999),
                (("runs",4,"requests",0),"prefill_tps",9999), (("runs",4,"requests",0),"vision_encoded",0)):
            with self.subTest(field=key),self.assertRaises(diff.Invalid):
                target=self.b=series(79,self.cases)
                for k in where:
                    target=target[k]
                target[key]=value
                self.compute()

    def test_bounded_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/"report.json"
            for data in ('{"x":1,"x":1}', '{"x":NaN}'," "*(diff.MAX+1)):
                target.write_bytes(data.encode())
                with self.assertRaises(diff.Invalid):
                    diff.read(target)
