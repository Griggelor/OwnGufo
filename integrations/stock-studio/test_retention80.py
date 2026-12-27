"""Gufo 4da5cd87 log fixtures and counterexamples, no model required."""
import json
import unittest

from retention80 import Retention


def event(action=2, reason=1, purpose=2, rank=3, drop=0, tokens=4096):
    return (f"[INFO] cache schema=component-cache-v1 event=retention action={action} "
            f"reason={reason} tokens={tokens} purpose={purpose} rank={rank} "
            f"unique_bytes_freed={drop} ledger_bytes=204800")


CAPTURE = ("schema=component-cache-v1 event=capture_refused reason=byte_capacity "
           "tokens=1600 bytes=200 budget_bytes=200 site=ram requested_bytes=200 ledger_ram_bytes=180")
BACKING = (" backing_committed_bytes=150 backing_surrendered_bytes=20 backing_lent_bytes=40"
           " backing_capacity_bytes=180 backing_limited=commit_reserve")


def run(*lines):
    monitor = Retention(8192)
    for line in lines:
        monitor.observe(line)
    return monitor.report()


class RetentionTest(unittest.TestCase):
    def test_absence_and_isolation(self):
        monitor = Retention(8192)
        monitor.observe("event=retention_other")
        monitor.observe("event=frontier_capture_refused reason=headroom")
        self.assertEqual(monitor.report(), {"status": "absent", "invalid_rows": 0})
        monitor.observe(event())
        monitor.report()["actions"].clear()
        self.assertEqual(monitor.report()["actions"], {"removed": 1})
        with self.assertRaises(ValueError):
            Retention(True)

    def test_capacity_only(self):
        data = run(event(0, 0), event(3, 8), event(1, 2, 1, 1),
                   event(drop=12), event(2, 2, 0, 0, tokens=8192),
                   *(event(2, reason, drop=100) for reason in (3, 4, 8, 9)))
        self.assertEqual(data["status"], "observed")
        self.assertEqual(data["actions"], dict(admitted=1, touched=1, removed=6, refused=1))
        self.assertEqual(data["removal_reasons"], dict(byte_capacity=1, record_capacity=1,
                         exact_replacement=1, edited_tail=1, explicit=1, shutdown=1))
        self.assertEqual(data["refusal_reasons"], {"record_capacity": 1})
        self.assertEqual(data["capacity_removals"], dict(count=2, max_boundary_tokens=8192,
                         ledger_drop_bytes=12, zero_drop=1, purposes=dict(continuation=1, retry=1),
                         ranks={"3": 1, "0": 1}))
        self.assertNotIn("capacity_removals", run(event(2, 9)))

    def test_policy_refusals(self):
        data = run(event(1, 7, tokens=0), event(1, 6, tokens=0),
                   event(1, 5, 3, 3), event(1, 1, 0, 0))
        self.assertEqual(data["status"], "observed")
        self.assertEqual(data["refusal_reasons"], dict(invalid=1, cancelled=1,
                         capture_failure=1, byte_capacity=1))

    def test_capture_is_not_a_policy_refusal(self):
        disk = CAPTURE.replace("site=ram requested_bytes=200", "site=not_persisted requested_bytes=0")
        off = disk.replace("byte_capacity", "ram_off").replace("budget_bytes=200", "budget_bytes=0")
        over = disk.replace("byte_capacity", "over_budget").replace("budget_bytes=200", "budget_bytes=199")
        data = run(CAPTURE + BACKING, off, over, disk.replace("not_persisted", "disk_step"))
        self.assertEqual(data["status"], "observed")
        self.assertNotIn("actions", data)
        self.assertEqual(data["capture_refused"], dict(
            reasons=dict(byte_capacity=2, ram_off=1, over_budget=1),
            sites=dict(ram=1, not_persisted=2, disk_step=1),
            backing_limits={"commit_reserve": 1}, max_ledger_ram_bytes=180))

    def test_fail_closed_and_no_raw_values(self):
        cases = [event(4), event(3, 1), event(1, 3), event(1, 1, 1, 0), event(0, 0, drop=2),
                 event(rank=4), event(purpose=4), event(tokens=8193), event(tokens=0),
                 event(drop=-1), event(drop=2**64), event(drop="9"*5000), event(drop="１"),
                 event()+" action=1", event().replace("schema=", "bad="), event().rsplit(" ", 1)[0],
                 CAPTURE.replace("site=ram", "site=PRIVATE"), CAPTURE.replace("budget_bytes=200", "budget_bytes=1"),
                 CAPTURE.replace("requested_bytes=200", "requested_bytes=100"),
                 CAPTURE+" backing_limited=none", CAPTURE+BACKING.replace("commit_reserve", "PRIVATE"),
                 CAPTURE+BACKING.replace("lent_bytes=40", "lent_bytes=NaN")]
        for line in cases:
            with self.subTest(line=line[:110]):
                self.assertEqual(run(line), {"status": "invalid", "invalid_rows": 1})
        result = run(event()+" path=PRIVATE", *cases)
        self.assertEqual(result["invalid_rows"], len(cases))
        self.assertEqual(result["actions"], {"removed": 1})
        self.assertNotIn("PRIVATE", json.dumps(result))


if __name__ == "__main__":
    unittest.main()
