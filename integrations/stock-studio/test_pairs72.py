"""Offline comparisons and crash markers. No inference or device access."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import compare71
import field70
import pairs72 as pairs
from test_evidence73 import run80, run81


def make(index, fixture=run81):
    ctx = pairs.CAPS[index % 2]
    ms = 100000 * (index+1)
    info = dict(id=format(index, "024x"), engine="a"*64, model_stat="b"*64, unchanged=True,
                scheme="balanced", scheme_end="balanced", started_ms=ms, ended_ms=ms+70000)
    task = dict(answer_verified=True, fixture=1, target=6001, rows=220, tags=5, counts=[310,2900,5996,6001],
                max_tokens=320, fixture_digest=hashlib.sha256(compare71.payload(compare71.records()[:220],5)).hexdigest())
    report = field70.evaluate(fixture())
    report.update(context=ctx, requested_context=ctx, plus=False, run_info=info, comparison=task,
                  temperature=0, reasoning_budget_tokens=0, calibration_requests=4, count_completions=5)
    report["load"]["context_tokens"] = ctx
    rate = (50, 60)[index % 2] + index//2
    report["requests"][0].update(step="compare_6001", generated_tokens=120, client_ms=5800,
        input_tokens=6001, prompt_tokens=6001, prefill_tokens=6001, prefill_ms=3000.5,
        ttft_ms=3100, duration_ms=5600, decode_ms=round(120000/rate, 3), cache_restore_bytes=0, prefill_tps=2000, decode_tps=rate)
    return report


class Offline(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def save(self, index, report, generation=81):
        kind = ("6001", "131k")[index%2]
        path = self.root / f"Nano-G{generation}-{kind}-20261227-0000{index:02d}-123456abcdef.json"
        path.write_text(json.dumps(report), encoding="utf-8")
        return path

    def test_archive_and_host_control_cannot_extend_a_new_pair(self):
        sid = "1" * 24
        a, b = make(0), make(1)
        for run in (a, b):
            run["run_info"]["series_id"] = sid
        self.save(0, a)
        self.save(1, b)
        self.assertEqual(pairs.analyze(self.root, generation=81)["generation"], 81)
        for bad in (0, True, 1.0, "1", None, 2):
            wrong = dict(b, fast81=bad)
            self.save(1, wrong)
            self.assertEqual(pairs.analyze(self.root, generation=81)["pairs"], 0)
            self.assertEqual(pairs.current_pair(a, wrong, sid)["pairs"], 0)
        old = []
        for i, current in enumerate((a, b)):
            archived = make(i, run80)
            archived["run_info"]["series_id"] = sid
            old.append(archived)
            path = self.save(i, archived)
            path.rename(path.with_name(path.name.replace("G81-", "G80-")))
        self.assertEqual(pairs.analyze(self.root, generation=81)["files"], 0)
        self.assertEqual(pairs.analyze(self.root, generation=80)["pairs"], 1)
        self.assertEqual(pairs.current_pair(*old, sid)["pairs"], 0)
        for wrong in (old[1], dict(old[1], generation=81), dict(b, generation=81.0),
                      dict(b, generation=80), dict(b, adapter_revision="G80R2")):
            self.save(0, a)
            self.save(1, wrong)
            self.assertEqual(pairs.analyze(self.root, generation=81)["pairs"], 0)
            self.assertEqual(pairs.current_pair(a, wrong, sid)["pairs"], 0)
        for where in (None, 0):
            wrong = deepcopy(b)
            scope = wrong if where is None else wrong["requests"][where]
            next(iter(scope["verify_costs"].values()))["fast81"] = 0
            self.assertEqual(pairs.current_pair(a, wrong, sid)["pairs"], 0)
        self.save(1,b)
        self.assertEqual(pairs.analyze(self.root, generation=81)["pairs"], 1)
        self.assertEqual(pairs.analyze(self.root, generation=80)["files"], 2)

    def test_exact_paired_differences(self):
        self.assertEqual(pairs.analyze(self.root, generation=81)["status"], "no_pair")
        for idx in range(6):
            self.save(idx, make(idx))
        result = pairs.analyze(self.root, generation=81)
        self.assertEqual((result["status"], result["pairs"], result["files"]), ("series",3,6))
        self.assertEqual(result["metrics"]["decode_tps"], dict(median_8192=51, median_131072=61,
            min_difference=10, max_difference=10, median_difference=10, median_change_pct=19.61))
        self.assertFalse(result["clocks_verified"])
        self.save(6, make(6))
        self.assertEqual(pairs.analyze(self.root, generation=81)["boundary"], "order")
        self.assertEqual(pairs.analyze(self.root, generation=81)["pairs"], 0)

    def test_same_series_only(self):
        a, b = make(0), make(1)
        sid = "a"*24
        for r in (a, b):
            r["run_info"]["series_id"] = sid
        self.save(0, a)
        self.save(1, b)
        self.assertEqual(pairs.current_pair(a, b, sid), pairs.analyze(self.root, generation=81))
        self.assertEqual(pairs.current_pair(a, b, sid)["pairs"], 1)
        b["run_info"]["series_id"] = "b"*24
        self.save(1, b)
        for result in (pairs.current_pair(a, b, sid), pairs.analyze(self.root, generation=81)):
            self.assertEqual(result["pairs"], 0)
            self.assertEqual(result["boundary"], "different_series")
        for idx in (2, 3):
            r = make(idx)
            r["run_info"]["series_id"] = "c"*24
            self.save(idx, r)
        self.assertEqual(pairs.analyze(self.root, generation=81)["pairs"], 1)
        b["run_info"]["series_id"] = sid
        b["run_info"]["started_ms"] = 160000
        self.assertEqual(pairs.current_pair(a,b,sid)["boundary"], "overlap")
        b["run_info"]["started_ms"] = 180000
        b["run_info"]["engine"] = "d"*64
        self.assertEqual(pairs.current_pair(a,b,sid)["boundary"], "different_setup")
        self.assertEqual(pairs.current_pair(a,{},sid)["boundary"], "invalid_report")

    def test_exploratory_and_reject_mismatch(self):
        for i in range(3):
            self.save(i, make(i))
        self.save(3, make(3))
        self.assertEqual(pairs.analyze(self.root, generation=81)["status"], "exploratory")
        for section, key, wrong in (
            (None, "verdict", "incomplete"), (None, "mtp_sources", []), (None, "generation", 71),
            (None, "max_gpu_shared_mib", 4096), ("run_info", "engine", "1"*64),
            ("run_info", "model_stat", "d"*64), ("run_info", "scheme_end", "saver"),
            ("run_info", "id", format(2,"024x")), ("run_info","started_ms",330000),
            ("load", "context_tokens", 8192), ("load","draft_limit", 8),
            ("comparison","tags",4), ("comparison","fixture_digest","f"*64),
            ("comparison","answer_verified",1), ("row","cached_tokens",1), ("row","step","copy"),
            ("row","cache_restore_bytes", 32), ("row","generated_tokens",125), ("row","client_ms",True),
            ("row","decode_ms", 0), ("row","prefill_tps", 2000.1), ("row","ttft_ms",float("nan"))):
            with self.subTest(section=section,key=key):
                r = make(3)
                target = r["requests"][0] if section=="row" else r[section] if section else r
                target[key] = wrong
                self.save(3,r)
                self.assertEqual(pairs.analyze(self.root, generation=81)["pairs"],0)

    def test_outlier_not_hidden_by_median(self):
        for i in range(6):
            report = make(i)
            report["requests"][0]["count_ms"] = 60 if i==3 else 50
            report["load"]["elapsed_ms"] = 10011 if i==3 else 10000
            self.save(i, report)
        result = pairs.analyze(self.root, generation=81)
        self.assertEqual(result["metrics"]["count_ms"]["median_change_pct"], 0)
        self.assertEqual([x["slower_phases"] for x in result["individual"]], [[],["count_ms"],[]])

    def test_bad_file_ends_series(self):
        self.save(0, make(0))
        path = self.save(1, make(1))
        for value in ("", '{"x":1,"x":2}', '{'*5000, 'x'*(256*1024+1)):
            path.write_text(value)
            self.assertEqual(pairs.analyze(self.root, generation=81)["pairs"],0)
        self.save(2, make(2))
        self.save(3, make(3))
        result = pairs.analyze(self.root, generation=81)
        self.assertEqual((result["pairs"],result["unused_files"],result["boundary"]),(1,2,"size"))

    def test_actual_loopback_reports_pair_without_changing_metrics(self):
        from test_compare71 import Comparison
        for index, context in enumerate(pairs.CAPS):
            report = Comparison().simulate("ok",context)
            self.assertEqual(report["verdict"],"pass")
            report["run_info"] = make(index)["run_info"]
            self.assertGreater(report["requests"][0]["client_ms"],0)
            self.save(index, report, generation=87)
        result = pairs.analyze(self.root)
        self.assertEqual(result["pairs"],1,result)
        self.assertEqual(result["metrics"]["decode_tps"]["median_change_pct"],0)
        self.assertEqual(result["metrics"]["prefill_tps"]["median_8192"],2000)
        self.assertEqual(result["output_tokens"],140)
        with patch.object(pairs,"ADAPTER", self.root):
            self.assertEqual(pairs.main(),0)
        output, = self.root.glob("Vergleich-G87-*.json")
        self.assertEqual(json.loads(output.read_text()), result)
        self.assertNotIn("719406", output.read_text())

    def test_non_streaming_clock_boundaries(self):
        row = dict(prefill_ms=20, decode_ms=20, duration_ms=25, ttft_ms=24,
                   client_ms=25, count_ms=1, cache_restore_ms=0)
        # Clocks have different scopes. An unjustified sum would reject this.
        self.assertTrue(pairs.clock_valid(row))
        for field in ("ttft_ms", "count_ms", "cache_restore_ms"):
            self.assertTrue(pairs.clock_valid(dict(row, duration_ms=26, **{field:25.05})))
            self.assertFalse(pairs.clock_valid(dict(row, duration_ms=26, **{field:25.051})))
        for field in ("prefill_ms", "decode_ms"):
            self.assertTrue(pairs.clock_valid(dict(row, **{field:25.001})))
            self.assertFalse(pairs.clock_valid(dict(row, **{field:25.002})))
        for value in (True, float("nan"), -1, 0, None, "180", float("inf")):
            self.assertFalse(pairs.clock_valid(dict(row, client_ms=value)))

    def test_setup_change_revokes_cold_score_and_cost_profile_on_disk(self):
        for reason in ("power_changed", "model_changed", "series_power"):
            path = self.root / (reason+".json")
            end = "saver" if reason == "power_changed" else "balanced"
            digest = "b"*64 if reason == "model_changed" else "a"*64
            report = dict(verdict="pass", reasons=[], requests=[], cold_image_sample={"at_least_2500_100": True},
                          verification_profile=[dict(status="matched", planner80={})])
            with patch.object(pairs, "power", side_effect=["balanced", end]), \
                    patch.object(pairs, "model_stat", side_effect=["a"*64, digest]):
                journal = pairs.Journal(path, 131072, "c"*64, None)
                if reason == "series_power":
                    journal.finish(report, series_scheme="performance")
                else:
                    journal.finish(report)
            stored = pairs.read(path)
            self.assertEqual(stored, report)
            self.assertEqual(stored["verdict"], "fail")
            self.assertIn("power_changed" if reason == "series_power" else reason, stored["reasons"])
            self.assertNotIn("cold_image_sample", stored)
            self.assertEqual(stored["verification_profile"], [])

    def test_journal_preserves_previous_phase(self):
        model = self.root / "private-00001-of-00002.gguf"
        parts = SimpleNamespace(model=model,draft=self.root / "draft",mmproj=self.root / "vision")
        for p in (model,model.with_name("private-00002-of-00002.gguf"),parts.draft,parts.mmproj):
            p.touch()
        path = self.root / "report.json"
        journal = pairs.Journal(path,8192,"a"*64,parts)
        self.assertTrue(pairs.valid_scheme(pairs.power()))
        self.assertEqual(pairs.read(path)["last_stage"],"load")
        self.assertEqual(pairs.read(path)["generation"],87)
        journal.stage("vision")
        with self.assertRaises(FileExistsError):
            pairs.Journal(path,8192,"a"*64,parts)
        with patch.object(pairs.os, "replace", side_effect=OSError), self.assertRaises(OSError):
            journal.stage("receipt")
        self.assertEqual(pairs.read(path)["last_stage"],"vision")
        self.assertEqual(len(list(self.root.iterdir())), 5)
        self.assertNotIn("private",path.read_text())
        parts.draft.write_bytes(b"change")
        journal.finish(dict(verdict="pass",reasons=[]))
        final = pairs.read(path)
        self.assertEqual((final["verdict"], final["reasons"]), ("fail", ["model_changed"]))


class PowerScheme(unittest.TestCase):
    def setUp(self):
        import ctypes
        from unittest.mock import Mock
        from uuid import UUID
        self.UUID = UUID
        self.raw = ctypes.create_string_buffer(16)
        self.api = Mock()
        self.addr = ctypes.addressof(self.raw)
        def get(root, dest):
            self.assertIsNone(root)
            ctypes.cast(dest, ctypes.POINTER(ctypes.c_void_p))[0] = self.addr
            return 0
        self.api.PowerGetActiveScheme.side_effect = get
        self.enterContext(patch.object(pairs.c, "WinDLL", create=True, return_value=self.api))
        self.enterContext(patch.object(pairs, "os", SimpleNamespace(name="nt", getpid=lambda: 1)))
        self.enterContext(patch.object(pairs, "_custom_labels", {}))

    def test_windows_guid_byte_order_and_lifetime(self):
        # Fixed native byte order of the standard balanced scheme.
        self.raw.raw = bytes.fromhex("22421b3894f6f0419685ff5bb260df2e")
        self.assertEqual(pairs.power(), "balanced")
        self.api.LocalFree.reset_mock()
        for guid, label in pairs.SCHEMES.items():
            self.raw.raw = self.UUID(guid).bytes_le
            self.assertEqual(pairs.power(), label)
            self.api.LocalFree.assert_called_once()
            self.assertEqual(self.api.LocalFree.call_args.args[0].value, self.addr)
            self.api.LocalFree.reset_mock()
        self.raw.raw = bytes(16)
        self.assertEqual(pairs.power(), "unknown")
        self.api.LocalFree.assert_called_once()

    def test_process_scoped_custom_and_changes(self):
        def read(n):
            self.raw.raw = self.UUID(int=n).bytes_le
            return pairs.power()
        a = read(1)
        self.assertTrue(pairs.known_scheme(a))
        self.assertRegex(a, r"^custom-[a-f0-9]{24}$")
        self.assertNotEqual(a, read(2))
        self.assertEqual(a, read(1))
        pairs.os.getpid = lambda: 2
        self.assertNotEqual(a, read(1))
        for bad in (None, 0, "unknown", "custom", "custom-" + "0"*23,
                    "custom-" + "g"*24, a+"0", a+"\n", str(self.UUID(int=1))):
            self.assertFalse(pairs.known_scheme(bad))
        self.assertTrue(pairs.valid_scheme("unknown"))

    def test_journal_never_persists_private_guid(self):
        import os
        with tempfile.TemporaryDirectory() as d, patch.object(pairs, "model_stat", return_value="b"*64), \
                patch.object(pairs.os, "replace", os.replace, create=True), \
                patch.object(pairs.os, "fsync", os.fsync, create=True):
            path = Path(d)/"report.json"
            self.raw.raw = self.UUID(int=123).bytes_le
            log = pairs.Journal(path, 8192, "c"*64, None)
            self.raw.raw = self.UUID(int=124).bytes_le
            log.finish(dict(verdict="pass", reasons=[]))
            value = pairs.read(path)
            self.assertEqual(value["reasons"], ["power_changed"])
            for key in ("scheme_status", "scheme_end_status"):
                self.assertEqual(value["run_info"][key], "custom")
            for n in (123,124):
                self.assertNotIn(str(self.UUID(int=n)), path.read_text())

    def test_failure_is_not_a_custom_profile(self):
        for code, reason in ((0, "query_failed"), (1, "query_failed"), (OSError, "unavailable")):
            self.api.PowerGetActiveScheme.side_effect = OSError if code is OSError else None
            self.api.PowerGetActiveScheme.return_value = code
            name = pairs.power()
            self.assertEqual(name, "unknown")
            self.assertEqual(pairs._status(name), reason)
            self.api.LocalFree.assert_not_called()
