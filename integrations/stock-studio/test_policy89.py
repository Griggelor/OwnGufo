"""Small synthetic Studio transcript with independent G83 and request totals."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import lookup88parse
import mtp88parse
import policy89


def sample():
    # MTP pays for a second distribution but only submits the first.
    # Two matched histories copy three tokens, with 0 and 3 accepted.
    m, lookup = {}, {}
    line = ("event=nano_mtp88 mode=observe stop=worth limit=7 attempts=2 calls=2 "
            "proposed=1 accepted=1 emitted=2 eos=0 observer_ns=19 rows="
            "1,draw,1,900000,1000000,full,-1,-1,-1,-1,-1,-1,-1|"
            "1,discard,1,240000,900000,base,150000,-1,600000,-1,-1,-1,-1")
    mtp88parse.add(m, mtp88parse.parse(line))
    for copied, accepted in [(0, 1), (1, 0), (1, 3)]:
        fields = dict.fromkeys(lookup88parse.FIELDS, 0)
        fields.update(searched=1, ran_mtp=1-copied, copied=copied, proposed=3 if copied else 1,
                      accepted=accepted, emitted=accepted+1, us=800)
        if copied:
            fields.update(match=12, available=7, gap=1, region=1, sites=1, groups=1,
                          lead=1, recent=1, first_reject=int(accepted == 0))
        line = "event=nano_lookup88 " + " ".join(f"{k}={v}" for k, v in fields.items())
        lookup88parse.add(lookup, lookup88parse.parse(line))
    t = dict(steps=3, rounds=3, calls=2, proposals=7, accepted=4, timed=3,
             targets=3, kept=0, trunk_us=1500, head_us=150)
    g = dict(total=t, by_rows={
        "mtp_2": dict(steps=1, rounds=1, calls=2, proposals=1, accepted=1,
                      timed=1, trunk_us=500, head_us=50),
        "lookup_4": dict(steps=2, rounds=2, calls=0, proposals=6, accepted=3,
                         timed=2, trunk_us=1000, head_us=100)},
        lookup={"12_15_base_3": dict(rounds=2, proposed=6, accepted=3, emitted=5,
                                     ran_mtp=0, trained=0)})
    s = dict(mode="observe", announced="observe", mtp_trace=1, active=0, mx=0, used=0,
             lookup=lookup, mtp=m, invalid=True)
    total = dict(draft_rounds=3, draft_proposed=7, draft_accepted=4, generated_tokens=7,
                 draft_sources=dict(mtp=dict(rounds=1, proposed=1, accepted=1),
                                    lookup=dict(rounds=2, proposed=6, accepted=3)))
    row = dict(total, finish="stop", step="studio_sample", prefix83={
        "mtp_r2_d2_m0_linear_p1_a1": {"rounds": 1},
        "lookup_r4_d0_m0_linear_p3_a0": {"rounds": 1},
        "lookup_r4_d0_m0_linear_p3_a3": {"rounds": 1}})
    return dict(total, generation=88, adapter_revision="G88", requested_context=8192,
                verdict="fail", reasons=["native88_marker"], studio_sample=dict(verified_fields=32),
                native87=g, native88=s, trial88="observe", requests=[row])


def partial():
    r = sample()
    r.update(package_version="G89", verdict="partial", reasons=["trial88_gpu_coverage"])
    s = r["native88"]
    del s["invalid"]
    s.update(gpu_pairs=3, gpu=dict(
        events=3, valid=1, invalid=2, native_invalid=2, reasons={"missing_tail": 2},
        width={"m.r2": dict(n=1, trunk_us=500, head_us=50)}, trunk_us=500, head_us=50,
        excluded_width={"4": dict(n=2, trunk_us=1000, head_us=100)}))
    return r


class Policy(unittest.TestCase):
    def test_partial_and_legacy(self):
        for r, label in ((sample(), "Markerfehler"), (partial(), "Teilprofil")):
            before = json.dumps(r)
            result = policy89.evaluate(r)
            self.assertEqual(json.dumps(r), before)
            self.assertIn(label, result["scope"])
            self.assertFalse(result["automatic_promotion"])
            self.assertEqual(result["candidates"], ["lookup", "worth"])
            self.assertEqual(result["mtp"]["discarded"]["later"]["mean_overlap"], .15)
            self.assertEqual(result["mtp"]["caps"]["next1"], dict(calls_beyond=1, accepted_beyond=0))
            self.assertEqual(result["lookup"]["12_15"]["first_reject"], 1)

    def test_full_profile_and_partial_masquerading_as_full(self):
        r = partial()
        r.update(verdict="pass", reasons=[])
        with self.assertRaises(ValueError):
            policy89.evaluate(r)
        gpu = r["native88"]["gpu"]
        gpu.update(valid=3, invalid=0, native_invalid=0, reasons={}, trunk_us=1500, head_us=150)
        gpu["width"]["m.r4"] = gpu.pop("excluded_width")["4"]
        self.assertIn("bestanden", policy89.evaluate(r)["scope"])

    def test_reach_product_and_rounding(self):
        for ppm,lo,hi in ((240000,1,1),(222222,0,1),(210000,0,0)):
            r = partial()
            m = r["native88"]["mtp"]
            m.clear()
            row = ("event=nano_mtp88 mode=observe stop=worth limit=7 attempts=2 calls=2 "
                   "proposed=1 accepted=1 emitted=2 eos=0 observer_ns=19 rows="
                   "1,draw,1,900000,1000000,full,-1,-1,-1,-1,-1,-1,-1|"
                   f"1,discard,1,{ppm},900000,base,150000,-1,600000,-1,-1,-1,-1")
            mtp88parse.add(m,mtp88parse.parse(row))
            result = policy89.evaluate(r)["mtp"]
            self.assertEqual((result["worth_lower"],result["worth_upper"]),(lo,hi))
            self.assertEqual(result["worth_overlap_sum"],.15*lo)
            next(iter(m["worth89"].values()))["overlap_ppm"] += 1
            with self.assertRaises(ValueError):
                policy89.evaluate(r)
            del m["worth89"]
            with self.assertRaises(ValueError):
                policy89.evaluate(r)

    def test_upper_bound_not_total_discards(self):
        r = sample()
        del r["native88"]["mtp"]["worth89"]
        cal = r["native88"]["mtp"]["calibration"]
        cal["d2_p1"] = cal.pop("d2_p2")
        self.assertEqual(policy89.evaluate(r)["candidates"], ["lookup"])

    def test_corruption(self):
        for path, wrong in (
            ("native87.by_rows.mtp_2.calls", 1), ("native87.lookup.12_15_base_3.accepted", 4),
            ("native88.lookup.hits", 1), ("native88.lookup.searched", 2),
            ("native88.lookup.ran_mtp", 0), ("native88.lookup.bands.12_15.arms.copy.stopped", 2),
            ("native88.lookup.bands.12_15.arms.copy.depth.2.accepted", 2),
            ("native88.lookup.bands.12_15.arms.copy.first_reject.1", 0),
            ("native88.lookup.bands.12_15.arms.copy.width.3", True),
            ("native88.mtp.depth.2.drawn", 1), ("native88.mtp.depth.1.accepted", True),
            ("native88.mtp.discarded.later.overlap_ppm", 600001),
            ("native88.mtp.calibration.d2_p2.valid", 2),
            ("native88.mtp.stops.abort", 1), ("native88.mtp.calls", 1),
            ("draft_sources.mtp.rounds", 2), ("draft_proposed", 8),
            ("studio_sample.verified_fields", 31), ("native88.mode", "check-lookup"),
            ("reasons", ["native88_marker", "timeout"]), ("verdict", "pass"),
        ):
            with self.subTest(path=path):
                r = sample()
                *parts, name = path.split(".")
                obj = r
                for k in parts:
                    obj = obj[k]
                obj[name] = wrong
                with self.assertRaises(ValueError):
                    policy89.evaluate(r)

    def test_wrong_depth_hidden_in_valid_grand_total(self):
        r = sample()
        prefix = r["requests"][0]["prefix83"]
        prefix["lookup_r4_d0_m0_linear_p3_a1"] = prefix.pop("lookup_r4_d0_m0_linear_p3_a0")
        prefix["lookup_r4_d0_m0_linear_p3_a2"] = prefix.pop("lookup_r4_d0_m0_linear_p3_a3")
        with self.assertRaises(ValueError):
            policy89.evaluate(r)

    def test_missing_reject_requires_a_stop(self):
        r = sample()
        b = r["native88"]["lookup"]["bands"]["12_15"]["arms"]["copy"]
        del b["first_reject"]
        b["depth"]["1"].update(rejected=0, reached=1)
        with self.assertRaises(ValueError):
            policy89.evaluate(r)
        b["stopped"] = 1
        self.assertEqual(policy89.evaluate(r)["candidates"], ["worth"])

    def test_reject_broken_partial(self):
        r = partial()
        r["native88"]["gpu"]["excluded_width"]["4"]["n"] -= 1
        with self.assertRaises(ValueError):
            policy89.evaluate(r)

    def test_interactive_and_cli_never_echo_private_data(self):
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(StringIO()) as out:
            path = Path(folder) / "privat abc.json"
            path.write_text(json.dumps(dict(sample(), raw="privat")), encoding="utf-8")
            self.assertEqual(policy89.main(["--check-install"]), 0)
            with patch("builtins.input", return_value=f'"{path}"'):
                self.assertEqual(policy89.main([]), 0)
            self.assertIn("1. lookup", out.getvalue())
            self.assertEqual(policy89.main([str(path), "privat_missing"]), 2)
            path.write_text('{"privat":1,"privat":2}', encoding="utf-8")
            self.assertEqual(policy89.main([str(path)]), 2)
            self.assertNotIn("privat", out.getvalue())


if __name__ == "__main__":
    unittest.main()
