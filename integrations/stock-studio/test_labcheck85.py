"""Validate the exact lab85 schema, packaging pins and opt-in."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import labcheck85 as check
import prefill82 as lab


def transcript():
    lines=[]
    for pos, rows, n in ((49152, 1, 6091), (129967, 33, 537708), (129536, 64, 1036184)):
        for arm,us in zip("ABCCBA", (16,8,4,5,10,20)):
            lines.append(f"CASE pos={pos} rows={rows} arm={arm} candidates={n} us={us}.000")
    lines.append("PASS held85 mode=gfx1151 rows=98 ids=200704")
    return ("\r\n".join(lines)+"\r\n").encode()


class Held85(unittest.TestCase):
    def test_pin(self):
        pin=json.loads((Path(__file__).parent/"engine67.json").read_bytes())
        self.assertEqual(pin["lab85_source"],check.SOURCE)
        self.assertEqual(pin["held85_exe_sha256"],check.EXE_SHA)

    def test_load_only(self):
        output=b"HELD85 READY\r\n"
        with patch.dict(os.environ, {"SYSTEMROOT":str(Path.cwd())}), \
                patch.object(lab,"capacity",side_effect=AssertionError), \
                patch.object(subprocess,"run",return_value=subprocess.CompletedProcess([],0,output)) as proc:
            self.assertEqual(lab.execute(Path.cwd(),True,"held"),{})
            self.assertEqual(proc.call_args.args[0],[Path.cwd()/"held85.exe","--check-install"])
        with self.assertRaises(ValueError):
            check.parse(output)
        with self.assertRaises(ValueError):
            check.parse(transcript(),host=True)

    def test_cancel(self):
        with patch.object(sys,"argv",["prefill82.py","--lab85"]), \
                patch("builtins.input",return_value="y"), patch.object(lab,"stage") as stage:
            self.assertEqual(lab.main(),0)
            stage.assert_not_called()

    def test_pairs(self):
        data=transcript()
        self.assertEqual(len(check.parse(data)["cases"]),3)
        for case in check.parse(data)["cases"]:
            self.assertEqual(case["change_vs_reuse_pct"],-50)
            self.assertEqual(case["change_vs_baseline_pct"],-75)
            self.assertTrue(case["shorter_in_both_pairs"])
        for slow in (b"4.000", b"5.000", b"16.000", b"20.000"):
            us = b"10.000" if slow[:1] in (b"4", b"5") else b"3.000"
            self.assertFalse(check.parse(data.replace(slow,us))["cases"][0]["shorter_in_both_pairs"])

    def test_reject(self):
        good=transcript()
        for before,after in ((b"gfx1151",b"cpu"),(b"129967",b"130000"),(b"rows=33",b"rows=32"),
                             (b"arm=A",b"arm=B"),(b"arm=C",b"arm=B"),(b"537708",b"537709"),
                             (b"8.000",b"0.000"),(b"4.000",b"180000000.001"),(b"5.000",b"NaN"),
                             (b"1036184",b"1025133"),(b"537708",b"542168"),(b"200704",b"0")):
            self.assertIn(before,good)
            with self.subTest(before=before), self.assertRaises(ValueError):
                check.parse(good.replace(before,after,1))
        for bad in (b"",b"\xff",good+good,good[:-2],b"a"*8193,b"extra\n"+good):
            with self.assertRaises(ValueError):
                check.parse(bad)
