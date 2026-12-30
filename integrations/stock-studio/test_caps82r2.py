"""Cross-check archived and pending Windows executable identities without a build."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import unittest
from unittest.mock import patch

from lab83 import caps
import test_baseline79 as fixtures

# Independent fixture from G82 run 52568490137. This is also the G82R1 engine.
OLD = "2071dbf0253dcf6fcf12f687ff0d9b853750a69371decc6f9d2c95cf28fc7597"
R2 = "37d22e485f388852c9b2fc10590d6539de376c0898897897d7927ba935cf02f6"
NEW = "c" * 64
PIN = dict(generation=82, native=True, hip_sha256=caps.audit.RUNTIME, exe_sha256=NEW)


def report(revision, engine):
    source = fixtures.HistoricalComparison
    data = fixtures.series(82, source.cases, source.short)
    data["adapter_revision"] = revision
    for run in data["runs"]:
        run["adapter_revision"] = revision
        run["run_info"]["engine"] = engine
    return data


class EngineIdentity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with redirect_stdout(StringIO()):
            fixtures.HistoricalComparison.setUpClass()

    def test_revision_matrix(self):
        for rev, expected in (("G82", OLD), ("G82R1", OLD), ("G82R2", R2), ("G82R3", NEW),
                              ("G82R02", None), ("G82R4", None), ("G81R5", None)):
            for exe in (OLD, R2, NEW):
                with self.subTest(rev=rev, exe=exe), patch.object(caps.audit, "read", return_value=PIN):
                    if expected == exe:
                        result = caps.analyze(report(rev, exe))
                        self.assertTrue(result["text"] and result["image"])
                    else:
                        with self.assertRaises(caps.audit.Invalid):
                            caps.analyze(report(rev, exe))

    def test_pin_transition(self):
        for changes in (dict(generation=82.0), dict(generation=81), dict(native=1),
                        dict(hip_sha256="b"*64), dict(exe_sha256=OLD), dict(exe_sha256=R2),
                        dict(exe_sha256=caps.audit.ENGINE81), dict(exe_sha256="A"*64)):
            pin = dict(PIN, **changes)
            with self.subTest(changes=changes), patch.object(caps.audit, "read", return_value=pin):
                with self.assertRaises(caps.audit.Invalid):
                    caps.analyze(report("G82R3", pin["exe_sha256"]))

    def test_one_wrong_stage(self):
        clean = report("G82R3", NEW)
        with patch.object(caps.audit, "read", return_value=PIN):
            caps.analyze(clean)
            for i in range(5):
                for key in ("engine", "adapter_revision"):
                    data = deepcopy(clean)
                    run = data["runs"][i]
                    if key == "engine":
                        run["run_info"]["engine"] = OLD
                    else:
                        run["adapter_revision"] = "G82R1"
                    with self.subTest(stage=i, key=key), self.assertRaises(caps.audit.Invalid):
                        caps.analyze(data)

    def test_comparison_uses_the_same_revision_as_screening(self):
        diff = caps.audit
        base = fixtures.HistoricalComparison
        prior = fixtures.series(81, base.cases, base.short)
        for rev, digest in (("G82", OLD), ("G82R1", OLD), ("G82R2", R2), ("G82R3", NEW)):
            with self.subTest(rev=rev), patch.object(diff, "read", return_value=PIN) as read:
                correct = report(rev, digest)
                self.assertEqual(diff.compare(prior, correct)["image"]["status"], "paired")
                if rev == "G82R3":
                    read.assert_called_once_with(diff.ROOT/"engine67.json")
                else:
                    read.assert_not_called()
                wrong = NEW if digest == OLD else OLD
                with self.assertRaisesRegex(diff.Invalid, "identity"):
                    diff.compare(prior, report(rev, wrong))
                with self.assertRaisesRegex(diff.Invalid, "engine_pin"):
                    diff.compare(prior, correct, dict(PIN, exe_sha256=wrong))
        with self.assertRaisesRegex(diff.Invalid, "generation_pair"):
            diff.compare(report("G82R2", R2), report("G82R3", NEW))
        with self.assertRaisesRegex(diff.Invalid, "revision"):
            diff.compare(prior, report("G82R4", NEW), PIN)
