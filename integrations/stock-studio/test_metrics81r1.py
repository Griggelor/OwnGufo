"""Regressions for replaying G81 field evidence without model weights."""
from copy import deepcopy
import unittest

from checks import compare79
import field70
import metrics79
from test_evidence73 import run81
import test_probe_long73
import test_smoke71
import trials80


class HostEvidence(unittest.TestCase):
    def setUp(self):
        self.row = field70.evaluate(run81(), measure=True)["requests"][0]

    def test_exact_cost_invariants(self):
        for key, value in (("round_us", 21), ("max_round_us", 19), ("max_round_us", True)):
            row = deepcopy(self.row)
            row["verify_costs"]["tree_r6_d5_m0"][key] = value
            with self.subTest(key=key):
                self.assertIsNone(metrics79.handoff81(row))

    def test_truncation_is_per_recorded_tree_round(self):
        # The two observed waits 5 and 4 us could be 5.99 and 4.99 us.
        # Decode also rounds to the closest us. A recorded gap of 11 us
        # therefore cannot rule out wait time alone, but 12 us can.
        self.row.update(generated_tokens=100, prefill_tokens=130000)
        for gap, expected in ((11, False), (12, True)):
            ms = 1000 + gap/1000
            http = dict(prefill_tokens=130000, generated_tokens=100, prefill_ms=52000,
                        prefill_tps=2500, decode_ms=ms, decode_tps=100000/ms)
            result = metrics79.time_budget81(self.row, http, 1)
            self.assertIs(result["targets"]["2500_100"]["exceeds_all_recorded_tree_wait"], expected)
            self.assertIsNone(metrics79.time_budget81(self.row, dict(http, generated_tokens=100.), 1))


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.image = test_probe_long73.LongController().simulate("agent")
        cls.plus = test_smoke71.Loopback().simulate()
        for report in (cls.image, cls.plus):
            if report["verdict"] != "pass":
                raise AssertionError(report["reasons"])

    def test_rebuild_image_decision(self):
        compare79.long_case(self.image, True)
        for edit in (lambda s: s.update(at_least_2500_100=True),
                     lambda s: s["time_budget81"].update(guided_calls=-5),
                     lambda s: s["verified_rounds"].update(lookup=True),
                     lambda s: s.pop("time_budget81"),
                     lambda s: s["required_time_cut_pct"]["2500_100"].update(decode=1),
                     lambda s: s.update(prefill_tps=2080.01)):
            run = deepcopy(self.image)
            edit(run["cold_image_sample"])
            with self.subTest(edit=edit), self.assertRaises(compare79.Invalid):
                compare79.long_case(run, True)

    def test_both_plus_idles_and_cancel_client_are_serial(self):
        run = self.plus
        elapsed = (run["load"]["elapsed_ms"] + run["idle_ms"] + run["short_idle_ms"]
                   + sum(r["client_ms"] for r in run["requests"]))
        compare79.verified81(run, 0, 8192, elapsed)
        for missing in (run["short_idle_ms"], run["requests"][5]["client_ms"]):
            with self.subTest(missing=missing), self.assertRaisesRegex(compare79.Invalid, "duration81"):
                compare79.verified81(run, 0, 8192, elapsed-missing)

    def test_missing_aggregate_not_accepted_as_host_control(self):
        trials80._host_work(self.image, 1)
        for edit in (lambda r: r["verify_costs"].clear(),
                     lambda r: r["draft_sources"]["lookup"].update(expanded=0),
                     lambda r: r.update(draft_proposed=0)):
            run = deepcopy(self.image)
            edit(run)
            with self.subTest(edit=edit), self.assertRaises(trials80.Stop):
                trials80._host_work(run, 1)
            with self.assertRaises(compare79.Invalid):
                compare79.verified81(run, 4, 131072, 180000)

    def test_explicit_no_proposal_differs_from_missing_evidence(self):
        # Simulate one completed Plus follow-up with no speculative step.
        run = deepcopy(self.plus)
        row = run["requests"][2]
        for field in ("draft_rounds", "draft_proposed", "draft_accepted"):
            if field != "draft_accepted":
                run[field] -= row[field]
            row[field] = 0
        row.pop("prefix83")  # Remove the corresponding per-round evidence too.
        for group in ("draft_sources", "verify_costs"):
            for shape, cell in row.pop(group).items():
                for key, n in cell.items():
                    if key not in ("fast81", "max_round_us"):
                        run[group][shape][key] -= n
        run["verification_profile"] = metrics79.summarize(run)
        compare79.verified81(run, 0, 8192, 180000)
        self.assertNotIn("host81", run["verification_profile"][2])
        del row["draft_accepted"]
        with self.assertRaises(compare79.Invalid):
            compare79.verified81(run, 0, 8192, 180000)

    def test_dispatch_and_lookup_work_are_observed(self):
        run = deepcopy(self.image)
        work, _ = trials80._host_work(run, 1)
        run["requests"][0]["draft_sources"]["lookup"]["expanded"] -= 1
        run["draft_sources"]["lookup"]["expanded"] -= 1
        self.assertNotEqual(work, trials80._host_work(run, 1)[0])
        del run["requests"][0]["mtp_first_dispatch"]
        with self.assertRaises(trials80.Stop):
            trials80._host_work(run, 1)

    def test_replay_rounding_at_legacy_boundary(self):
        import probe70
        run = deepcopy(self.image)
        row = run["requests"][0]
        row.update(decode_ms=1400.011, decode_tps=100.)
        http = dict(row, decode_tps=140000/1400.011)
        probe70.score_image_run(run, [http, *run["requests"][1:]])
        flag = run["cold_image_sample"]["time_budget81"]["targets"]["2500_100"]
        self.assertFalse(flag["exceeds_all_recorded_tree_wait"])
        run.update(generation=81, adapter_revision="G81R1")
        compare79.long_case(run, True)
        flag["exceeds_all_recorded_tree_wait"] = True
        with self.assertRaises(compare79.Invalid):
            compare79.long_case(run, True)
        run["adapter_revision"] = "G81"
        compare79.long_case(run, True)

    def test_control_requires_verified_environment(self):
        run = test_probe_long73.LongController().simulate("ok")
        trial = dict(generation=82, adapter_revision="G82R1", experiment="Host", engine="a"*64, model="b"*64, id="c"*24)
        run["run_info"] = dict(id="d"*24, series_id=trial["id"], model_stat=trial["model"],
                               engine=trial["engine"], unchanged=True, scheme="balanced",
                               scheme_end="balanced", started_ms=1000, ended_ms=181000)
        trials80._same_run(run, 1, trial)
        for edit in (lambda r: r.update(capacity_check=False), lambda r: r.update(hip_runtime_verified=False),
                     lambda r: r["load"].update(context_tokens=8192), lambda r: r.pop("adapter_revision"),
                     lambda r: r["run_info"].update(id="invalid")):
            damaged = deepcopy(run)
            edit(damaged)
            with self.subTest(edit=edit), self.assertRaisesRegex(trials80.Stop, "trial_environment"):
                trials80._same_run(damaged, 1, trial)

    def test_disconnect_keeps_submitted_prefill_separate(self):
        run = deepcopy(self.plus)
        row = run["requests"][5]
        row.update(prefill_tokens=0)
        with self.assertRaisesRegex(compare79.Invalid, "cancel_work"):
            compare79.grouped(run, False)
        row.update(cache="memory", cached_tokens=row["prompt_tokens"])
        compare79.grouped(run, False)
        row["finish"] = "stop"
        with self.assertRaises(compare79.Invalid):
            compare79.grouped(run, False)
