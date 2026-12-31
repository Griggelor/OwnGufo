"""Independent G80–G82 filter evidence, including missing pairs and bad group geometry."""
from copy import deepcopy
import json
import unittest

import field70
import filter80
from test_evidence73 import run79, long_run
from test_metrics79 import interrupted


def pair(rows=513, enabled=1, dense=513, filtered=3591, fallback=513,
         identity=0, groups=16, sent=16, checks=8, overflow=2, rejected=0):
    return [dict(event="nano_prefill", stage="submitted", rows=str(rows), dense_rows=str(dense),
                 filtered_rows=str(filtered), fallback_rows=str(fallback), identity_rows=str(identity)),
            dict(event="nano_filter80", stage="checked", rows=str(rows), enabled=str(enabled),
                 groups=str(groups), submitted=str(sent), checks=str(checks), overflows=str(overflow),
                 rejected=str(rejected))]


def no_filter(n, dense=0, identity=0):
    return pair(n, 1, dense, 0, 0, identity, 0, 0, 0, 0, 0)


def replay(events, row=None, counts=None):
    counts = {} if counts is None else counts
    chat, failed = {}, set()
    for f in events:
        filter80.record(f["event"], f, chat, counts, failed)
    if row is not None:
        filter80.finish(chat, row, failed)
    filter80.close([chat], failed)
    return failed


