"""Observed calls, fallbacks and sampling decisions are different quantities."""
import re
import unittest
import json
from unittest.mock import patch

import field70
import probe70
from checks import field64, compare79
from test_evidence73 import run86


def add_evidence(lines):
    out = []
    for line in lines:
        if line.startswith("event=nano_mtp "):
            out.append("event=nano_mtp86 k=32 phase=launch")
        if line.startswith("event=nano_cost79 "):
            f = dict(re.findall(r"(\w+)=(\S+)", line))
            n = int(f["rows"])
            visited = int(f["source"] == "mtp")
            out.append(f"event=nano_verify86 source={f['source']} rows={n} listed={n*visited} "
                       f"overflow=0 reuse={n*visited} compact={visited} full=0 bonus_compact=0 bonus_full=0")
        out.append(line)
    return out


class Evidence(unittest.TestCase):
    def test_coverage(self):
        events = add_evidence(run86())
        def check(lines):
            return field70.evaluate(lines, measure=True)
        r = check(events)
        self.assertEqual(r["verdict"], "pass", r["reasons"])
        self.assertEqual(r["native86"]["total"]["rows"], 26)
        self.assertEqual(r["native86"]["sources"]["mtp"]["reuse"], 8)
        self.assertEqual(r["native86"]["total"]["compact"], 2)
        i = next(i for i,s in enumerate(events) if "nano_verify86 source=mtp" in s)
        for old, new in (("overflow=0", "overflow=1"), ("compact=1", "compact=9"),
                         ("source=mtp", "source=lookup"), ("source=mtp", "source=PRIVATE"),
                         ("rows=4", "rows=5"), ("reuse=4", "reuse=1"), ("full=0", "full=2 full=0"),
                         ("bonus_full=0", "bonus_full=2"), ("compact=1", "compact=-1")):
            result = check(events[:i]+[events[i].replace(old,new,1)]+events[i+1:])
            self.assertNotEqual(result["verdict"], "pass", old)
            self.assertNotIn("PRIVATE", json.dumps(result))
        self.assertIn("verify_coverage86", check(events[:i]+events[i+1:])["reasons"])
        self.assertIn("verify_pair86", check(events[:i+1]+events[i:])["reasons"])
        mixed = [s.replace("G86", "G85") for s in events]
        self.assertIn("mixed_session", check(mixed)["reasons"])

    def test_no_assumption_from_a_dispatch(self):
        m = "event=nano_mtp86 k=32 phase=launch"
        fallback = ("event=nano_verify86 source=mtp rows=4 listed=4 overflow=1 "
                    "reuse=0 compact=1 full=1 bonus_compact=0 bonus_full=0")
        log = field64.summarize([m, fallback])
        self.assertEqual(log["native86"]["launch_top32"], 1)
        self.assertEqual(log["sampling86"], dict(sampled_decisions=2, compact=1, full=1,
            listed_rows=4, overflow_rows=1, reused_argmax_rows=0, avoided_argmax_calls=0))
        for bad in (m, m + " secret=PRIVATE", m.replace("32","2"), fallback + " rows=5"):
            report = field64.summarize([m, fallback, bad])
            self.assertTrue(report["native86"]["invalid"])
            self.assertNotIn("sampling86", report)
            self.assertNotIn("PRIVATE", str(report))
        self.assertNotIn("sampling86", field64.summarize([m]))

    def test_calibration_boundaries(self):
        for prompt, cached, generated in ((128000, 0, 2048), (127999, 0, 2048),
                                           (128000, 1, 150), (128000, 0, 2049)):
            bad = set()
            row = dict(input_tokens=128000, prompt_tokens=prompt, prefill_tokens=128000,
                       generated_tokens=generated, cached_tokens=cached, cache="miss",
                       decode_tps=60, prefill_tps=2400, ttft_ms=54000, duration_ms=70000)
            report = dict(generation=86, chats=1, requests=[row], calibration_requests=5, count_completions=6)
            field70._compare(report, 5, bad, bad, studio_long=True)
            self.assertEqual(not bad, (prompt, cached, generated) == (128000, 0, 2048))
        with patch.object(probe70, "child") as proc, self.assertRaises(probe70.Stop):
            probe70.run([], None, 1, context=131072, studio_sample=True)
        proc.assert_not_called()

    def test_paired(self):
        from test_baseline79 import HistoricalComparison as H, series
        H.setUpClass()
        ref, now = (series(g, H.cases, H.short) for g in (85, 86))
        pin = dict(generation=86, exe_sha256=compare79.ENGINE86, native=True, hip_sha256=compare79.RUNTIME)
        out = compare79.compare(ref, now, pin)
        for key in ("image", "text"):
            self.assertEqual(out[key]["status"], "paired")
            self.assertEqual(out[key]["metrics"]["prefill_ms"]["g86_minus_g85"], 0)
        for digest in (compare79.ENGINE85, compare79.ENGINE84, compare79.ENGINE83):
            with self.assertRaises(compare79.Invalid):
                compare79.compare(ref, now, dict(pin, exe_sha256=digest))


