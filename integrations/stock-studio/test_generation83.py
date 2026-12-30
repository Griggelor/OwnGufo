"""Path evidence, mixed sessions, and adjacent engine comparisons."""
from copy import deepcopy
import unittest

import adapter_config
import field70
from checks import compare79, field64
from test_evidence73 import run83
from test_field90 import FATAL, OK


class Generation83(unittest.TestCase):
    def test_strict_markers_are_also_readable_from_the_installed_log(self):
        lines = [m.decode() for m in adapter_config.WAVE83]
        expected = dict(scope="log", lookup_far=True, draft_single=True,
                        draft_batch=True, penalty_compact=True, penalty_full=True)
        self.assertNotIn("native83", field64.summarize([OK]))
        for repeat in (1, 5):
            report = field64.summarize([OK] + repeat * lines + [FATAL])
            self.assertEqual(report["native83"], expected)
            self.assertEqual(report["chat_run_status"], "failed")
        report = field70.evaluate(run83() + lines, measure=True)
        self.assertEqual(report["verdict"], "pass", report["reasons"])
        self.assertEqual(report["native83"], expected)

    def test_untrusted_fields_never_become_evidence(self):
        for marker in adapter_config.WAVE83:
            line = marker.decode()
            for bad in [line+" private=PRIVATE", line+" "+line.split()[-1],
                        "event=other "+line, line+"PRIVATE", line.rsplit(" ", 1)[0]]:
                with self.subTest(bad=bad):
                    report = field64.summarize([bad])
                    self.assertNotIn("PRIVATE", str(report))
                    self.assertEqual(report["native83"], dict(scope="log", invalid=True))

    def test_sampling_and_live_budget_remain_client_choices(self):
        import bridge
        import json
        payload = dict(messages=[dict(role="user", content="synthetic")],
                       temperature=0.6, top_k=20, top_p=0.95, presence_penalty=1.5)
        for budget in (None, 0, 2048):
            received = json.loads(bridge.translate("/v1/chat/completions",
                                                   json.dumps(payload).encode(), budget=budget))
            self.assertEqual(received.get("reasoning_budget_tokens"), budget)
            for key, value in payload.items():
                self.assertEqual(received[key], value)
        self.assertNotIn("reasoning_budget_tokens", json.loads(
            bridge.translate("/v1/chat/completions", json.dumps(payload).encode())))

    def test_adjacent_identity_and_work(self):
        from test_baseline79 import HistoricalComparison as H, series
        H.setUpClass()
        ref, now = (series(g, H.cases, H.short) for g in (82, 83))
        for item in (ref, *ref["runs"]):
            item["adapter_revision"] = "G82R3"
        pin = dict(generation=83, exe_sha256=compare79.ENGINE83, native=True, hip_sha256=compare79.RUNTIME)
        result = compare79.compare(ref, now, pin)
        for key in ("image", "text"):
            self.assertEqual(result[key]["status"], "paired")
            self.assertEqual(result[key]["metrics"]["prefill_ms"]["g83_minus_g82"], 0)
        for bad in (dict(pin, generation=83.0), dict(pin, exe_sha256=compare79.ENGINE82R3),
                    dict(pin, hip_sha256="e"*64), dict(pin, native=False)):
            with self.assertRaises(compare79.Invalid):
                compare79.compare(ref, now, bad)
        mixed = deepcopy(now)
        mixed["runs"][1]["adapter_revision"] = "G82R3"
        with self.assertRaises(compare79.Invalid):
            compare79.compare(ref, mixed, pin)
        now["runs"][3]["cache_budget82"]["budget_bytes"] -= 4096
        now["runs"][3]["cache_budget82"]["capacity_bytes"] -= 4096
        self.assertEqual(compare79.compare(ref, now, pin)["text"]["reason"], "different_budget")


class QwenLaunch83(unittest.TestCase):
    from test_qwen82r1 import Launch
    setUp = Launch.setUp
    qwen = Launch.qwen
    launch = Launch.launch
    verify = Launch.verify

    def test_strict_q4_q8_and_disabled_checkpoints(self):
        import budget67
        from unittest.mock import patch
        for model in (2, 3):
            with self.subTest(model=model), patch.object(budget67, "_estimate", return_value={"gpu_est_bytes":1}), \
                    patch.object(budget67, "_snapshot", return_value=((96<<30,0,94<<30,0),12<<30,32<<30)):
                self.qwen(model)
                capacity = 131072 if model == 2 else 8192
                self.launch(adapter_config.NATIVE83, ["-c",str(capacity),"--strict-vram","--cache-ram=2048"])
                self.verify(capacity, "dflash2", strict=True)
                with self.assertRaisesRegex(ValueError, "131072"):
                    self.launch(adapter_config.NATIVE83, ["-c","262112","--strict-vram"])
                self.assertFalse(self.started)


class Index83(unittest.TestCase):
    def test_large_section_offsets_and_bounded_read(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch

        # No 100 MB allocation. A PE section moves beyond 8 decimal digits.
        keys = adapter_config.STRICT83
        offsets = {key: 100_000_000 + i*256 for i, key in enumerate(keys)}

        class Section:
            def find(self, key):
                return offsets[key]

            def __getitem__(self, part):
                return next(key for key, offset in offsets.items()
                            if (part.start, part.stop) == (offset, offset + len(key)))

        data = Section()
        text = adapter_config.marker_offsets(data, 83)
        self.assertGreater(len(text), 512)
        with TemporaryDirectory() as work, patch.object(adapter_config, "__file__", str(Path(work)/"module.py")):
            pin = "f"*64
            (Path(work)/"native68.sha256").write_text(pin)
            index = Path(work)/"native83.index"
            index.write_text(text)
            self.assertTrue(adapter_config._matches(data, pin, 83, keys))
            index.write_text(text + " "*2048)
            with self.assertRaisesRegex(ValueError, "Invalid G83"):
                adapter_config._matches(data, pin, 83, keys)