class FilterEvidence(unittest.TestCase):
    def test_archived_cache_diagnostics(self):
        import cache73
        from test_switch_cache73 import fixture
        for generation in (73, 79, 80, 81, 82, 83, 84):
            report = dict(fixture(), generation=generation)
            self.assertEqual(cache73.summarize_switch(report)["status"], "observed")
        for generation in (81.0, "81", 82.0, "82", 83.0, "83", 84.0, "84", 85.0, "85", 86.0, "86", 87.0, "87", 88.0, "88", 89):
            report = dict(fixture(), generation=generation)
            self.assertEqual(cache73.summarize_switch(report)["status"], "inconsistent")

    def test_sums_and_privacy(self):
        counts, row = {}, dict(cached_tokens=49152, prefill_tokens=1026)
        records = pair() + pair()
        records[1]["secret"] = "PRIVATE"
        self.assertFalse(replay(records, row, counts))
        self.assertEqual(row["filter80"], dict(enabled=1, groups=32, submitted=32, checks=16,
                                               overflows=4, rejected=0, saved_checks=16, passes=2))
        self.assertFalse(replay(no_filter(42), dict(cached_tokens=0, prefill_tokens=42), counts))
        self.assertEqual(counts["filter80"], dict(row["filter80"], passes=3))
        self.assertNotIn("PRIVATE", json.dumps([row, counts]))
        self.assertTrue(replay(pair(enabled=0, checks=16), {}, counts))

    def test_geometry(self):
        for events in [pair(), pair(enabled=0, checks=16),
                       pair(dense=4104, filtered=0, fallback=4104, overflow=16),
                       pair(32768, 1, 0, 262144, 0, 0, 512, 512, 8, 0, 0)]:
            self.assertFalse(replay(events, dict(cached_tokens=49152)), events)
        for events in [pair(checks=7), pair(enabled=0), pair(checks=9), pair(sent=14),
                       pair(groups=15, sent=14), pair(overflow=1), pair(identity=8),
                       pair(dense=512), pair(fallback=1), pair(filtered=3592),
                       pair(dense=514, filtered=3590, fallback=514),
                       pair(dense=1024, filtered=3080, fallback=1024, checks=7),
                       no_filter(43, 7), no_filter(42, 336, 7), no_filter(42, 336, 336)]:
            self.assertTrue(replay(events, {}), events)

    def test_capacity_rejection_impossible(self):
        for events in [pair(sent=15, overflow=1, rejected=1),
                       pair(enabled=0, sent=15, checks=15, overflow=1, rejected=1),
                       pair(sent=14, checks=7, overflow=0, rejected=2),
                       pair(dense=4104, filtered=0, fallback=4104, sent=0, checks=0,
                            overflow=0, rejected=16)]:
            with self.subTest(marker=events[1]):
                self.assertIn("filter80_marker", replay(events, dict(cached_tokens=49152)))

    def test_prefix_constraints(self):
        for start, events in [(0, no_filter(2048)), (0, no_filter(2049, 16392, 16384)),
                              (2047, no_filter(2, 16, 8)), (2048, no_filter(1, 8)),
                              (49151, no_filter(1, 8)+pair())]:
            self.assertFalse(replay(events, dict(cached_tokens=start)))
        for start, events in [(49151, pair()), (49152, no_filter(1, 8)), (0, no_filter(2049)),
                              (2047, no_filter(2, 16)), (49152, pair()+no_filter(42))]:
            self.assertTrue(replay(events, dict(cached_tokens=start)))

    def test_broken_pairs_including_cancel(self):
        a, b = pair()
        for bad in [[a], [b], [b,a], [a,a,b], [a,b,b], [a,dict(event="nano_wait"),b],
                    [a,dict(b, rows="512")], [a,dict(b, stage="submitted")],
                    [a,dict(b, enabled="2")], [a,dict(b, submitted="9"*10000)],
                    [a,dict(b, checks="-1")], [a,dict(b, groups="１６")]]:
            for completion in (None, {}, dict(finish="cancelled")):
                self.assertTrue(replay(bad, completion))
        row = dict(finish="cancelled", prefill_tokens=0)
        self.assertFalse(replay(pair(), row))
        self.assertEqual(row["filter80"]["saved_checks"], 8)
        self.assertTrue(replay([], dict(prefill_tokens=42)))

    def test_abort_and_subsequent_success(self):
        lines = []
        for line in interrupted():
            if "event=nano_prefill " in line:
                lines += self._markers(no_filter(42))
            else:
                lines.append(line.replace("G79", "G80"))
        def evaluate(events):
            return field70.evaluate(events, measure=True, cancel_index=0,
                                    prefill_cancel=True, calibration=1)
        report = evaluate(lines)
        self.assertEqual(report["verdict"], "pass", report["reasons"])
        self.assertEqual([r["filter80"]["passes"] for r in report["requests"]], [1, 1])
        self.assertTrue(filter80.validate_run(report, 1))
        i = next(i for i, line in enumerate(lines) if "event=nano_filter80 " in line)
        self.assertIn("filter80_missing", evaluate(lines[:i]+lines[i+1:])["reasons"])

    @staticmethod
    def _markers(records):
        a,b = records
        wide = int(a["rows"]) > 5632
        a.update(wide=str(int(wide)), capacity_rows="32768" if wide else "5632",
                 saved_bytes="822083584" if wide else "141295616")
        return [" ".join(f"{key}={value}" for key, value in f.items()) for f in (a,b)]

    def test_long_and_cached(self):
        baseline, result = long_run()
        # Cold 130000, then 50 and 1100 fresh rows on live and restored prefixes.
        passes = iter([no_filter(32768, 262144, 16384), no_filter(32768, 262144),
                       pair(32768, 1, 512, 261632, 512, 0, 512, 512, 8, 1, 0),
                       pair(31696, 1, 0, 253568, 0, 0, 496, 496, 8, 0, 0),
                       pair(50, 1, 0, 400, 0, 0, 8, 8, 8, 0, 0),
                       pair(1100, 1, 0, 8800, 0, 0, 24, 24, 8, 0, 0)])
        lines = []
        for line in baseline:
            if "event=engine_contract" in line:
                lines.append("G80 event=hip_module status=verified sha256=" + "a"*64)
            if "event=nano_prefill " in line:
                lines += self._markers(next(passes))
            else:
                lines.append(line.replace("G73", "G80"))
        report = field70.evaluate(lines, context=131072, long_test=result, measure=True)
        self.assertEqual(report["verdict"], "pass", report["reasons"])
        self.assertEqual([r["filter80"]["saved_checks"] for r in report["requests"]], [992, 0, 16])
        self.assertEqual(report["filter80"]["passes"], 6)
        self.assertEqual(report["filter80"]["overflows"], 1)
        self.assertTrue(filter80.validate_run(report, 1))
        self.assertFalse(filter80.validate_run(report, 0))
        for mode in (0, 1):
            # A host control still has valid filter and cache diagnostics.
            for generation in (81, 82, 83):
                self.assertTrue(filter80.validate_run(dict(report, generation=generation, fast81=mode), 1))
        for bad in (79, 81.0, "81", 82.0, "82", 83.0, "83", 84):
            self.assertFalse(filter80.validate_run(dict(report, generation=bad), 1))
        single = deepcopy(report)
        for scope in (single, *single["requests"]):
            f = scope["filter80"]
            f.update(enabled=0, checks=f["submitted"], saved_checks=0)
        self.assertTrue(filter80.validate_run(single, 0))
        for key, value in (("saved_checks", -1), ("passes", 0), ("checks", True),
                           ("enabled", True), ("overflows", 0), ("submitted", 2**64)):
            with self.subTest(key=key):
                damaged = deepcopy(report)
                damaged["filter80"][key] = value
                self.assertFalse(filter80.validate_run(damaged, 1))
        # Relabel an actual overflow as a capacity rejection at both levels.
        for mode, original in enumerate((single, report)):
            damaged = deepcopy(original)
            for scope in (damaged, damaged["requests"][0]):
                f = scope["filter80"]
                f["overflows"] -= 1
                f["rejected"] += 1
                f["submitted"] -= 1
                f["saved_checks" if mode else "checks"] -= 1
            self.assertFalse(filter80.validate_run(damaged, mode))
        for checks in (1, 15, 17, 24):
            # Forge both levels consistently while preserving saved+checks.
            damaged = deepcopy(report)
            for scope in (damaged, damaged["requests"][0]):
                f = scope["filter80"]
                f["checks"] += checks-16
                f["saved_checks"] -= checks-16
            self.assertFalse(filter80.validate_run(damaged, 1), checks)
        damaged = deepcopy(report)
        damaged["requests"][0]["prefill_passes"]["wide"]["fallback_rows"] += 1
        self.assertFalse(filter80.validate_run(damaged, 1))

    def test_persisted_filter_position(self):
        def sample(start, dense, filtered, *, cancelled=False):
            # One or two short passes. Rebuild both levels together so a
            # mismatch is detectable only from the actual prefix position.
            rows = dense + filtered
            passes = int(bool(dense)) + int(bool(filtered))
            groups = 8 if filtered else 0
            stats = dict(enabled=1, passes=passes, groups=groups, submitted=groups,
                         checks=groups, overflows=0, rejected=0, saved_checks=0)
            widths = dict(narrow=dict(rows=rows, passes=passes, dense_rows=8*dense,
                          identity_rows=0, filtered_rows=8*filtered, fallback_rows=0))
            row = dict(prefill_tokens=rows, cached_tokens=start, finish="stop",
                       prefill_passes=widths, filter80=stats)
            if cancelled:
                row.update(finish="cancelled", prefill_tokens=0)
                del row["cached_tokens"]
            return dict(generation=80, chats=1, requests=[row],
                        filter80=deepcopy(stats), prefill_passes=deepcopy(widths))

        for start, dense, filtered in ((49151, 48, 0), (49151, 1, 47), (49151, 2, 46),
                                       (49152, 0, 48), (130016, 0, 48), (131024, 0, 48)):
            with self.subTest(start=start, dense=dense):
                self.assertTrue(filter80.validate_run(sample(start, dense, filtered), 1))
        self.assertTrue(filter80.validate_run(sample(0, 0, 48, cancelled=True), 1))
        for start, dense, filtered in ((49104, 0, 48), (49150, 1, 47), (49152, 48, 0),
                                       (130016, 48, 0), (131025, 0, 48)):
            with self.subTest(start=start, dense=dense):
                self.assertFalse(filter80.validate_run(sample(start, dense, filtered), 1))
        # A narrow pass may carry at most 5631 extra rows past the
        # threshold. Splitting into two passes cannot prolong that route.
        self.assertTrue(filter80.validate_run(sample(49151, 5632, 0), 1))
        data = sample(49150, 5633, 0)
        for scope in (data, data["requests"][0]):
            scope["filter80"]["passes"] = 2
            scope["prefill_passes"]["narrow"]["passes"] = 2
        self.assertTrue(filter80.validate_run(data, 1))
        data["requests"][0]["cached_tokens"] = 49151
        self.assertFalse(filter80.validate_run(data, 1))
        # Even two short unfiltered passes need two distinct starts.
        data["requests"][0]["prefill_tokens"] = 48
        for scope in (data, data["requests"][0]):
            scope["prefill_passes"]["narrow"].update(rows=48, dense_rows=384)
        self.assertFalse(filter80.validate_run(data, 1))
        for key in ("dense_rows", "identity_rows"):
            bad = sample(49152, 0, 48)
            for scope in (bad, bad["requests"][0]):
                scope["prefill_passes"]["narrow"][key] = 8
            self.assertFalse(filter80.validate_run(bad, 1))

    def test_persisted_bad_shape(self):
        for value in (None, {}, [], "private", True, 2**128):
            self.assertFalse(filter80.validate_run(value, 1))
            self.assertFalse(filter80.validate_run(dict(generation=80, chats=1, requests=[value]), 1))

    def test_field_entrypoint(self):
        lines = [line.replace("G79", "G80") for line in run79()]
        i = next(i for i, line in enumerate(lines) if "event=nano_prefill " in line)
        a, b = no_filter(42)
        a.update(wide="0", capacity_rows="5632", saved_bytes="141295616")
        lines[i:i+1] = [" ".join(f"{key}={value}" for key, value in f.items()) for f in (a,b)]
        report = field70.evaluate(lines, measure=True)
        self.assertEqual(report["verdict"], "pass", report["reasons"])
        self.assertEqual(report["filter80"], report["requests"][0]["filter80"])
        for replacement in [[], [lines[i]], lines[i:i+2][::-1], [lines[i],lines[i+1],lines[i+1]],
                            [lines[i],lines[i+1]+" groups=0"], [lines[i],lines[i+1].replace("rows=42","rows=43")]]:
            report = field70.evaluate(lines[:i]+replacement+lines[i+2:], measure=True)
            self.assertEqual(report["verdict"], "fail", report)


if __name__ == "__main__":
    unittest.main()
