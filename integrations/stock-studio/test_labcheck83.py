"""Reject partial operator runs, accidental CPU results and mismatched archive identities."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import labcheck83 as check
import prefill82 as lab


def mtp(host=False):
    base = dict(schema="mtp83.v1", ok=True, backend="host", cases=32000, heads=51790,
                single=51790, chained=30040, extra=0, errors_checked=10, fallbacks=3, runs=[])
    if not host:
        base.update(backend="gfx1151", wave=32, gpu_cases=2560, gpu_heads=4150,
                    gpu_single=4150, gpu_chained=2440, gpu_errors_checked=10, gpu_fallbacks=3)
        for group, us in zip("ABBA", (10,8,7,12)):
            chain = group == "B"
            base["runs"].append(dict(policy="chained" if chain else "single", heads=4150,
                                     handoffs=2440 if chain else 4150, us=us,
                                     bytes=444320 if chain else 348600))
    return (json.dumps(base)+"\r\n").encode()


def compact():
    lines = []
    for end, rows, failed in ((65536, 512, 1),(130000, 33, 5)):
        for group, us in zip("ABBA",(8,4,5,10)):
            reads = rows*4 if group=="A" else 0
            lines.append(f"CASE end={end} rows={rows} arm={group} work={failed} read_bytes={reads} us={us}.000")
    lines.append("PASS compact83 mode=gfx1151 rows=545 failed=6 ids=1116160 density=6 invalid=2")
    return ("\r\n".join(lines)+"\r\n").encode()


class Commands(unittest.TestCase):
    def test_pins_match(self):
        root = Path(__file__).parent
        pin = json.loads((root/"engine67.json").read_bytes())
        self.assertEqual(pin["lab83_source"], check.SOURCE)
        for key,digest in check.PINS.items():
            self.assertEqual(pin[key+"83_exe_sha256"], digest)

    def test_launchers_do_not_default_to_gpu(self):
        for kind, output, arg in (("mtp",mtp(True),"--host"),
                                  ("compact",b"COMPACT83 READY\r\n","--check-install")):
            with patch.object(sys, "argv", ["prefill82.py","--lab83",kind]), \
                    patch("builtins.input",return_value="y"), patch.object(lab,"stage") as stage:
                self.assertEqual(lab.main(), 0)
                stage.assert_not_called()
            with patch.dict(os.environ, {"SYSTEMROOT":str(Path.cwd())}), \
                    patch.object(lab,"capacity",side_effect=AssertionError), \
                    patch.object(subprocess,"run",return_value=subprocess.CompletedProcess([],0,output)) as proc:
                self.assertEqual(lab.execute(Path.cwd(),True,kind),{})
                self.assertEqual(proc.call_args.args[0], [Path.cwd()/(kind+"83.exe"),arg])
                with self.assertRaises(ValueError):
                    check.parse(kind,output)

    def test_paired_results(self):
        self.assertEqual(check.parse("mtp", mtp())["change_pct"], -31.818)
        for case in check.parse("compact",compact())["cases"]:
            self.assertEqual(case["change_pct"], -50)
            self.assertTrue(case["shorter_in_both_pairs"])
        self.assertFalse(check.parse("mtp",mtp().replace(b'"us": 8', b'"us": 10'))["shorter_in_both_pairs"])

    def test_reject_drift(self):
        for kind,good,pairs in (
                ("mtp",mtp(),((b"4150",b"4150.0"),(b"2440",b"2441"),(b"444320",b"348600"),
                              (b"single\",",b"chained\","),(b"true",b"1"),(b"true",b'true,"ok":true'),
                              (b'"extra": 0',b'"extra": false'), (b'"us": 10',b'"us": 0'),
                              (b'"us": 8',b'"us": NaN'),(b'32, "',b'64, "'))),
                ("compact",compact(),((b"gfx1151",b"cpu"),(b"work=1",b"work=2"),
                                      (b"arm=A",b"arm=B"),(b"bytes=132",b"bytes=0"),
                                      (b"8.000",b"0.000"),(b"4.000",b"1000000000.000"),
                                      (b"ids=1116160",b"ids=0")))):
            for before, after in pairs:
                self.assertIn(before,good)
                with self.subTest(kind=kind,before=before), self.assertRaises(ValueError):
                    check.parse(kind,good.replace(before,after,1))
            for bad in (good[:-2],good+good,b"x"*8193,b"\xff",b"",b"secret\n"+good):
                with self.assertRaises(ValueError):
                    check.parse(kind,bad)
