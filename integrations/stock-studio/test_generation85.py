"""G85 diagnostics, native activation and historical pins."""
import json
import unittest

import adapter_config
import field70
import probe70
from checks import field64, compare79
from test_evidence73 import run85, run84


class Marks(unittest.TestCase):
    def test_private_or_duplicate(self):
        compact = "event=nano_minp85 result=compact"
        full = "event=nano_minp85 result=full"
        qwen = "event=qwen_head85 target=bf16 draft=q8_0"
        media = "event=media_detail85 reason=normalized"
        report = field64.summarize([compact, full, qwen, media, compact + " result=SECRET",
                                    media+" extra=SECRET", qwen+" draft=SECRET"])
        self.assertEqual(report["native85"], dict(scope="log", compact=1, full=1, invalid=1))
        self.assertEqual(report["studio85"], dict(scope="log", media_normalized=1,
                                                  qwen_bf16_draft_q8=1, invalid=2))
        self.assertNotIn("SECRET", str(report))
        self.assertIn("mixed_session", field70.evaluate(run84()+[compact], measure=True)["reasons"])
        self.assertIn("nano_minp85", field70.evaluate(run85()+[full+" result=compact"], measure=True)["reasons"])

    def test_profile_requires_proof(self):
        payload = json.loads(probe70.studio_payload())
        opts = adapter_config.request_settings(payload, {})
        lines = ["G85 "+opts if "event=chat_options" in line else line for line in run85()]
        marker = "event=nano_minp85 result=compact"
        def check(data):
            return field70.evaluate(data, measure=True, studio85=True)["reasons"]
        index = next(i for i,s in enumerate(lines) if "event=chat_forward" in s) + 1
        self.assertFalse(check(lines[:index]+[marker]+lines[index:]))
        self.assertIn("studio_sampling_unverified", check(lines+[marker]))
        self.assertIn("studio_sampling_unverified", check([marker]+lines))
        for tail in ([], [marker]*2, ["event=nano_minp85 result=full"]):
            self.assertIn("studio_sampling_unverified", check(lines+tail))
        for bad in (opts+" top_k=0@request", opts.replace("1@request","0@request"),
                    opts.replace("high","medium"), opts+" thinking_budget_tokens=0@request"):
            self.assertIn("studio_options", check([s.replace(opts,bad) for s in lines]+[marker]))
        self.assertIn("comparison_options", field70.evaluate(lines+[marker], measure=True)["reasons"])

    def test_paired(self):
        from test_baseline79 import HistoricalComparison as H, series
        H.setUpClass()
        ref, now = (series(g, H.cases, H.short) for g in (84, 85))
        pin = dict(generation=85, exe_sha256=compare79.ENGINE85, native=True, hip_sha256=compare79.RUNTIME)
        out = compare79.compare(ref, now, pin)
        for key in ("image", "text"):
            self.assertEqual(out[key]["status"], "paired")
            self.assertEqual(out[key]["metrics"]["prefill_ms"]["g85_minus_g84"], 0)
            self.assertIn("reads84", out[key]["filter80"])
        for digest in (compare79.ENGINE84, compare79.ENGINE83, compare79.ENGINE82R3):
            with self.assertRaises(compare79.Invalid):
                compare79.compare(ref, now, dict(pin, exe_sha256=digest))
