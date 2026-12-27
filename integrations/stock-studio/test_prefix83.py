"""Weighted prefix accounting. Each elapsed round pays even for rejected tokens."""
import json
import unittest

import field70
import metrics79
import prefix83
from test_evidence73 import run81


class PrefixCosts(unittest.TestCase):
    def measure(self, first, second):
        lines = []
        for line in run81():
            if " source=mtp proposed=3 " in line:
                a = int("accepted=1" in line)
                n, us = first if a else second
                line = line.replace("accepted="+str(a), "accepted="+str(n))
                line = line.replace("_us=20 ", f"_us={us} ").replace(" us=20 ", f" us={us} ")
            accepted = 7 + first[0] + second[0]
            line = line.replace("draft_accepted=8 ", f"draft_accepted={accepted} ")
            line = line.replace("acceptance_pct=40.0", f"acceptance_pct={accepted*5}.0")
            lines.append(line)
        run = field70.evaluate(lines, measure=True)
        self.assertNotIn("SECRET", json.dumps(run))
        self.assertEqual(run["verdict"], "pass", run["reasons"])
        row = run["requests"][0]
        self.assertTrue(metrics79.run_consistent81(run))
        self.assertEqual(prefix83.rebuild(row), metrics79.summarize(run)[0]["prefix83"])
        return prefix83.rebuild(row)["mtp_r4_d3_m0_linear_p3"]

    def test_round_cost_includes_all_rejections(self):
        cell = self.measure((1, 21), (0, 49))
        self.assertEqual(cell, dict(rounds=2, accepted=1, round_us=70, zero_accept_us=49,
                                   complete_rounds=0, at_least=[1,0,0], us_per_accepted_draft=70.0))

    def test_never_divide_by_zero(self):
        cell = self.measure((0,20), (0,21))
        self.assertEqual((cell["at_least"],cell["zero_accept_us"]), ([0,0,0],41))
        self.assertIsNone(cell["us_per_accepted_draft"])

    def test_weighted_not_mean_of_ratios(self):
        cell = self.measure((3, 60), (1, 40))
        self.assertEqual((cell["at_least"], cell["complete_rounds"]), ([2,1,1],1))
        self.assertEqual(cell["us_per_accepted_draft"], 25)
        self.assertEqual(self.measure((1,40), (3,60)), cell)

    def test_same_total_different_survival(self):
        a = self.measure((1,20),(1,20))
        b = self.measure((2,20),(0,20))
        self.assertEqual(a["us_per_accepted_draft"], b["us_per_accepted_draft"])
        self.assertEqual((a["at_least"], b["at_least"]), ([2,0,0], [1,1,0]))
