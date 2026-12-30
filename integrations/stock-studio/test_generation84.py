"""G84 machine evidence, redaction and adjacent identity checks."""
from copy import deepcopy
import http.client
from contextlib import closing
import tempfile
import unittest

import bridge
import field70
import test_control85 as controls
from checks import compare79, field64
from test_evidence73 import run83, run84


class Native84(unittest.TestCase):
    def test_scoped_counts(self):
        lines = ["event=nano_decode84 action=shorter proposed=2 accepted=1",
                 "event=nano_decode84 action=longer proposed=3 accepted=3",
                 "event=nano_decode84 action=copy proposed=7 accepted=1"]
        summary = field64.summarize(lines * 2)["native84"]
        self.assertEqual(summary["copy"], dict(rounds=2, proposed=14, accepted=2))
        report = field70.evaluate(run84() + lines * 2, measure=True)
        self.assertEqual(report["verdict"], "pass", report["reasons"])
        self.assertEqual(report["native84"], summary)
        self.assertIn("mixed_session", field70.evaluate(run83()+lines, measure=True)["reasons"])
        for bad in (lines[0] + " private=SECRET", lines[0] + " accepted=1",
                    lines[0].replace("=1", "=3"), lines[2].replace("=7", "=8"),
                    lines[2].replace("=7", "=3"), lines[1].replace("longer","SECRET")):
            out = field64.summarize([bad])
            self.assertNotIn("SECRET", str(out))
            self.assertEqual(out["native84"], dict(scope="log", invalid=1))
            self.assertIn("nano_decode84", field70.evaluate(run84()+[bad], measure=True)["reasons"])

    def test_standalone_filter(self):
        raw = ("event=nano_filter80 stage=checked rows=512 enabled=1 groups=8 submitted=8 "
               "checks=8 overflows=2 rejected=0 reads84=2 selective84=1 retained84=500")
        value = field64.summarize([raw])["nano_native"]
        self.assertEqual(value["filter80"]["grouped"]["retained84"], 500)
        for bad in (raw.rsplit(" ", 1)[0], raw.replace("500","512"), raw.replace("reads84=2","reads84=3")):
            self.assertIn("filter80_marker", field64.summarize([bad])["nano_native"]["issues"])

    def test_paired(self):
        from test_baseline79 import HistoricalComparison as H, series
        H.setUpClass()
        ref, now = (series(g, H.cases, H.short) for g in (83, 84))
        pin = dict(generation=84, exe_sha256=compare79.ENGINE84, native=True, hip_sha256=compare79.RUNTIME)
        out = compare79.compare(ref, now, pin)
        for key in ("image", "text"):
            self.assertEqual(out[key]["status"], "paired")
            self.assertEqual(out[key]["metrics"]["prefill_ms"]["g84_minus_g83"], 0)
            self.assertIn("reads84", out[key]["filter80"])
        for bad in (dict(pin, exe_sha256=compare79.ENGINE83), dict(pin, native=False)):
            with self.assertRaises(compare79.Invalid):
                compare79.compare(ref, now, bad)
        for field in ("reads84", "retained84", "selective84"):
            mixed = deepcopy(now)
            mixed["runs"][3]["requests"][0]["filter80"].pop(field)
            with self.assertRaises(compare79.Invalid):
                compare79.compare(ref, mixed, pin)


class Studio84(unittest.TestCase):
    render = controls.ControlProbeTests.render
    post = controls.ControlProbeTests.post
    probe = controls.ControlProbeTests.probe

    def test_single_digest_with_real_bridge(self):
        with tempfile.TemporaryFile() as logs:
            with controls.launch(capture=logs) as port, closing(http.client.HTTPConnection(bridge.HOST, port, timeout=5)) as conn:
                changed = dict(controls.PROBE, content="a \n[SECRET]")
                for body in (controls.PROBE, controls.PROBE, changed, controls.PROBE):
                    self.render(conn, 45)
                    self.probe(conn, True, body)
                    self.assertEqual(self.post(conn, "/tokenize", controls.ASK, 200, False)["input_tokens"], 7381)
                self.probe(conn, False)
                self.post(conn, "/tokenize", controls.ASK, 400, False)
            logs.seek(0)
            notes = logs.read().decode().splitlines()
        self.assertNotIn("SECRET", str(notes))
        self.assertEqual(field64.summarize(notes)["studio84"], dict(scope="log",
                         probe_native=3, probe_cached=1, token_control_400=1, token_add_special_400=1))

    def test_no_unknown_data_or_unrelated_errors(self):
        error = dict(code="invalid_request", type="invalid_request_error",
                     message="'parse_special' is supported only as true")
        self.assertTrue(bridge.static_probe84(dict(error=error)))
        self.assertTrue(bridge.static_probe84(dict(error=dict(error, param=None))))
        for bad in (dict(error=error, detail="SECRET"), dict(error=dict(error, param="SECRET")),
                    dict(error=dict(error, code="other")), [], None):
            self.assertFalse(bridge.static_probe84(bad))
        report = field64.summarize(["event=media_skip84 reason=SECRET",
                                    "event=studio_token84 kind=other result=200 private=SECRET",
                                    "event=studio_probe84 source=cached source=native"])
        self.assertEqual(report["studio84"], dict(scope="log", invalid=3))
        self.assertNotIn("SECRET", str(report))
