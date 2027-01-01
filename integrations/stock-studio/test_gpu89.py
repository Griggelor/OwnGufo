"""G89 host diagnostics for the unchanged native G88 event stream."""
from copy import deepcopy
import json
import unittest

import gpu88parse
import profile88
from test_profile88 import gpu, simulate


def indices(lines):
    return [i for i, line in enumerate(lines) if line.startswith("event=nano_gpu88 ")]


def mixed(lines):
    a, b = indices(lines)[:2]
    lines[a] = lines[a].replace("valid=1", "valid=0").replace("mix_us=34", "mix_us=-1")
    lines[b] = lines[b].replace("read_us=5", "read_us=9")
    return lines


class Markers(unittest.TestCase):
    def test_rounding_and_privacy(self):
        for delta in (-4, -3, 0, 3, 4):
            line = gpu(4).replace("read_us=5", f"read_us={5+delta}")
            stats = {}
            outer = profile88.observe(stats, "pid=100 " + line + "\r\n")
            self.assertEqual(outer, (4, 5200, 890))
            self.assertNotIn("128000", json.dumps(stats.get("gpu", {}).get("reasons", {})))
            if abs(delta) <= 3:
                self.assertEqual(gpu88parse.parse(line)["valid"], 1)
                self.assertEqual(stats["gpu"]["valid"], 1)
            else:
                with self.assertRaises(ValueError):
                    gpu88parse.parse(line)
                self.assertEqual(stats["gpu"]["reasons"], {"main_span": 1})
                self.assertNotIn("width", stats["gpu"])
                self.assertNotIn("trunk_us", stats["gpu"])
        for bad, code in ((gpu(4) + " free=secret", "schema"),
                          (gpu(4).replace("mix_us=34", "mix_us=-1"), "missing_time"),
                          (gpu(4).replace("keep=0", "keep=2"), "shape"),
                          (gpu(4).replace("valid=1", "valid=0 rows=3"), "schema")):
            stats = {}
            with self.assertRaises(ValueError):
                profile88.observe(stats, bad)
            self.assertEqual(stats, {"gpu_rejected": {code: 1}})

    def test_g88_unexplained_gaps_stay_unknown(self):
        for expected, valid, invalid, missing in ((168, 86, 73, 9), (292, 176, 97, 19)):
            old = dict(adapter_revision="G88", verdict="fail", reasons=["native88_marker"],
                       native87=dict(total=dict(timed=expected)),
                       native88=dict(invalid=True, gpu=dict(events=valid + invalid,
                                                            valid=valid, invalid=invalid)))
            cov = profile88.gpu_coverage(old)
            self.assertEqual((cov["valid"], cov["native_invalid"], cov["missing"]),
                             (valid, invalid, missing))
            self.assertFalse(cov["matched"] or cov["complete"])
            self.assertEqual(cov["reasons"], {})
            self.assertFalse(profile88.partial_observe(old))


class Field(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = simulate(mutate=mixed)

    def test_isolated_observe_keeps_outer_measurement(self):
        report = self.report
        self.assertEqual(report["verdict"], "partial", report["reasons"])
        self.assertEqual(report["reasons"], ["trial88_gpu_coverage"])
        self.assertTrue(profile88.partial_observe(report))
        self.assertEqual(report["native88"]["gpu_pairs"], 6)
        timing = report["timing88"]
        self.assertEqual(timing["gpu_coverage"], dict(
            expected=6, events=6, valid=4, native_invalid=1, timing_rejected=1,
            missing=0, matched=True, complete=False, reasons={"missing_mix": 1, "main_span": 1}))
        self.assertEqual(report["native87"]["total"]["trunk_us"], 6 * 5200)
        self.assertEqual(report["native88"]["gpu"]["trunk_us"], 4 * 5200)
        self.assertEqual(sum(v["samples"] for v in timing["analysis88"]["target"].values()), 4)
        self.assertEqual(timing["mtp_calls"], 15)

    def test_no_promotion_even_with_rewritten_verdict(self):
        report = deepcopy(self.report)
        report.update(verdict="pass", reasons=[])
        self.assertEqual(profile88.check(report, "observe"), {"trial88_gpu_coverage"})
        with self.assertRaises(ValueError):
            profile88.comparison([report], "observe")
        for path, value in ((("native88", "mx"), 1), (("native88", "gpu_pairs"), 5),
                            (("native88", "mtp", "stops", "abort"), 1),
                            (("native88", "gpu", "timing_rejected"), 0),
                            (("native88", "gpu", "excluded_width"), {}),
                            (("native88", "gpu", "reasons"), {}),
                            (("native88", "lookup", "searched"), 0),
                            (("native87", "total", "timed"), 5),
                            (("studio_sample", "verified_fields"), 31),
                            (("requests", 0, "finish"), "cancelled"),
                            (("trial88",), "check-mx"), (("reasons",), ["runtime_error"])):
            altered = deepcopy(report)
            target = altered
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = value
            with self.subTest(path=path):
                self.assertFalse(profile88.partial_observe(altered))

    def test_two_samples_in_one_step_cannot_hide_a_gap(self):
        def displace(lines):
            a, b = indices(mixed(lines))[:2]
            lines.insert(a, lines.pop(b))
            return lines
        report = simulate(mutate=displace)
        self.assertEqual(report["verdict"], "fail")
        self.assertTrue(report["native88"]["gpu_pair_error"])
        self.assertEqual(report["native88"]["gpu"], self.report["native88"]["gpu"])
        self.assertFalse(profile88.partial_observe(report))

    def test_device_failure_survives_partial_profile(self):
        def device_error(lines):
            lines.insert(indices(mixed(lines))[0], "event=device_lost")
            return lines
        report = simulate(mutate=device_error)
        self.assertEqual(report["verdict"], "fail")
        self.assertIn("device_lost", report["reasons"])
        self.assertFalse(profile88.partial_observe(report))

    def test_corruption_still_fails_with_timing_errors(self):
        def corrupt(lines):
            lines[indices(mixed(lines))[-1]] += " private=dropme"
            return lines
        report = simulate(mutate=corrupt)
        self.assertEqual(report["verdict"], "fail")
        self.assertIn("native88_marker", report["reasons"])
        self.assertEqual(report["native88"]["rejected_markers"], {"nano_gpu88": 1})
        self.assertEqual(report["native88"]["gpu_rejected"], {"schema": 1})
        self.assertNotIn("dropme", json.dumps(report))
        self.assertFalse(profile88.partial_observe(report))


if __name__ == "__main__":
    unittest.main()
