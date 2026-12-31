"""Probe the device report, isolated runner and cold cancellation."""
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch, Mock

import labcheck96 as check
import prefill82 as lab
import test_paths90


def sample(**changes):
    obj = dict(marker="OWNGUFO_HEAD96_GFX1151_ABBA_V1", arch="gfx1151", vocab=262144, k=3072,
               rows=3, block=256, rounds=5, warmup=4, checked=786432, mismatches=0, mutation=True,
               a_ms=[1.,2.]*5, b_ms=[.6,2.1]*5)
    obj.update(changes)
    return json.dumps(obj).encode() + b"\r\n"


class Operator(unittest.TestCase):
    def test_artifact(self):
        pin = json.loads(Path(__file__).with_name("engine67.json").read_bytes())
        self.assertEqual((check.SOURCE, check.EXE_SHA), (pin["lab96_source"], pin["head96_exe_sha256"]))

    def test_contract(self):
        op = check.parse(sample())
        self.assertEqual((op["padded_ms"],op["three_ms"],op["shorter_pairs"]), (1.5,1.35,5))
        for bad in (None, sample()[:-1],sample()+sample(),sample()+b"x",sample(arch="gfx1100"),
                    sample(rounds=4),sample(checked=786431),sample(mismatches=1),sample(mutation=False),
                    sample(mutation=1),sample(extra="private"),sample(b_ms=[0]*10),sample(a_ms=[1]*9),
                    sample(a_ms=[float("nan")]*10),sample(a_ms=[float("inf")]*10),
                    sample(a_ms=[True]*10),sample().replace(b"{",b'{"rows":3,',1)):
            with self.assertRaises(ValueError):
                check.parse(bad)

    def test_isolation(self):
        folder = Path.cwd()
        result = Mock(returncode=0, stdout=b"HEAD96 READY\r\n", stderr=b"")
        with patch.dict(os.environ, SYSTEMROOT=str(folder)), patch.object(lab,"capacity",side_effect=AssertionError), \
                patch.object(lab.subprocess,"run",return_value=result) as run:
            self.assertEqual(lab.execute(folder, True, "head"), {})
            self.assertEqual(run.call_args.args[0], [folder/"head96.exe","--check-install"])
            result.stdout = sample()
            with self.assertRaises(ValueError):
                lab.execute(folder, True, "head")
        with patch.object(sys,"argv",["prefill82.py","--lab96"]), patch("builtins.input",return_value="nein"), \
                patch.object(lab,"stage",side_effect=AssertionError):
            self.assertEqual(lab.main(), 0)

    def test_process_limits_and_mismatch(self):
        call = test_paths90.Paths().exercise
        status, report = call(sample(), number=96)
        self.assertEqual((status,report["verdict"]),(0,"pass"))
        self.assertEqual(report["operator"]["scope"],"synthetic_q8_head")
        for kwargs, expected in ((dict(code=1),"operator"),(dict(shared=4096),"memory_stop"),
                                 (dict(seen=False),"memory_unknown"),(dict(ram=8191),"memory_stop"),
                                 (dict(data=sample(mismatches=1)), "head_transcript")):
            status, report = call(number=96, **dict({"data":sample()}, **kwargs))
            self.assertEqual((status,report["verdict"],report["reason"]),(2,"fail",expected))
            self.assertNotIn("operator",report)
