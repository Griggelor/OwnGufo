"""Cross-check the actual long-test report shapes, then corrupt one field at a time."""
from copy import deepcopy
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from checks import compare79 as diff
import test_probe_long73
import test_smoke71
import test_compare71
import metrics79


PIN80 = dict(generation=80, exe_sha256="ee612231d5820c9e642ae509024ee3f42cf4af42e4426b93e633680cab0ec2e7",
             native=True, hip_sha256=diff.RUNTIME)
PIN82 = dict(generation=82, exe_sha256=diff.ENGINE82R3, native=True, hip_sha256=diff.RUNTIME)
PIN81 = dict(generation=81, exe_sha256=diff.ENGINE81, native=True, hip_sha256=diff.RUNTIME)


def short_evidence(run):
    # The short stages have no long-context filter calls. Long stages retain
    # their actual controller records, including grouped follow-up counters.
    for scope, n in [(run,len(run["requests"])), *((row,1) for row in run["requests"])]:
        scope["prefill_passes"] = {"narrow": dict(passes=n, rows=n, filtered_rows=0, fallback_rows=0)}
        scope["filter80"] = dict(enabled=1, passes=n, groups=0, submitted=0, checks=0,
                                 saved_checks=0, overflows=0, rejected=0)
        if scope is not run:
            scope["prefill_tokens"] = 1
            scope["cached_tokens"] = 0


def series(g, cases, short=None):
    # Remap the synthetic loopback clock to match the long native times.
    runs = []
    sid = str(g)*12
    for i, capacity in enumerate((8192,8192,131072,131072,131072)):
        if i>=3:
            run = deepcopy(cases[i-3])
            run["requests"][0]["client_ms"] = 70000
        elif short:
            run = deepcopy(short[i])
        else:
            n = 7 if i==0 else 1
            run = dict(chats=n, requests=[{} for _ in range(n)], requested_context=capacity,context=capacity,
                       plus=not i,readback=True,tool_cleanup=True,
                       comparison=dict(answer_verified=True,target=6001),load=dict(speculative="mtp",sessions=1),
                       temperature=0,reasoning_budget_tokens=0,initial_shared_mib=1,phases={},idle_ms=65000,
                       verdict="pass",reasons=[])
        start = g*1000000+200000*i
        run.update(generation=g,run_info=dict(started_ms=start,ended_ms=start+180000,
                    series_id=sid,id=f"{g*100+i:024x}", unchanged=True, scheme="balanced",scheme_end="balanced",
                    model_stat="b"*64,engine={73:diff.ENGINE73,79:diff.ENGINE79,80:PIN80["exe_sha256"],
                    81:PIN81["exe_sha256"],82:PIN82["exe_sha256"],83:diff.ENGINE83,84:diff.ENGINE84,85:diff.ENGINE85,86:diff.ENGINE86,87:diff.ENGINE87,88:"e"*64}[g]))
        if g >= 80:
            run.update(adapter_revision="G80R2" if g == 80 else f"G{g}")
        else:
            run.pop("adapter_revision", None)
            run.pop("q8_dispatch80", None)
        if g < 81:
            for scope in (run, *run["requests"]):
                scope.pop("fast81", None)
                for cell in scope.get("verify_costs", {}).values():
                    for name in ("fast81", *metrics79.HOST81):
                        cell.pop(name, None)
            run.get("cold_image_sample", {}).pop("time_budget81", None)
            run.get("long_test", {}).pop("cold_image_answer_digest", None)
            if "verification_profile" in run:
                run["verification_profile"] = metrics79.summarize(run)
        if g < 80:
            run.pop("filter80", None)
            for row in run["requests"]:
                row.pop("filter80", None)
        elif i < 3 and not short:
            short_evidence(run)
        if g < 84:
            for scope in (run, *run["requests"]):
                for key in ("reads84", "selective84", "retained84"):
                    scope.get("filter80", {}).pop(key, None)
        if g>=79:
            run.update(hip_module_status="verified",loaded_hip_sha256=diff.RUNTIME)
        else:
            for k in ("loaded_hip_sha256","hip_module_status","verification_profile"):
                run.pop(k,None)
        runs.append(run)
    result = dict(id=sid,model="b"*64,stage="complete",verdict="pass",generation=g,runs=runs)
    if g >= 80:
        result["adapter_revision"] = runs[0]["adapter_revision"]
    return result


class HistoricalComparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        controller=test_probe_long73.LongController()
        cls.cases = [controller.simulate(k) for k in ("ok","agent")]
        cls.short = [test_smoke71.Loopback().simulate(),
                     *(test_compare71.Comparison().simulate("ok", ctx) for ctx in (8192, 131072))]

    def setUp(self):
        self.a, self.b = (series(g,self.cases) for g in (73,79))

    def compute(self):
        return diff.compare(self.a,self.b)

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

    def test_generation87_pinned_pair(self):
        old, ref, now = (series(g, self.cases, self.short) for g in (85, 86, 87))
        pin = dict(generation=87, exe_sha256=diff.ENGINE87, native=True, hip_sha256=diff.RUNTIME)
        with patch.object(diff, "read", return_value=pin) as read:
            self.assertEqual(diff.compare(old,ref)["text"]["status"], "paired")
            read.assert_not_called()
            result = diff.compare(ref,now)
            read.assert_not_called()
        for key in ("image", "text"):
            self.assertEqual(result[key]["status"], "paired")
            self.assertEqual(result[key]["metrics"]["prefill_ms"]["g87_minus_g86"], 0)
        for digest in ("e"*64, diff.ENGINE86, diff.ENGINE85, diff.ENGINE82R3):
            with self.assertRaisesRegex(diff.Invalid, "engine_pin"):
                diff.compare(ref, now, dict(pin, exe_sha256=digest))
        for bad in (dict(pin, generation=87.0), dict(pin, generation=86), dict(pin, native=False),
                    dict(pin, hip_sha256="0"*64)):
            with self.assertRaisesRegex(diff.Invalid, "engine_pin"):
                diff.compare(ref, now, bad)
        ref["runs"][1]["run_info"]["engine"] = diff.ENGINE85
        with self.assertRaisesRegex(diff.Invalid, "identity"):
            diff.compare(ref, now, pin)

    def test_generation88_pinned_pair(self):
        old, ref, now = (series(g, self.cases, self.short) for g in (86, 87, 88))
        pin = dict(generation=88, exe_sha256="e"*64, native=True, hip_sha256=diff.RUNTIME)
        with patch.object(diff, "read", return_value=pin) as read:
            self.assertEqual(diff.compare(old,ref)["text"]["status"], "paired")
            read.assert_not_called()
            result = diff.compare(ref,now)
            read.assert_called_once_with(diff.ROOT/"engine67.json")
        for key in ("image", "text"):
            self.assertEqual(result[key]["status"], "paired")
            self.assertEqual(result[key]["metrics"]["prefill_ms"]["g88_minus_g87"], 0)
        for digest in (diff.ENGINE87,diff.ENGINE86, diff.ENGINE85, diff.ENGINE82R3):
            with self.assertRaisesRegex(diff.Invalid, "engine_pin"):
                diff.compare(ref, now, dict(pin, exe_sha256=digest))
        for bad in (dict(pin, generation=88.0), dict(pin, generation=86), dict(pin, native=False),
                    dict(pin, hip_sha256="0"*64)):
            with self.assertRaisesRegex(diff.Invalid, "engine_pin"):
                diff.compare(ref, now, bad)
        ref["runs"][1]["run_info"]["engine"] = diff.ENGINE85
        with self.assertRaisesRegex(diff.Invalid, "identity"):
            diff.compare(ref, now, pin)

    def test_generation80_pair(self):
        c = series(80, self.cases)
        c["runs"][3]["requests"][0]["client_ms"] += 12
        c["runs"][3]["requests"][0]["filter80"]["private"] = "omit"
        result = diff.compare(self.b, c, PIN80)
        self.assertEqual(result["text"]["metrics"]["client_ms"]["g80_minus_g79"], 12)
        self.assertEqual(result["image"]["filter80"]["saved_checks"], 992)
        self.assertEqual(result["image"]["filter80"]["groups"], 1008)
        self.assertNotIn("private", result["text"]["filter80"])

    def test_distinct_answers_never_count_as_paired(self):
        c = series(80, self.cases)
        for i in range(3):
            bad = deepcopy(c)
            bad["runs"][3]["long_test"]["answer_digests"][i] = "0"*64
            out = diff.compare(self.b, bad, PIN80)
            self.assertEqual(out["text"], {"status": "different_answers"})
        del c["runs"][3]["long_test"]["answer_digests"]
        with self.assertRaisesRegex(diff.Invalid, "answers"):
            diff.compare(self.b,c,PIN80)
        for old in (self.a, self.b):
            del old["runs"][3]["long_test"]["answer_digests"]
        self.assertIsNone(self.compute()["text"]["answer_digests_equal"])

    def test_current_pair(self):
        c, d = (series(g, self.cases, self.short) for g in (80, 81))
        with patch.object(diff, "read", return_value=PIN81) as read:
            self.assertEqual(diff.compare(self.b,c)["status"], "exploratory")
            read.assert_not_called()
            result = diff.compare(c,d)
            read.assert_called_once_with(diff.ROOT/"engine67.json")
        self.assertTrue(result["text"]["answer_digests_equal"])
        self.assertIsNone(result["image"]["answer_digests_equal"])
        self.assertFalse(result["token_identity_verified"])
        self.assertEqual(result["image"]["host81"]["mode"], 1)
        self.assertEqual(result["text"]["metrics"]["client_ms"]["g81_minus_g80"], 0)
        self.assertEqual(result["image"]["filter80"]["saved_checks"], 992)
        for old,new in ((self.a,d), (self.b,d), (d,c), (d,d)):
            with self.assertRaisesRegex(diff.Invalid,"generation_pair"):
                diff.compare(old,new,PIN81)
        for wrong in (PIN80, dict(PIN81, exe_sha256=PIN80["exe_sha256"]),
                      dict(PIN81, hip_sha256="0"*64), dict(PIN81, generation=81.0),
                      dict(PIN81, native=False), dict(PIN81, exe_sha256="b"*64)):
            with self.assertRaises(diff.Invalid):
                diff.compare(c,d,wrong)

    def test_g81_recheck_execution_and_environment(self):
        c, d = (series(g, self.cases, self.short) for g in (80, 81))
        for index, change in (
                (0, lambda r:r.update(fast81=0)),
                (0, lambda r:r.update(q8_dispatch80={"split":0})),
                (0, lambda r:r["requests"][0].update(finish="cancelled")),
                (1, lambda r:r.update(hip_runtime_verified=False)),
                (1, lambda r:r.update(capacity_check=False)),
                (1, lambda r:r.update(adapter_revision="G80R2")),
                (2, lambda r:r.pop("fast81")),
                (2, lambda r:r.update(fast81=True)),
                (2, lambda r:r["requests"][0].update(prefill_tokens=5999)),
                (3, lambda r:r["run_info"].update(ended_ms=r["run_info"]["started_ms"]+60000)),
                (3, lambda r:r["requests"][0].update(draft_accepted=0)),
                (3, lambda r:r["requests"][2].pop("verify_costs")),
                (3, lambda r:r["verification_profile"][0].update(status="partial")),
                (4, lambda r:r["q8_dispatch80"].update(split=0)),
                (4, lambda r:r["cold_image_sample"].update(verified_rounds={})),
                (4, lambda r:r["long_test"].update(vision_answer=False)),
                (4, lambda r:r["long_test"].pop("cold_image_answer_digest")),
                (4, lambda r:next(iter(r["requests"][0]["verify_costs"].values())).update(fast81=0))):
            altered = deepcopy(d)
            change(altered["runs"][index])
            with self.subTest(stage=index, mutation=change), self.assertRaises(diff.Invalid):
                diff.compare(c,altered,PIN81)

    def test_archived_revisions_are_distinct(self):
        c, d = (series(g, self.cases, self.short) for g in (80, 81))
        for rev in (None, "G80R1", "G80R2"):
            for obj in (c, *c["runs"]):
                if rev is None:
                    obj.pop("adapter_revision", None)
                else:
                    obj["adapter_revision"] = rev
            self.assertEqual(diff.compare(c, d, PIN81)["text"]["status"], "paired")
        c["runs"][1]["adapter_revision"] = "G80R1"
        with self.assertRaisesRegex(diff.Invalid, "generation_or_arm"):
            diff.compare(c, d, PIN81)

    def test_missing_or_unrelated_q8_first_submission(self):
        for first in ({"f16_add":1, "f32_write":1}, {"f32_add":1},
                      {"f16_add":0, "f32_write":1, "f16_write":1}):
            c = series(80, self.cases)
            c["runs"][4]["q8_dispatch80"]["first"] = first
            with self.assertRaisesRegex(diff.Invalid, "q8_dispatch"):
                diff.compare(self.b, c, PIN80)

    def test_missing_optional_cold_diagnostics(self):
        c = series(80, self.cases)
        row = c["runs"][4]["requests"][0]
        for key in ("cache_miss_reason", "common_prefix_tokens", "nearest_checkpoint_tokens"):
            del row[key]
        self.assertEqual(diff.compare(self.b,c,PIN80)["image"]["status"],"paired")
        row["common_prefix_tokens"] = 0
        with self.assertRaisesRegex(diff.Invalid, "cache"):
            diff.compare(self.b,c,PIN80)

    def test_generation80_identity(self):
        c = series(80, self.cases)
        for left,right in ((self.a,c), (c,self.b), (self.b,self.b)):
            with self.assertRaisesRegex(diff.Invalid,"generation_pair"):
                diff.compare(left,right,PIN80)
        for key,value in (("generation",79),("exe_sha256",diff.ENGINE79),("native",False),
                          ("hip_sha256","e"*64),("exe_sha256","b"*64)):
            with self.subTest(key=key),self.assertRaises(diff.Invalid):
                diff.compare(self.b,c,{**PIN80,key:value})
        self.b["runs"][1]["run_info"]["engine"]="e"*64
        with self.assertRaisesRegex(diff.Invalid,"identity"):
            diff.compare(self.b,c,PIN80)

    def test_no_single_or_missing_group_evidence(self):
        for i, index, key, value in (
                (0,None,"enabled",0), (1,0,"enabled",True), (2,0,"enabled",0),
                (3,1,"enabled",0), (3,0,"checks",0), (3,0,"checks",False),
                (4,0,"passes",1), (4,None,"overflows",1), (4,2,"rejected",1),
                (4,0,"saved_checks",None), (4,None,"overflows",99)):
            c=series(80,self.cases)
            run=c["runs"][i]
            scope=run if index is None else run["requests"][index]
            with self.subTest(i=i,index=index,key=key),self.assertRaises(diff.Invalid):
                if value is None:
                    scope["filter80"].pop(key)
                else:
                    scope["filter80"][key]=value
                diff.compare(self.b,c,PIN80)
        c=series(80,self.cases)
        run=c["runs"][4]
        for scope in (run,run["requests"][0]):
            f=scope["filter80"]
            f.update(checks=f["submitted"],saved_checks=0)
        with self.assertRaisesRegex(diff.Invalid,"filter80_counts|filter80_no_grouping"):
            diff.compare(self.b,c,PIN80)

    def test_no_pass_has_no_filter_record(self):
        c = series(80,self.cases)
        run = c["runs"][0]
        run["requests"][1] = dict(prefill_tokens=0)
        run["filter80"]["passes"] -= 1
        for key in ("rows","passes"):
            run["prefill_passes"]["narrow"][key] -= 1
        self.assertEqual(diff.compare(self.b,c,PIN80)["image"]["status"],"paired")
        run["requests"][1]["filter80"] = dict(run["requests"][0]["filter80"])
        with self.assertRaisesRegex(diff.Invalid,"filter80_empty"):
            diff.compare(self.b,c,PIN80)

    def test_cli_historical_pair_does_not_depend_on_current_engine(self):
        with tempfile.TemporaryDirectory() as tmp:
            a,b = Path(tmp)/"a.json",Path(tmp)/"b.json"
            a.write_text(json.dumps(self.a))
            b.write_text(json.dumps(self.b))
            c=Path(tmp)/"c.json"
            c.write_text(json.dumps(series(80,self.cases)))
            for left,right,code,status in ((a,b,0,"exploratory"),(b,c,0,"exploratory"),(b,a,1,"no_pair")):
                run = subprocess.run([sys.executable,"-B",diff.__file__,left,right], cwd=tmp,
                                     capture_output=True,text=True,timeout=10)
                self.assertEqual(run.returncode,code,run.stderr)
                self.assertEqual(json.loads(run.stdout)["status"],status)

    def test_bounded_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/"report.json"
            for data in ('{"x":1,"x":1}', '{"x":NaN}'," "*(diff.MAX+1)):
                target.write_bytes(data.encode())
                with self.assertRaises(diff.Invalid):
                    diff.read(target)
