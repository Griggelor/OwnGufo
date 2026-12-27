"""Independent command transcript and fail-closed operator checks, no GPU."""
from contextlib import nullcontext
import os
from pathlib import Path
import subprocess
import unittest
from unittest.mock import Mock, patch

import prefill82 as lab


def transcript():
    lines = ["DEVICE arch=gfx1151 wave=32 runtime=10020000 driver=10010000"]
    for end, rows, failed, size in [(65536, 512, 1, 268435456), (130000, 33, 5, 17362816)]:
        lines.append(f"CASE end={end} rows={rows} per_split=4095 scratch_bytes={size}")
        for arm, work, us in [("A",rows,10), ("B",failed,5), ("B",failed,6), ("A",rows,12)]:
            lines.append(f"RECOVERY end={end} rows={rows} arm={arm} work={work} us={us}.000")
    lines.append("PASS lab=82 mode=hip rows=644 overflow=6 fallback=545 ids=1318912 mutations=8 selective=6 candidates=5141836")
    return ("\r\n".join(lines)+"\r\n").encode("ascii")


class Operator(unittest.TestCase):
    def test_windows_environment_copy_and_load_only(self):
        # Windows os.environ folds lookups to uppercase. A normal dict does not.
        system = Path.cwd()
        result = Mock(returncode=0, stdout=b"PREFILL82 READY\r\n")
        with patch.dict(os.environ, {"SYSTEMROOT":str(system), "PATH":"do-not-use"},clear=True), \
                patch.object(lab.subprocess, "run",return_value=result) as process, \
                patch.object(lab,"capacity",side_effect=AssertionError):
            self.assertEqual(lab.execute(system,True),{})
        self.assertEqual(process.call_args.args[0], [system/"prefill82.exe","--check-install"])
        self.assertEqual(process.call_args.kwargs["env"]["PATH"],os.pathsep.join(map(str,[system/"System32",system])))

    def test_pairs(self):
        for end in lab.parse(transcript())["cases"]:
            self.assertEqual(end["selective_change_pct"], -50)
            self.assertTrue(end["shorter_in_both_pairs"])
        mixed = lab.parse(transcript().replace(b"5.000", b"10.000", 1))
        self.assertFalse(mixed["cases"][0]["shorter_in_both_pairs"])
        self.assertTrue(mixed["cases"][1]["shorter_in_both_pairs"])

    def test_reject_incomplete_or_incomparable(self):
        data = transcript()
        for bad in (b"", data[:-2], data*2, b"x"*9000, b"\xff"+data[1:],
                    *[data.replace(a,b,1) for a,b in (
                        (b"gfx1151",b"gfx1150"), (b"wave=32",b"wave=64"), (b"driver=1",b"driver=0"),
                        (b"17362816",b"17362815"), (b"arm=B",b"arm=A"), (b"work=512",b"work=1"),
                        (b"work=5 ",b"work=4 "), (b"10.000",b"NaN"), (b"10.000",b"0.000"),
                        (b"10.000",b"180000000.001"), (b"hip",b"cpu"), (b"644",b"643"),
                        (b"mutations=8",b"mutations=7"), (b"1318912",b"1318911"))]):
            with self.subTest(bad=bad[:65]), self.assertRaises(ValueError):
                lab.parse(bad)

    def test_reserves_both_limits(self):
        gib = 1 << 30
        for i, bad in [(None,None),(0,5*gib-1),(1,1),(2,5*gib-1),(3,1),
                       (4,9*gib-1),(5,9*gib-1),(5,None),(3,False)]:
            values = [5*gib,0,5*gib,0,9*gib,9*gib]
            if i is not None:
                values[i] = bad
            with patch.object(lab.budget67, "_snapshot", return_value=(values[:4], *values[4:])):
                if i is None:
                    lab.capacity()
                else:
                    with self.assertRaises(lab.Stop):
                        lab.capacity()

    def run_lab(self, proc, health, clock=(0,1,2)):
        watch = Mock()
        watch.unhealthy.side_effect = health
        with patch.dict(os.environ, {"SYSTEMROOT":str(Path.cwd())}), \
                patch.object(lab.win_guard, "child", return_value=nullcontext(proc)) as child, \
                patch.object(lab.memory_watch,"monitor",return_value=nullcontext(watch)) as monitor, \
                patch.object(lab, "capacity") as capacity, \
                patch.object(lab.time, "monotonic", side_effect=clock):
            try:
                return lab.execute(Path.cwd(), False)
            finally:
                capacity.assert_called_once()
                child.assert_called_once()
                self.assertEqual(child.call_args.args[0][-1], "--run-gfx1151")
                self.assertTrue(monitor.call_args.kwargs["strict"])
                proc.stdout.close.assert_called_once()
                proc.stdin.close.assert_called_once()

    def test_stop_racing_exit(self):
        from contextlib import contextmanager
        proc = Mock(returncode=0)
        proc.communicate.return_value = (transcript(),None)

        @contextmanager
        def monitor(proc, note, *, strict):
            watch = Mock()
            watch.unhealthy.return_value = False
            yield watch
            note("event=memory_stop phase=load reason=shared action=already_exited")
            watch.unhealthy.return_value = True

        with patch.dict(os.environ, {"SYSTEMROOT":str(Path.cwd())}), \
                patch.object(lab.win_guard,"child",return_value=nullcontext(proc)), \
                patch.object(lab.memory_watch,"monitor",side_effect=monitor), \
                patch.object(lab,"capacity"), self.assertRaisesRegex(lab.Stop,"^memory_stop_shared$"):
            lab.execute(Path.cwd(),False)

    def test_one_process_bounded_and_guarded(self):
        proc = Mock(returncode=0)
        proc.communicate.side_effect = [subprocess.TimeoutExpired("lab",.25),(transcript(),None)]
        result = self.run_lab(proc,[False]*3)
        self.assertEqual(result["ids"], 1318912)
        self.assertFalse(result["gpu_pair_observed"])
        for health, clock, rc, msg in [([True],(0,),0,"memory_stop"),
                ([False,True],(0,1),0,"memory_stop"), ([False],(0,180),0,"timeout"),
                ([False,False],(0,1),1,"operator")]:
            proc = Mock(returncode=rc)
            proc.communicate.return_value = (transcript(), None)
            with self.assertRaisesRegex(lab.Stop,msg):
                self.run_lab(proc,health,clock)
            self.assertLessEqual(proc.communicate.call_count,1)
