"""Independent byte counts, opt-in and fail-closed device transport checks."""
from contextlib import nullcontext
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

import adapter_config
import labcheck88 as check
import prefill82 as lab
from checks import field64


def transcript():
    lines = []
    for family, sizes in (("nano", (707787520, 1424377600, 1497598720)),
                          ("qwen", (1297612800, 2611361280, 2745600000))):
        for n, value, start in zip((61440, 123644, 130000), sizes, (0, *sizes)):
            lines.append(f"CASE family={family} n={n} delta={value-start} rows={value} capture_us=8 restore_us=13")
        lines.append(f"VERIFIED family={family} old=61440 branch=123644 epoch=43 mutations=1")
    lines.append("PASS vram88 gfx1151 wave=32 d2d=1 host_payload=0")
    return ("\r\n".join(lines)+"\r\n").encode()


class Rows(unittest.TestCase):
    def test_artifact(self):
        pin = json.loads((Path(__file__).parent/"engine67.json").read_bytes())
        self.assertEqual((check.SOURCE, check.EXE_SHA), (pin["lab88_source"], pin["vram88_exe_sha256"]))

    def test_no_model_or_gpu_on_check(self):
        root = Path.cwd()
        with patch.dict(os.environ, {"SYSTEMROOT":str(root)}), \
                patch.object(lab, "capacity", side_effect=AssertionError), \
                patch.object(lab.subprocess, "run", return_value=Mock(returncode=0, stdout=b"VRAM88 READY\r\n")) as proc:
            self.assertEqual(lab.execute(root, True, "vram"), {})
            self.assertEqual(proc.call_args.args[0], [root/"vram88.exe", "--check-install"])
        with self.assertRaises(ValueError):
            check.parse(transcript(), host=True)
        with self.assertRaises(ValueError):
            check.parse(b"VRAM88 READY\n")

    def test_explicit_consent(self):
        with patch.object(sys, "argv", ["prefill82.py", "--lab88"]), \
                patch("builtins.input", side_effect=["", "nein", "y", EOFError]), patch.object(lab, "stage") as stage:
            for _ in range(4):
                self.assertEqual(lab.main(), 0)
            stage.assert_not_called()

    def test_incomplete_or_wrong_copy(self):
        data = transcript()
        for bad in (b"", data[:-2], data*2, b"x"*2049, b"\xff"+data[1:],
                    *[data.replace(a,b,1) for a,b in (
                        (b"gfx1151",b"gfx1150"),(b"wave=32",b"wave=64"),(b"nano",b"qwen"),
                        (b"2611361280",b"2611855856"),(b"2745600000",b"2745600001"),
                        (b"delta=7",b"delta=8"),(b"capture_us=8",b"capture_us=0"),
                        (b"restore_us=13",b"restore_us=180000000"),(b"old=61440",b"old=130000"),
                        (b"epoch=43",b"epoch=42"),(b"branch=123644",b"branch=130000"),
                        (b"mutations=1",b"mutations=0"),(b"d2d=1",b"d2d=0"),(b"payload=0",b"payload=1"))]):
            with self.subTest(bad=bad[:65]), self.assertRaises(ValueError):
                check.parse(bad)

    def test_peak_budget(self):
        gib = 1 << 30
        for i in [None, 0, 2, 4, 5]:
            values = [10*gib, 0, 10*gib, 0, 9*gib, 9*gib]
            if i is not None:
                values[i] -= 1
            with patch.object(lab.budget67, "_snapshot", return_value=(values[:4], *values[4:])):
                if i is None:
                    lab.capacity(check.SIZE)
                else:
                    with self.assertRaises(lab.Stop):
                        lab.capacity(check.SIZE)

    def exercise(self, pair=True, ram=8192, commit=8192, dedicated=5300, shared=4095, unhealthy=False):
        watch = Mock(seen_gpu=pair, extrema=[ram,commit,None,None,dedicated,shared])
        watch.unhealthy.side_effect = [False, unhealthy]
        proc = Mock(returncode=0)
        proc.communicate.return_value = (transcript(), None)
        with patch.dict(os.environ, {"SYSTEMROOT":str(Path.cwd())}), \
                patch.object(lab.win_guard, "child", return_value=nullcontext(proc)) as child, \
                patch.object(lab.memory_watch, "monitor", return_value=nullcontext(watch)) as monitor, \
                patch.object(lab, "capacity") as capacity:
            try:
                return lab.execute(Path.cwd(), False, "vram")
            finally:
                capacity.assert_called_once_with(6 << 30)
                self.assertEqual(child.call_args.args[0], [Path.cwd()/"vram88.exe","--run-gfx1151"])
                self.assertTrue(monitor.call_args.kwargs["strict"])
                proc.stdout.close.assert_called_once()
                proc.stdin.close.assert_called_once()

    def test_real_counters_required(self):
        for bad in (dict(pair=False), dict(ram=None), dict(commit=8191), dict(dedicated=0),
                    dict(shared=None), dict(shared=4096), dict(unhealthy=True)):
            with self.subTest(**bad), self.assertRaises(lab.Stop):
                self.exercise(**bad)
        result = self.exercise()
        self.assertTrue(result["row_transport_only"])
        self.assertFalse(result["residency_verified"])
        self.assertTrue(result["dedicated_peak_covers_buffers_mib"])
        self.assertEqual(result["peak_buffer_bytes"], 5491200004)
        sparse = self.exercise(dedicated=1, shared=0)
        self.assertFalse(sparse["dedicated_peak_covers_buffers_mib"])
        self.assertFalse(sparse["residency_verified"])
        with patch(__name__ + ".transcript", return_value=b"unexpected driver warning"), self.assertRaisesRegex(lab.Stop, "vram_transcript"):
            self.exercise()
        self.assertEqual(result["max_shared_mib"], 4095)
        self.assertEqual(len(result["cases"]), 6)
        self.assertEqual(result["linear_captures"]["qwen"],
                         dict(append_capture_bytes=2745600000, three_full_copies_bytes=6654574080,
                              repeated_bytes=3908974080))
        self.assertEqual(result["linear_captures"]["nano"]["repeated_bytes"], 2132165120)
        self.assertEqual(sum(row["delta_bytes"] for row in result["cases"]), 4243198720)

    def test_private_data_not_retained(self):
        lines = ["event=qwen_view82 crlf=1 content=secret", "event=qwen_view82 crlf=1 crlf=1",
                 "event=qwen_dflash82 state_bytes=27856896 heap_bytes=29360128 path=secret",
                 "event=qwen_dflash82 state_bytes=27856896 heap_bytes=27856896",
                 "event=qwen_dflash82 state_bytes=1.0 heap_bytes=1",
                 "event=qwen_dflash82 state_bytes=1 heap_bytes=1 heap_bytes=1",
                 "event=qwen_dflash82 state_bytes=1048576 heap_bytes=1048576",
                 "event=qwen_dflash82 state_bytes=1048577 heap_bytes=2097152"]
        report = field64.summarize(lines)
        self.assertNotIn("secret", json.dumps(report))
        self.assertEqual(report["safety"][0], dict(event="qwen_view82", crlf=1))
        self.assertEqual([x["rounding_bytes"] for x in report["safety"][1:]], [1503232, 0, 1048575])

    def test_row_evidence_is_separate_from_host_registration(self):
        events = ["row_storage mode=shared_pages", "row_storage mode=backing",
                  "row_storage mode=secret", "backing_prepared backing=state_pages committed_bytes=500",
                  "backing_grown committed_bytes=2345678 long_term_pinned_bytes=123456 segments=12"]
        rows = field64.summarize(["schema=component-cache-v1 event="+e+" path=secret" for e in events])["safety"]
        self.assertEqual(rows, [dict(event="row_storage", mode="shared_pages"),
                                dict(event="row_storage", mode="backing"),
                                dict(event="backing_prepared", backing="state_pages", committed_bytes=500),
                                dict(event="backing_grown", committed_bytes=2345678, long_term_pinned_bytes=123456, segments=12)])

    def test_require_both_native_qwen_changes(self):
        for entry in (b"event=qwen_view82 crlf=1", b"event=qwen_dflash82 state_bytes="):
            binary = b"|".join(key for key in adapter_config.STRICT82 if key != entry)
            with self.assertRaisesRegex(ValueError, "Incomplete G82"):
                adapter_config.marker_offsets(binary, 82)
