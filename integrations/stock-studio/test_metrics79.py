"""Inject contradictions into serialized G79 sessions, including interrupted requests."""
import json
import re
import unittest

import field70
import metrics79
from test_evidence73 import COUNT, DRAFTS, run73, run79


def measured(lines=None):
    out = []
    for line in (run79() if lines is None else lines):
        if line == DRAFTS[0]:
            out.append("event=nano_index79 mode=dense tile=2 rows=1 stage=submitted")
        if line in DRAFTS:
            source, p, a = re.search(r"source=(\w+) proposed=(\d+) accepted=(\d+)", line).groups()
            n = int(p) + 1
            depth = 0 if source in ("lookup", "guided") else int(p)
            line = re.sub(r" us=\d+ ", " us=20 ", line)
            out.append(f"event=nano_cost79 source={source} proposed={p} accepted={a} rows={n} "
                       f"depth={depth} draft_us={depth*2} wait_us={depth} verify_us=7 round_us=20 "
                       f"mode=0 direct={depth if source == 'mtp' else 0} inline_ids=1 private=SECRET")
        out.append(line)
    return out


def interrupted():
    lines = run79()
    start = next(i for i,s in enumerate(lines) if "event=adapter_input" in s)
    ready = next(i for i,s in enumerate(lines) if "event=memory_window phase=ready" in s)
    # Consecutive chat samples in the same window, half a second in total.
    old = lines[start:ready]
    recovery = [s.replace("100500", "100720").replace("100505", "100730") for s in old]
    lines = [s + (" checkpoint_bytes=off" if "event=memory_plan" in s else
                  " disk_cache=off" if "event=load_completed" in s else "") for s in lines]
    lines[start+2] = lines[start+2].replace("input_tokens=42", "input_tokens=6001")
    return (lines[:start] + ["G79 event=adapter_input unix_ms=100260 route=v1_chat_completions_input_tokens bytes=10", COUNT] +
            lines[start:start+2] + [COUNT] + lines[start+2:ready+3] + [
        "G79 event=adapter_cancel phase=before_headers shutdown=1",
        "G79 event=chat_end unix_ms=100690",
        "event=completed method=POST path=/v1/chat/completions status=499 outcome=disconnected "
        "finish=cancelled generated_tokens=0",
        *recovery[:2], COUNT, *recovery[2:], lines[ready+1].replace("100510", "100760").replace("samples=3", "samples=4")
    ] + lines[ready+2:])