import bridge
import test_g66


class Control(unittest.TestCase):
    setUp = test_g66.Launch.setUp
    launch = test_g66.Launch.launch

    def test_isolation(self):
        for label, field, control, expected in ((probe70.config.NATIVE88, "1", "original", "1"),
                                                (probe70.config.NATIVE88, "0", "original", None),
                                                (probe70.config.NATIVE88, "1", "1", None),
                                                (probe70.config.NATIVE86, "1", "original", "1"),
                                                (probe70.config.NATIVE85, "1", "original", None)):
            with patch.object(bridge, "require67"):
                self.launch(label, env=dict(OWNGUFO_FIELD_TEST=field, OWNGUFO_ARGMAX86="1",
                                            OWNGUFO_CONTROL86=control))
            _, env, _ = self.started[-1]
            self.assertEqual(env.get("OWNGUFO_ARGMAX86"), expected)
            self.assertNotIn("OWNGUFO_CONTROL86", env)
        for option, value in (("OWNGUFO_Q8_CONTROL80","original"), ("OWNGUFO_FILTER_CONTROL80","single"),
                              ("OWNGUFO_HOST_CONTROL81", "original")):
            with patch.object(bridge, "require67"), self.assertRaises(ValueError):
                self.launch(probe70.config.NATIVE88, env={"OWNGUFO_FIELD_TEST":"1",
                            "OWNGUFO_CONTROL86":"original", option:value})
        with patch.object(probe70,"child") as proc:
            for opts in ({}, {"studio_sample":True, "context":131072}, {"studio_sample":True, "plus":True}):
                with self.assertRaises(probe70.Stop):
                    probe70.run([], self.root, 1234, argmax_original=True, **opts)
            proc.assert_not_called()

    def test_four_cold_starts_and_mismatches(self):
        import test_probe70
        from copy import deepcopy
        p = probe70
        ref = test_probe70.Run().simulate(studio=True)
        def simulated(argv, directory, port, **opts):
            r = deepcopy(ref)
            r["argmax_original"] = opts["argmax_original"]
            self.assertEqual(argv[-2:], ["--reasoning","on"])
            if r["argmax_original"]:
                for s in (r["native86"], r["requests"][0]["native86"]):
                    for a in [s["total"], *s["sources"].values()]:
                        a.update(reuse=0, reused_passes=0)
            else:
                r["requests"][0]["decode_ms"] *= .9
                for cell in r["requests"][0]["verify_costs"].values():
                    cell["verify_us"] *= 2
            return r
        tick = iter(range(1000, 1100))
        with patch.object(p,"ADAPTER",self.root), patch.object(p, "run",side_effect=simulated), \
                patch.object(p.config,"engine_home",return_value=self.root), patch.object(p.config,"identity",return_value=(p.config.NATIVE88,"a"*64)), \
                patch.object(p.pairs72,"power",return_value="balanced"), \
                patch.object(p.time, "time_ns",side_effect=lambda: next(tick)*10**6):
            self.assertEqual(p.verify_trial86(self.base[1], "a"*64), 0)
        path, = self.root.glob("Nano-G88-Verifikation-*.json")
        seq = json.loads(path.read_text())
        self.assertEqual(seq["comparison"]["order"], ["original","reuse","reuse","original"])
        self.assertEqual(seq["comparison"]["saved_pct"], [dict(decode_ms=10, verify_us=-100)]*2)
        custom = deepcopy(seq["runs"])
        for run in custom:
            run["run_info"].update(scheme="custom-"+"a"*24, scheme_end="custom-"+"a"*24)
        self.assertEqual(p.compare_winners86(custom,seq)["order"], seq["comparison"]["order"])
        custom[1]["run_info"].update(scheme="custom-"+"b"*24, scheme_end="custom-"+"b"*24)
        with self.assertRaises(p.Stop):
            p.compare_winners86(custom,seq)
        for other in ("custom-invalid", "unknown"):
            for run in custom:
                run["run_info"].update(scheme=other, scheme_end=other)
            with self.assertRaises(p.Stop):
                p.compare_winners86(custom,seq)
        for bad in (lambda r:r["run_info"].update(engine="c"*64),
                    lambda r:r["native86"]["total"].update(reuse=0),
                    lambda r:r.update(argmax_original=True),
                    lambda r:r["requests"][0].update(generated_tokens=40),
                    lambda r:r["run_info"].update(scheme="unknown"),
                    lambda r:r["native86"].update(launch_top32=0),
                    lambda r:r["studio_sample"].update(verified_fields=31),
                    lambda r:r["run_info"].update(id=seq["runs"][0]["run_info"]["id"])):
            runs = deepcopy(seq["runs"])
            bad(runs[1])
            with self.assertRaises(p.Stop):
                p.compare_winners86(runs,seq)
