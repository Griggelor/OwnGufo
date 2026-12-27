"""Counterexamples at native event, persisted row and host-trial boundaries."""
from copy import deepcopy
import json
import unittest

import field70
import metrics79
import prefix83
from test_evidence73 import run81
import trials80


class PrefixAudit(unittest.TestCase):
    def evaluate(self, lines):
        report = field70.evaluate(lines, measure=True)
        self.assertNotIn("SECRET", json.dumps(report))
        return report

    def test_bad_width_depth(self):
        for old, new in (("rows=4 depth=3", "rows=1 depth=3"),
                         ("rows=6 depth=5", "rows=6 depth=3"),
                         ("source=lookup proposed=3 accepted=2 rows=4 depth=0",
                          "source=lookup proposed=3 accepted=2 rows=4 depth=6"),
                         ("source=guided proposed=2 accepted=1 rows=3 depth=0",
                          "source=guided proposed=2 accepted=1 rows=3 depth=1")):
            with self.subTest(old=old):
                report = self.evaluate([line.replace(old, new) for line in run81()])
                self.assertIn("verify_cost_marker", report["reasons"])

    def test_truncated_or_forced_tree(self):
        # Guide may add a forced suffix after one call, or before any call.
        for d in (0, 1):
            lines = []
            for line in run81():
                if "event=nano_cost79 source=tree proposed=5" in line:
                    line = line.replace("depth=5 draft_us=10 wait_us=5",
                                        f"depth={d} draft_us={d} wait_us={d}").replace(
                        "skip81=1 greedy81=1 guided81=0 possible81=2",
                        f"skip81={d} greedy81=0 guided81={d} possible81=0")
                lines.append(line)
            # This stopped draft has no nano_drafts partner.
            lines.insert(next(i for i, s in enumerate(lines) if "event=nano_cost79" in s),
                         "event=nano_cost79 source=tree proposed=0 accepted=0 rows=1 depth=1 "
                         "draft_us=1 wait_us=1 verify_us=7 round_us=8 mode=0 direct=0 inline_ids=1 "
                         "fast81=1 probe81=0 skip81=1 greedy81=1 guided81=0 possible81=0")
            run = self.evaluate(lines)
            self.assertEqual(run["verdict"], "pass", run["reasons"])
            self.assertTrue(metrics79.run_consistent81(run))
            self.assertTrue(metrics79.summarize(run)[0]["prefix83"])

    def test_mismatched_round_with_unchanged_totals(self):
        for field in ("accepted", "time"):
            lines = []
            for line in run81():
                if line.startswith("event=nano_cost79 source=tree "):
                    first = "proposed=5" in line
                    if field == "accepted":
                        line = line.replace("accepted=2", "accepted=3" if first else "accepted=1")
                    else:
                        line = line.replace("round_us=20", "round_us=21" if first else "round_us=19")
                lines.append(line)
            with self.subTest(field=field):
                self.assertNotEqual(self.evaluate(lines)["verdict"], "pass")
        missing = [line for line in run81() if not line.startswith("event=nano_cost79 source=lookup")]
        self.assertNotEqual(self.evaluate(missing)["verdict"], "pass")

    def test_saved_histogram_cannot_change_linear_width(self):
        run = self.evaluate(run81())
        row = run["requests"][0]
        hist = row["prefix83"]
        for a, p in ((1, 2), (0, 4)):
            hist[f"mtp_r4_d3_m0_linear_p{p}_a{a}"] = hist.pop(f"mtp_r4_d3_m0_linear_p3_a{a}")
        self.assertIsNone(prefix83.rebuild(row))
        self.assertFalse(metrics79.run_consistent81(run))
        profile, = metrics79.summarize(run)
        self.assertEqual(profile["status"], "partial")
        self.assertNotIn("host81", profile)

    def test_explicit_revision_requires_prefix_on_matched_request(self):
        run = self.evaluate(run81())
        del run["requests"][0]["prefix83"]
        for revision, expected in (("G81", "matched"), ("G81R1", "matched"), ("G81R2", "partial")):
            run["adapter_revision"] = revision
            with self.subTest(revision=revision):
                self.assertEqual(metrics79.summarize(run)[0]["status"], expected)

    def test_host_work_rejects_stale_profile_and_preserves_legacy(self):
        run = self.evaluate(run81())
        # Build three independent copies, with only one first-dispatch marker.
        first, = run["requests"]
        for _ in range(2):
            row = deepcopy(first)
            row.pop("mtp_first_dispatch")
            run["requests"].append(row)
        for key in ("generated_tokens", "draft_proposed", "draft_rounds"):
            run[key] *= 3
        for name in ("verify_costs", "draft_sources"):
            for cell in run[name].values():
                for key in cell.keys() - {"max_round_us", "fast81"}:
                    cell[key] *= 3
        for row in run["requests"]:
            row.setdefault("cache_reuse", "none")
        run["adapter_revision"] = "G81R2"
        profiles = metrics79.summarize(run)
        trials80._host_work(run, 1)
        run["verification_profile"] = profiles
        trials80._host_work(run, 1)
        profiles[0]["prefix83"] = {"SECRET": True}
        with self.assertRaises(trials80.Stop):
            trials80._host_work(run, 1)
        for row in run["requests"]:
            del row["prefix83"]
        run["verification_profile"] = metrics79.summarize(run)
        with self.assertRaises(trials80.Stop):
            trials80._host_work(run, 1)
        for revision in ("G81", "G81R1"):
            run["adapter_revision"] = revision
            run["verification_profile"] = metrics79.summarize(run)
            trials80._host_work(run, 1)

