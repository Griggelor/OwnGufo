"""Controller tests using reports from the loopback adapter simulator."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import bench89 as b
from test_profile88 import simulate
from test_gpu89 import mixed
from test_series88 import fixture


class TestBench(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.control = simulate("control")
        cls.full = simulate()
        cls.partial = simulate(mutate=mixed)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for obj,name,value in ((b.p,"ADAPTER",self.root),(b.driver79,"version",lambda:"driver"),
                               (b.pairs72,"model_stat",lambda parts:"e"*64)):
            change = patch.object(obj,name,value)
            change.start()
            self.addCleanup(change.stop)

    def survey(self,second,rc=0,experiment="survey",failure=None):
        def launch(first,digest,ctx,*args,sequence,studio_sample,trial88):
            i = len(sequence["runs"])
            self.assertTrue(studio_sample)
            self.assertEqual(ctx,8192)
            self.assertEqual(trial88,("control","observe")[i])
            r = deepcopy(second if i else self.control)
            r["run_info"] = dict(unchanged=True,engine=digest,model_stat="e"*64,
                 series_id=sequence["id"],id=str(i)*24,started_ms=i*1000,ended_ms=i*1000+999,
                 scheme="custom-"+"b"*24,scheme_end="custom-"+"b"*24)
            if failure and i:
                failure(r)
            sequence["runs"].append(r)
            return rc if i else 0
        with patch.object(b.p,"launch",launch):
            seq,path = b.record(None,None,"1"*64,8192,experiment,None)
            return b.series88.read(path)

    def test_plain_transport_and_dispatch(self):
        import test_probe70 as sim
        import profile88
        original, real = sim.run88, b.p.run
        def trial(mode, remove="", extra="", keep=False):
            def log():
                out = []
                for line in original():
                    if "event=adapter_input" in line:
                        out.append("G88 "+profile88.marker(mode))
                    if extra and line.startswith("event=nano_mtp "):
                        out.append(extra)
                    if remove and remove in line:
                        continue
                    if keep or not line.startswith(("event=nano_cost79 ","event=nano_drafts ")):
                        out.append(line)
                return out
            with patch.object(sim,"run88",log),patch.object(
                    b.p,"run",lambda *a, **k:real(*a, **k,trial88=mode)):
                return sim.Run().simulate(studio=True)
        for mode, msg in (("plain",""),("plain-worth","event=nano_mode88 mtp=worth trace=0")):
            r = trial(mode,extra=msg)
            self.assertEqual(r["verdict"],"pass",r["reasons"])
            self.assertFalse(r["timing88"]["field_trace"])
            self.assertEqual(r["verification_profile"][0]["status"],"absent")
        for options in (dict(keep=True),dict(remove="nano_mtp "),dict(remove="nano_wait "),
                        dict(extra="event=nano_mode88 mtp=worth trace=0")):
            self.assertNotEqual(trial("plain",**options)["verdict"],"pass")
        self.assertNotEqual(trial("plain-worth")["verdict"],"pass")
        self.assertNotEqual(trial("control")["verdict"],"pass")

    def test_survey(self):
        s = self.survey(self.full)
        self.assertEqual(s["verdict"],"pass")
        self.assertEqual(s["order"],["control","observe"])
        self.assertTrue(s["comparison"]["same_work"])
        self.assertFalse(s["comparison"]["comparable"])
        self.assertEqual(s["profiles"]["2"]["sampled_blocks"],6)
        self.assertNotIn("paired_ratios",s)

    def test_outer_accounting(self):
        for row in (self.full, self.partial):
            result = b.costs(row)
            self.assertEqual(sum(r["outputs"] for r in result["outer_by_source"].values()),14)
            self.assertEqual(result["head_us"],5340)
            self.assertEqual(result["trunk_us"],31200)
            self.assertEqual("by_path" in result, row is self.full)
        damaged = deepcopy(self.full)
        damaged["requests"][0]["generated_tokens"] += 1
        with self.assertRaisesRegex(b.p.Stop,"trial89_counts"):
            b.costs(damaged)

    def test_partial_never_ranks(self):
        s = self.survey(self.partial,2)
        self.assertEqual(s["verdict"],"partial")
        self.assertEqual(s["runs"][0]["verdict"],"pass")
        self.assertFalse(s["profiles"]["2"]["complete"])
        self.assertFalse(s["comparison"]["comparable"])
        with self.assertRaisesRegex(b.p.Stop,"trial89_measurement"):
            self.survey(self.partial,2,"overhead")

    def test_integrity(self):
        for mutation in (lambda r:r.update(package_version="G88"),
                         lambda r:r["requests"][0].update(cached_tokens=4),
                         lambda r:r["run_info"].update(unchanged=False),
                         lambda r:r["run_info"].update(id="0"*24),
                         lambda r:r["run_info"].update(scheme_end="unknown"),
                         lambda r:r["run_info"].update(started_ms=997),
                         lambda r:r.update(peak_since_ready_mib=65000)):
            with self.assertRaises(b.p.Stop):
                self.survey(self.partial,2,failure=mutation)
        for path in self.root.glob("*.json"):
            s = b.series88.read(path)
            self.assertEqual(s["verdict"],"fail")
            self.assertNotIn("comparison",s)

    def test_one_process_control(self):
        noise = fixture(self.full,"noise",1,0)
        trial = fixture(self.full,"group",2,-10)
        seq = iter((noise,trial))
        weight = noise["weights"]
        for s in (noise,trial):
            for r in s["runs"]:
                r["run_info"].update(scheme="custom-"+"c"*24,scheme_end="custom-"+"c"*24)
        def record(first,parts,engine,ctx,experiment,weights):
            s = next(seq)
            self.assertIs(weights,weight)
            self.assertEqual(experiment,s["experiment"])
            return s,self.root/"out.json"
        with patch.object(b,"record",record),patch.object(b.series88,"content",return_value=weight) as stream, \
                patch.object(b.p,"first_split",return_value=(None,type("Profile",(),{"name":"gufo-nano"}))), \
                patch.object(b.p,"resolve",return_value=None):
            self.assertEqual(b.execute("model","1"*64,8192,"group",True),0)
            stream.assert_called_once()
            end = b.series88.read(self.root/"out.json")
            self.assertTrue(end["screen89"]["repeat_candidate"])
            self.assertFalse(end["screen89"]["automatic_promotion"])
            self.assertEqual(end["control_id"],noise["id"])

    def test_symmetric_speed_ratios(self):
        def runs(seq):
            return [dict(requests=[dict(client_ms=t,decode_ms=t)]) for t in seq]
        a = b.ratios(runs([20,10,10,40,4,8,15,5]))["decode_ms"]
        z = b.ratios(runs([10,20,40,10,8,4,5,15]))["decode_ms"]
        self.assertEqual(a["a_over_b"],[2,4,2,3])
        self.assertAlmostEqual(a["geometric_mean"]*z["geometric_mean"],1)
        for bad in (0,-1,float("nan"),True):
            with self.assertRaises(ValueError):
                b.ratios(runs([1]*7+[bad]))

    def test_decline_before_model_access(self):
        for args in ([],["--experiment","overhead","--paired"],["--long-context"]):
            with patch("builtins.input",return_value="nein"):
                self.assertEqual(b.main(args),0)
