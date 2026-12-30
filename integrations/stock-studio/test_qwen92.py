"""Simulated Q8 A/B transcripts. The GPU operator is isolated in lab92."""
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch, Mock

import labcheck92 as check
import prefill82 as lab
import test_paths90

CASES = [(2048,12288,1),(2048,11264,4),(2048,9216,8),
         (4096,2048,1),(4096,2048,2),(4096,2048,3)]
LINES = [f"Q92 k={k} rows={n} tokens={t} verified=16 ns 32000 16000 64000 32000 16000 32000 32000 16000"
         for k,n,t in CASES] + ["END qwen92 gfx1151 wave=32 order=ABBABAAB repeats=32"]
GOOD = ("\n".join(LINES)+"\n").encode()


class Qwen92(unittest.TestCase):
    def test_artifact(self):
        pin = json.loads(Path(__file__).with_name("engine67.json").read_bytes())
        self.assertEqual((check.SOURCE, check.EXE_SHA), (pin["lab92_source"], pin["qwen92_exe_sha256"]))

    def test_times_and_order(self):
        op = check.parse(GOOD)
        self.assertEqual(op, check.parse(GOOD.replace(b"\n", b"\r\n")))
        self.assertEqual(len(op["cases"]),6)
        for row in op["cases"]:
            self.assertEqual((row["register_us"], row["shared_us"], row["shared_faster_pairs"]),(1, .5, 3))
        for bad in (GOOD.split(b"\n",1)[1], GOOD[:-1], GOOD+b"\n", GOOD+GOOD, GOOD+b"PRIVATE", None,
                    GOOD.replace(LINES[2].encode(), LINES[1].encode()),
                    *[GOOD.replace(a,b,1) for a,b in (
                        (b"verified=16",b"verified=15"),(b"32000",b"0"),(b"16000",b"-1"),
                        (b"32000",b"1e5"),(b"32000",b"99999999999"),(b" 64000",b""),
                        (b"repeats=32",b"repeats=33"),(b"ABBABAAB",b"ABABABAB"),(b"1151",b"1150"))]):
            with self.assertRaises(ValueError):
                check.parse(bad)

    def test_host_does_not_start_device(self):
        folder = Path.cwd()
        result = Mock(returncode=0, stdout=b"QWEN92 READY\r\n", stderr=b"")
        with patch.dict(os.environ, SYSTEMROOT=str(folder)), patch.object(lab,"capacity",side_effect=AssertionError), \
                patch.object(lab.subprocess,"run",return_value=result) as run:
            self.assertEqual(lab.execute(folder, True, "qwen"), {})
            self.assertEqual(run.call_args.args[0], [folder/"qwen92.exe","--check-install"])
            result.stdout = GOOD
            with self.assertRaises(ValueError):
                lab.execute(folder, True, "qwen")
        with patch.object(sys,"argv",["prefill82.py","--lab92"]), patch("builtins.input",return_value="nein"), \
                patch.object(lab,"stage",side_effect=AssertionError):
            self.assertEqual(lab.main(), 0)

    def test_isolated_limits(self):
        call = test_paths90.Paths().exercise
        status, report = call(GOOD, number=92)
        self.assertEqual((status,report["verdict"]),(0,"pass"))
        self.assertEqual(report["operator"]["scope"],"synthetic_q8")
        for kwargs, expected in ((dict(code=1),"operator"),(dict(shared=4096),"memory_stop"),
                                 (dict(seen=False),"memory_unknown"),(dict(ram=8191),"memory_stop"),
                                 (dict(unhealthy=True),"memory_stop"),(dict(),"qwen_transcript")):
            status, report = call(GOOD if kwargs else GOOD+b"PRIVATE",number=92,**kwargs)
            self.assertEqual((status,report["verdict"],report["reason"]),(2,"fail",expected))
            self.assertNotIn("operator",report)
            self.assertNotIn("PRIVATE",str(report))
