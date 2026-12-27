"""Validate the exact lab84 schema, packaging pins and opt-in."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import labcheck84 as check
import prefill82 as lab


def transcript():
    lines=[]
    for end,rows,cap,skip,n,failed in ((65536,512,4095,8192,4062721,1),
                                        (130000,33,4095,7680,269775,5),
                                        (130000,464,4518,8192,7687670,0),
                                        (130000,17,4095,7680,285324,0)):
        for arm,us in zip("ABBA",(8,4,5,10)):
            saved=rows*skip if arm=="B" else 0
            lines.append(f"CASE end={end} rows={rows} arm={arm} cap={cap} saved={saved} "
                         f"candidates={n} failed={failed} us={us}.000")
    lines.append("PASS reuse84 mode=gfx1151 rows=1026 failed=6 ids=2088960")
    return ("\r\n".join(lines)+"\r\n").encode()


class Reuse84(unittest.TestCase):
    def test_pin(self):
        pin=json.loads((Path(__file__).parent/"engine67.json").read_bytes())
        self.assertEqual(pin["lab84_source"],check.SOURCE)
        self.assertEqual(pin["reuse84_exe_sha256"],check.EXE_SHA)

    def test_load_only(self):
        output=b"REUSE84 READY\r\n"
        with patch.dict(os.environ, {"SYSTEMROOT":str(Path.cwd())}), \
                patch.object(lab,"capacity",side_effect=AssertionError), \
                patch.object(subprocess,"run",return_value=subprocess.CompletedProcess([],0,output)) as proc:
            self.assertEqual(lab.execute(Path.cwd(),True,"reuse"),{})
            self.assertEqual(proc.call_args.args[0],[Path.cwd()/"reuse84.exe","--check-install"])
        with self.assertRaises(ValueError):
            check.parse(output)
        with self.assertRaises(ValueError):
            check.parse(transcript(),host=True)

    def test_cancel(self):
        with patch.object(sys,"argv",["prefill82.py","--lab84"]), \
                patch("builtins.input",return_value="y"), patch.object(lab,"stage") as stage:
            self.assertEqual(lab.main(),0)
            stage.assert_not_called()

    def test_pairs(self):
        data=transcript()
        self.assertEqual(len(check.parse(data)["cases"]),4)
        for case in check.parse(data)["cases"]:
            self.assertEqual(case["change_pct"],-50)
            self.assertTrue(case["shorter_in_both_pairs"])
        self.assertFalse(check.parse(data.replace(b"4.000",b"8.000"))["cases"][0]["shorter_in_both_pairs"])

    def test_reject(self):
        good=transcript()
        for before,after in ((b"gfx1151",b"cpu"),(b"130000",b"131072"),(b"failed=5",b"failed=0"),
                             (b"arm=A",b"arm=B"),(b"saved=253440",b"saved=270336"),(b"4062721",b"4062722"),
                             (b"8.000",b"0.000"),(b"4.000",b"180000000.001"),(b"5.000",b"NaN"),
                             (b"4518",b"4517"),(b"2088960",b"0")):
            self.assertIn(before,good)
            with self.subTest(before=before), self.assertRaises(ValueError):
                check.parse(good.replace(before,after,1))
        for bad in (b"",b"\xff",good+good,good[:-2],b"a"*8193,b"extra\n"+good):
            with self.assertRaises(ValueError):
                check.parse(bad)
