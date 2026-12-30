"""Whole-log observations from native G82R3 stderr, including partial logs."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from checks.field64 import summarize

VISION = ("event=qwen_vision82 images=2 patches=8192 padded=8192 scratch_bytes=125906944 "
          "upload_bytes=3145728 prior_upload_bytes=6295552")
ROWS = "event=qwen_rows82 slots=512 row_bytes=72 pairing=1"
VERIFY = ("event=qwen_verify82 sampled=0 rounds=64 proposed=448 selected=320 neural=256 "
          "copied=0 forced=64 kept=384 accepted=256 above_three=64 accepted_above_three=64 "
          "host_prepare_us=6400 host_forward_us=12800 host_finish_us=19200")
FATAL = "event=cache_registration82 result=fatal reason=unregister phase=release hip_status=7 exit=82"
OK = "event=completed path=/v1/chat/completions status=200 outcome=completed finish=stop"


class Field90(unittest.TestCase):
    def test_isolated_cli_and_batch_peaks(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "PRIVATE.log"
            path.write_text((VISION + " name=PRIVATE\n") * 3, encoding="utf-8-sig")
            cli = Path(__file__).resolve().parent / "checks/field64.py"
            run = subprocess.run([sys.executable, "-IB", cli, path], cwd=work,
                                 capture_output=True, check=True, timeout=15)
            self.assertNotIn(b"PRIVATE", run.stdout + run.stderr)
            report = json.loads(run.stdout)
        self.assertEqual(report["native82"], dict(scope="log", vision=dict(
            groups=3, images=6, patches=24576, padded=24576, max_scratch_bytes=125906944,
            max_upload_bytes=3145728, max_prior_upload_bytes=6295552)))
        self.assertEqual(report["chat_run_status"], "unknown")

    def test_tiny_and_large_images(self):
        lines = ["event=qwen_vision82 images=128 patches=512 padded=8192 scratch_bytes=119992320 "
                 "upload_bytes=32768 prior_upload_bytes=397312",
                 "event=qwen_vision82 images=1 patches=65536 padded=65536 scratch_bytes=1006993408 "
                 "upload_bytes=16777216 prior_upload_bytes=16777216"]
        result = summarize(lines)["native82"]["vision"]
        self.assertEqual((result["groups"], result["images"], result["max_upload_bytes"]),
                         (2, 129, 16777216))

    def test_presence_is_not_a_hit(self):
        self.assertNotIn("native82", summarize([OK]))
        lines = [ROWS, "event=qwen_rows82 slots=1 row_bytes=65536 pairing=0"]
        self.assertEqual(summarize(lines)["native82"], dict(scope="log", rows=dict(
            tables=2, paired_tables=1, max_slots=512, max_row_bytes=65536)))
        hits = [f"event=qwen_borrow82 hits={n} row=PRIVATE" for n in (1, 2, 4, 1)]
        self.assertEqual(summarize(hits)["native82"], dict(scope="log", borrow_hits_lower_bound=4))

    def test_disjoint_modes_and_non_neural_suffix(self):
        sampled = ("event=qwen_verify82 sampled=1 rounds=64 proposed=448 selected=128 neural=128 "
                   "copied=64 forced=0 kept=160 accepted=80 above_three=0 accepted_above_three=0 "
                   "host_prepare_us=64 host_forward_us=128 host_finish_us=192")
        report = summarize([VERIFY, OK, sampled, VERIFY])
        self.assertEqual(report["chats"], [{"stopped": True}])
        groups = report["native82"]["verify"]
        self.assertEqual(groups["greedy"], dict(
            slices=2, rounds=128, proposed=896, selected=640, neural=512, copied=0, forced=128,
            kept=768, accepted=512, above_three=128, accepted_above_three=128,
            host_prepare_us=12800, host_forward_us=25600, host_finish_us=38400))
        self.assertEqual(groups["sampled"]["accepted"], 80)
        self.assertEqual(groups["sampled"]["host_prepare_us"], 64)

    def test_registration_outcomes(self):
        lines = [OK, "event=cache_registration82 result=held bytes=65536 address=PRIVATE",
                 "event=cache_registration82 result=same bytes=4096",
                 "event=cache_registration82 result=retained reason=reservation",
                 "event=cache_registration82 result=denied reason=address hip_status=0",
                 "event=cache_registration82 result=denied reason=register hip_status=7"]
        report = summarize(lines)
        self.assertEqual(report["chat_run_status"], "completed")
        self.assertEqual(report["native82"]["registration"], dict(
            held=dict(count=1, max_bytes=65536), same=dict(count=1, max_bytes=4096),
            retained=dict(count=1), denied_address=dict(count=1, last_hip_status=0),
            denied_register=dict(count=1, last_hip_status=7)))
        for phase in ("release", "rollback"):
            r = summarize(lines + [FATAL.replace("release", phase)])
            self.assertEqual(r["chat_run_status"], "failed")
            self.assertEqual(r["native82"]["registration"]["fatal_"+phase],
                             dict(count=1, last_hip_status=7, exit=82))

    def test_no_hidden_fatal_or_mixed_outcome(self):
        for line in (FATAL + " result=held", FATAL + " bytes=4096", "event=other " + FATAL,
                     "event=cache_registration82 result=held bytes=4096 exit=82"):
            report = summarize([OK, line])
            self.assertEqual(report["chat_run_status"], "failed")
            self.assertEqual(report["native82"]["invalid"], {"cache_registration82": 1})
            self.assertNotIn("registration", report["native82"])

    def test_invalid_is_not_evidence(self):
        for line, changes in [
                (ROWS, "slots=3 slots=0 pairing=0 row_bytes=0"),
                (VISION, "images=0 images=1 patches=8191 padded=8256 upload_bytes=5 "
                         "prior_upload_bytes=6291456 scratch_bytes=0"),
                (VERIFY, "sampled=2 rounds=63 proposed=449 selected=255 neural=321 accepted=257 "
                         "kept=385 kept=319 above_three=15 accepted_above_three=63 host_finish_us=-1"),
                ("event=qwen_borrow82 hits=1", "hits=0 hits=3 hits=２ hits=1.0 hits=18446744073709551616"),
                (FATAL, "hip_status=0 exit=0 reason=PRIVATE phase=PRIVATE")]:
            name = line.split()[0].split("=")[1]
            tokens = line.split()
            broken = [line + " " + tokens[1], line + " event=other", " ".join(tokens[:-1]),
                      line.rsplit("=", 1)[0] + "=" + "9"*5000]
            for change in changes.split():
                key = change.split("=")[0]
                broken.append(" ".join(change if x.startswith(key+"=") else x for x in tokens))
            for invalid in broken:
                with self.subTest(line=invalid[:256]):
                    result = summarize([OK, invalid])
                    self.assertEqual(result["native82"], dict(scope="log", invalid={name: 1}))
                    if name == "cache_registration82":
                        self.assertEqual(result["chat_run_status"], "failed")
                    self.assertNotIn("PRIVATE", json.dumps(result))
