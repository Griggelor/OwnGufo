"""Reconcile serialized single-session work without assuming every pass emitted a token."""
import copy
import unittest

import field70
import metrics79
from test_evidence73 import run80
from test_metrics79 import measured


class CostProfile(unittest.TestCase):
    def setUp(self):
        self.report = field70.evaluate(measured(run80()), measure=True)
        self.assertEqual(self.report["verdict"], "pass", self.report["reasons"])
        self.assertEqual(self.report["generation"], 80)
        self.row = self.report["requests"][0]

    def profile(self):
        return metrics79.summarize(self.report)[0].get("planner80")

    def test_scoped_host_work(self):
        data = self.profile()
        self.assertEqual(data["reference_rounds"], 0)
        self.assertIsNone(data["tree_draft_factor"])
        self.assertIsNone(data["verify"]["linear_6"]["observed_factor"])
        self.assertEqual(data["tree_draft_calls"], 9)
        self.assertEqual(data["tree_draft_mean_us"], 2)
        self.assertEqual(data["tree_wait_us"], 9)
        self.assertEqual(data["total_round_us"], 120)
        self.assertEqual(data["total_verify_us"], 42)
        self.assertEqual(data["total_draft_us"], 30)
        self.assertEqual(data["total_wait_us"], 15)
        self.assertEqual(data["other_us"], 48)
        self.assertEqual(data["by_source"]["lookup"]["accepted"], 2)
        self.assertEqual(data["by_source"]["guided"]["rounds"], 1)
        self.assertEqual(data["verify"]["linear_6"]["reference_factor"], 1.568)

    def test_group_before_division(self):
        # Same one-row verifier, different head costs. Three observations
        # at 4 us and one at 16 us produce 7 us per pass, not 10.
        costs = self.row["verify_costs"]
        for depth, count, verify in ((0,3,12),(1,1,16)):
            costs[f"tree_r1_d{depth}_m0"] = dict(proposed=0, accepted=0, rounds=count,
                draft_us=depth*2, wait_us=depth, verify_us=verify, round_us=verify+2*depth,
                direct=0, inline_ids=0, max_round_us=verify//count+depth*2)
        data = self.profile()
        self.assertEqual(data["reference_rounds"], 4)
        self.assertEqual(data["reference_mean_us"], 7)
        self.assertEqual(data["tree_draft_calls"], 10)
        self.assertEqual(data["tree_draft_factor"], .285714)
        self.assertEqual(data["verify"]["linear_6"]["observed_factor"], 1)
        self.assertEqual(data["verify"]["linear_1"]["rounds"], 4)
        self.row["verify_costs"] = dict(reversed(list(costs.items())))
        self.assertEqual(self.profile(), data)

    def test_no_draft_credit_for_failed_or_partial_coverage(self):
        self.report["verdict"] = "fail"
        self.assertIsNone(self.profile())
        self.report["verdict"] = "pass"
        self.row["finish"] = "cancelled"
        self.assertIsNone(self.profile())
        self.row["finish"] = "stop"
        self.row["draft_accepted"] += 1
        self.assertIsNone(self.profile())

    def test_branch_is_not_a_four_row_chain(self):
        # Feed separate router records directly. Same width, two modes.
        costs = {}
        for mode, depth in ((0,3),(1,3),(2,2)):
            failures = set()
            metrics79.record("nano_cost79", dict(source="tree", rows="4", mode=str(mode),
                depth=str(depth), direct="0", proposed="2" if mode else "3", accepted="1",
                inline_ids="1", draft_us="5", wait_us="3", verify_us=str(10+mode),
                round_us="21"), costs, {}, failures)
            self.assertFalse(failures)
        out = metrics79._planner(costs["verify_costs"], 0, None)
        self.assertEqual(out["tree_draft_calls"], 8)
        self.assertEqual(out["verify"]["linear_4"]["reference_factor"], 1.335)
        self.assertEqual(out["verify"]["branch_1"]["reference_factor"], 1.353)
        self.assertEqual(out["verify"]["branch_2"]["mean_us"], 12)

    def test_per_request_anchor_never_carries_over(self):
        self.report["requests"].append(copy.deepcopy(self.row))
        self.row["verify_costs"]["tree_r1_d0_m0"] = dict(proposed=0, accepted=0, rounds=1,
            draft_us=0, wait_us=0, verify_us=5, round_us=6, direct=0, inline_ids=1, max_round_us=6)
        a,b = metrics79.summarize(self.report)
        self.assertEqual(a["planner80"]["tree_draft_factor"], .4)
        self.assertIsNone(b["planner80"]["tree_draft_factor"])
        self.assertNotIn("linear_1",b["planner80"]["verify"])


if __name__ == "__main__":
    unittest.main()