class Evidence79(unittest.TestCase):
    def test_scoped_profile(self):
        report = field70.evaluate(measured(), measure=True)
        self.assertEqual(report["verdict"], "pass", report["reasons"])
        self.assertEqual(report["index_first_dispatch"], {"dense_2": 1})
        self.assertNotIn("SECRET", json.dumps(report))
        profile, = metrics79.summarize(report)
        self.assertEqual(profile["status"], "matched")
        cell = profile["cells"]["mtp_r4_d3_m0"]
        self.assertEqual((cell["inline_rounds"], cell["rounds"], cell["direct_inputs"]), (2, 2, 6))
        self.assertEqual((cell["wait_pct"], cell["accepted_per_round"]), (15, 0.5))
        self.assertEqual(metrics79.summarize(dict(report, verdict="fail"))[0]["status"], "excluded")
        self.assertEqual(metrics79.summarize(field70.evaluate(run79()))[0]["status"], "absent")
        partial = measured()
        partial.pop(next(i for i,s in enumerate(partial) if "event=nano_cost79" in s))
        self.assertEqual(metrics79.summarize(field70.evaluate(partial))[0]["status"], "partial")

    def test_same_request_anchor_and_source_coverage(self):
        def profile(lines):
            return metrics79.summarize(field70.evaluate(lines, measure=True))[0]
        zero = ("event=nano_cost79 source=tree proposed=0 accepted=0 rows=1 depth=1 draft_us=1 "
                "wait_us=1 verify_us=5 round_us=7 mode=0 direct=0 inline_ids=1")
        lines = measured()
        k = "tree_r6_d5_m0"
        self.assertIsNone(profile(lines)["cells"][k]["observed_factor"])
        pos = next(i for i,s in enumerate(lines) if "event=nano_cost79" in s)
        lines.insert(pos,zero)
        cell = profile(lines)["cells"][k]
        self.assertEqual((cell["reference_factor"],cell["observed_factor"],cell["reference_rounds"]),
                         (1.568,1.4,1))
        lines[pos+1] = lines[pos+1].replace("source=tree", "source=mtp")
        self.assertEqual(profile(lines)["status"], "partial")
        self.assertNotIn("reference_factor", profile(lines)["cells"]["mtp_r6_d5_m0"])

    def test_corruption(self):
        raw = "\n".join(measured())
        for old, new, code in (
                ("mode=dense", "mode=filtered", "index_marker"),
                ("tile=2", "tile=8", "index_marker"),
                ("identity_rows=0", "identity_rows=21", "prefill_marker"),
                ("identity_rows=0", "", "prefill_marker"),
                ("inline_ids=1", "inline_ids=2", "verify_cost_marker"),
                ("inline_ids=1", "inline_ids=0 inline_ids=1", "duplicate_field"),
                ("wait_us=5", "wait_us=11", "verify_cost_marker"),
                ("round_us=20", "round_us=16", "verify_cost_marker"),
                ("rows=6 depth=5", "rows=9 depth=5", "verify_cost_marker"),
                ("direct=3", "direct=4", "verify_cost_marker"),
                ("rows=6 depth=5", "rows=1 depth=5", "verify_cost_marker"),
                ("mode=0 direct=0", "mode=0 direct=1", "verify_cost_marker"),
                ("mode=0 direct=0", "mode=1 direct=0", "verify_cost_marker"),
                ("accepted=2 rows", "accepted=6 rows", "verify_cost_marker"),
                ("status=verified", "status=mismatch", "loaded_hip"),
                ("a"*64, "a"*63, "loaded_hip")):
            with self.subTest(old=old, new=new):
                self.assertIn(old, raw)
                r = field70.evaluate(raw.replace(old,new,1).splitlines(), measure=True)
                self.assertIn(code, r["reasons"])
        for event, code in (("nano_index79", "index_marker"), ("hip_module", "loaded_hip")):
            lines = measured()
            i = next(i for i,s in enumerate(lines) if "event="+event in s)
            lines.insert(i, lines[i])
            self.assertIn(code, field70.evaluate(lines, measure=True)["reasons"])
        lines = [s for s in measured() if "event=hip_module" not in s]
        self.assertIn("loaded_hip", field70.evaluate(lines, measure=True)["reasons"])

    def test_scope_and_widths(self):
        line = next(s for s in measured() if "event=nano_cost79" in s)
        self.assertIn("native_order", field70.evaluate(run79()+[line])["reasons"])
        self.assertIn("native_generation", field70.evaluate(run73()+[line])["reasons"])
        for n in range(1,9):
            with self.subTest(n=n):
                chat, count, failed = {}, {}, set()
                metrics79.record("nano_cost79", dict(source="tree", proposed=str(n-1), accepted="0", rows=str(n),
                                 depth="0", draft_us="0", wait_us="0", verify_us="20",
                                 round_us="21", mode="0", direct="0", inline_ids="1"), chat, count, failed)
                self.assertFalse(failed)
                self.assertEqual(count,chat)
                self.assertIn(f"tree_r{n}_d0_m0", count["verify_costs"])

    def test_branch_and_forced_tree(self):
        for n, mode, depth, proposed, valid in ((4, 1, 2, 2, True), (4, 2, 3, 2, True),
                (4, 1, 2, 3, False), (4, 2, 1, 2, False), (8, 0, 0, 7, True), (1, 0, 5, 0, True)):
            chat, count, failed = {}, {}, set()
            metrics79.record("nano_cost79", dict(source="tree", proposed=str(proposed), accepted="0", rows=str(n),
                             depth=str(depth), draft_us="0", wait_us="0", verify_us="20",
                             round_us="21", mode=str(mode), direct="0", inline_ids="1"), chat, count, failed)
            self.assertEqual(not failed, valid)

    def test_cancel_then_recover(self):
        def evaluate(lines):
            return field70.evaluate(lines, measure=True, cancel_index=0, prefill_cancel=True, calibration=1)
        r = evaluate(interrupted())
        self.assertEqual(r["verdict"],"pass", r["reasons"])
        self.assertEqual([x["finish"] for x in r["requests"]], ["cancelled", "stop"])
        raw = "\n".join(interrupted())
        for old,new in (("input_tokens=6001", "input_tokens=6000"), ("shutdown=1","shutdown=0"), ("before_headers","body"),
                        ("generated_tokens=0","generated_tokens=1"), ("generated_tokens=0",""),
                        ("generated_tokens=0","generated_tokens=0 draft_rounds=1"),
                        ("status=499","status=503"),("finish=cancelled","finish=stop")):
            with self.subTest(new=new):
                self.assertNotEqual(evaluate(raw.replace(old,new,1).splitlines())["verdict"], "pass")
        self.assertNotEqual(field70.evaluate(interrupted())["verdict"], "pass")


class HipReadiness(unittest.TestCase):
    def test_field_requires_verification_before_admission(self):
        import bridge
        from unittest.mock import Mock, patch
        proc = Mock()
        proc.poll.return_value = None
        for field, mode, n, fail in ((True, "missing", 3, True), (True, "unavailable", 3, True),
                                    (True, "late", 2, False), (True, "multiple", 1, True),
                                    (False, "missing", 1, False), (False, "mismatch", 1, True)):
            code = dict(status=mode, match=False, sha256="")
            results = [code]*n
            if mode == "late":
                results = [dict(code, status="unavailable"), dict(status="verified", match=True, sha256="f"*64)]
            with self.subTest(field=field, mode=mode), patch("hip79.loaded", side_effect=results) as read, \
                    patch.object(bridge, "note") as note, patch("time.sleep"):
                if fail:
                    with self.assertRaises(bridge.EngineMismatch):
                        bridge.check_loaded_hip(proc, None, field=field)
                else:
                    bridge.check_loaded_hip(proc, None, field=field)
                self.assertEqual(read.call_count, n)
                note.assert_called_once()


if __name__ == "__main__":
    unittest.main()
