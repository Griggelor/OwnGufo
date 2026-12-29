"""Validate the exact lab86 schema, packaging pins and opt-in."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import labcheck86 as check
import prefill82 as lab


def transcript():
    lines=[]
    for i,(full,miss) in enumerate(((1031,1000),(8064,4096),(12255,8256),(12255,215596))):
        for arm,us in zip("ABCCBA", (16,8,4,5,10,20)):
            draft = miss if i==3 or arm=="ABC"[i] else full
            lines.append(f"CASE p={i} arm={arm} full={full} draft={draft} us={us}.000")
    lines.append("PASS short86 mode=gfx1151 vocab=262144 dim=3072 reference_ids=24576")
    return ("\r\n".join(lines)+"\r\n").encode()


class Short86(unittest.TestCase):
    def test_pin(self):
        pin=json.loads((Path(__file__).parent/"engine67.json").read_bytes())
        self.assertEqual(pin["lab86_source"],check.SOURCE)
        self.assertEqual(pin["short86_exe_sha256"],check.EXE_SHA)

    def test_load_only(self):
        output=b"SHORT86 READY\r\n"
        with patch.dict(os.environ, {"SYSTEMROOT":str(Path.cwd())}), \
                patch.object(lab,"capacity",side_effect=AssertionError), \
                patch.object(subprocess,"run",return_value=subprocess.CompletedProcess([],0,output)) as proc:
            self.assertEqual(lab.execute(Path.cwd(),True,"short"),{})
            self.assertEqual(proc.call_args.args[0],[Path.cwd()/"short86.exe","--check-install"])
        with self.assertRaises(ValueError):
            check.parse(output)
        with self.assertRaises(ValueError):
            check.parse(transcript(),host=True)

    def test_cancel(self):
        with patch.object(sys,"argv",["prefill82.py","--lab86"]), \
                patch("builtins.input",return_value="y"), patch.object(lab,"stage") as stage:
            self.assertEqual(lab.main(),0)
            stage.assert_not_called()

    def test_pairs(self):
        data=transcript()
        self.assertEqual(len(check.parse(data)["cases"]),4)
        for case in check.parse(data)["cases"]:
            self.assertEqual(case["skew_vs_interleaved_pct"],-50)
            self.assertEqual(case["skew_vs_ordered_pct"],-75)
            self.assertTrue(case["skew_shorter_in_both_pairs"])
        for slow in (b"4.000", b"5.000", b"16.000", b"20.000"):
            us = b"10.000" if slow[:1] in (b"4", b"5") else b"3.000"
            self.assertFalse(check.parse(data.replace(slow,us))["cases"][0]["skew_shorter_in_both_pairs"])

    def test_reject(self):
        good=transcript()
        for before,after in ((b"gfx1151",b"cpu"),(b"p=1",b"p=2"),(b"full=1031",b"full=1000"),
                             (b"arm=A",b"arm=B"),(b"arm=C",b"arm=B"),(b"draft=1000",b"draft=1031"),
                             (b"8.000",b"0.000"),(b"4.000",b"180000000.001"),(b"5.000",b"NaN"),
                             (b"215596",b"12255"),(b"24576",b"73728"),(b"3072",b"0")):
            self.assertIn(before,good)
            with self.subTest(before=before), self.assertRaises(ValueError):
                check.parse(good.replace(before,after,1))
        for bad in (b"",b"\xff",good+good,good[:-2],b"a"*8193,b"extra\n"+good):
            with self.assertRaises(ValueError):
                check.parse(bad)


    def test_capacity_boundary(self):
        guard = lab.budget67
        ram = guard.HOST_RESERVE + (1 << 30)
        limit = guard.GPU_RESERVE + (1536 << 20)
        for size in (limit-1,limit):
            with patch.object(guard,"_snapshot",return_value=((size,0,limit,0),ram,ram)), \
                    patch.dict(os.environ, {"SYSTEMROOT":str(Path.cwd())}), \
                    patch.object(lab.win_guard,"child",side_effect=RuntimeError("child")) as child:
                lab.capacity()
                if size<limit:
                    with self.assertRaisesRegex(lab.Stop,"gpu_low"):
                        lab.execute(Path.cwd(),False,"short")
                    child.assert_not_called()
                else:
                    with self.assertRaisesRegex(RuntimeError,"child"):
                        lab.execute(Path.cwd(),False,"short")
                    child.assert_called_once()
