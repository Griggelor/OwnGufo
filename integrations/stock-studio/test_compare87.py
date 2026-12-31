"""Real IPv4 loopback, no model, GPU, Windows installation or private files."""
from contextlib import contextmanager, redirect_stdout
from copy import deepcopy
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
from io import StringIO
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import compare87 as c


def studio(long=False):
    count = 128000 if long else 1585
    row = dict(step="studio_long" if long else "studio_sample", cache="miss",
               cached_tokens=0, cache_restore_bytes=0, cache_restore_ms=0, finish="stop",
               prompt_tokens=count, prefill_tokens=count, generated_tokens=400,
               draft_proposed=300, draft_accepted=200, draft_rounds=150,
               prefill_ms=count / 2, prefill_tps=2000., decode_ms=5000., decode_tps=80.,
               ttft_ms=count / 2 + 20, count_ms=1, duration_ms=count / 2 + 5100,
               client_ms=count / 2 + 5200)
    report = dict(generation=87, adapter_revision="G87", requested_context=131072 if long else 8192,
                  verdict="pass", reasons=[], trial87="profile", argmax_original=False, chats=1,
                  temperature=1, requests=[row], run_info=dict(unchanged=True),
                  native87=dict(total=dict(rounds=150, proposals=300, accepted=200,
                                           targets=150, timed=150, steps=150, kept=0, winner=0)),
                  hidden_text="DO_NOT_REPLAY", model="DO_NOT_REPLAY")
    if long:
        # Exercise the actual calibration, including the final tags.
        cal = report["studio_calibration"] = {}
        def synthetic_count(data, timeout):
            text = json.loads(data)["messages"][0]["content"]
            n = sum(line.split()[0] in c.long73.MODES for line in text.splitlines() if line.strip())
            return 500 + n * 16 + len(text.split("Index tags: ")[1].splitlines()[0].split())
        body = c.long73.calibrate(synthetic_count, cal, payload=c.probe70.studio_payload, target=count)
        cal.update(fixture=86, max_tokens=2048)
    else:
        body = c.probe70.studio_payload()
    report["studio_sample"] = dict(seed=85, top_p=1, top_k=0, min_p=.01, presence_penalty=1,
        reasoning_effort="high", max_tokens=2048, verified_fields=32, fixture_digest=hashlib.sha256(body).hexdigest())
    return report, body


def answer(count=1585):
    rows = c.probe70.compare71.RUSH
    content = "\n".join(" ".join(reversed(row.split())) for row in rows)
    msg = dict(role="assistant", content=content, reasoning_content="DO_NOT_STORE")
    return dict(model="nano-local", choices=[dict(finish_reason="stop", message=msg)],
                usage=dict(prompt_tokens=count, completion_tokens=400, cached_tokens=0,
                           total_tokens=count + 400, draft_tokens=300, draft_tokens_accepted=203,
                           gufo=dict(prefill_tokens=count, decode_ms=1., ttft_ms=1., prefill_ms=1.,
                                     cache_hit=False, cache_disk_hit=False, draft_rounds=154)))


@contextmanager
def loopback(reply, status=200, delay=0, advertised=None):
    seen = []
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            seen.append((self.path, self.headers, self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(status)
            if status == 307:
                self.send_header("Location", "/do-not-replay")
            raw = reply if type(reply) is bytes else json.dumps(reply).encode()
            self.send_header("Content-Length", str(len(raw) if advertised is None else advertised))
            self.end_headers()
            time.sleep(delay)
            try:
                self.wfile.write(raw)
            except OSError:
                pass

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        worker = threading.Thread(target=server.serve_forever, args=(.01,), daemon=True)
        worker.start()
        try:
            yield server.server_port, seen
        finally:
            server.shutdown()
            worker.join(2)


class Reference(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "local.json"

    def test_short_and_long_end_to_end(self):
        for long, prefix in [(False, "/v1"), (True, "/api/v1")]:
            report, body = studio(long)
            self.path.write_text(json.dumps(report))
            reply = answer(report["requests"][0]["prompt_tokens"])
            with loopback(reply, delay=.015) as (port, seen), patch.dict(os.environ,
                    {"HTTP_PROXY": "http://127.0.0.1:1", "NO_PROXY": ""}), redirect_stdout(StringIO()):
                args = ["--report", str(self.path), "--port", str(port),
                        "--api-prefix", prefix, "--model", "nano-local"]
                self.assertEqual(c.main(args + (["--long"] if long else [])), 0)
            (url, headers, raw), = seen
            self.assertEqual(url, prefix + "/chat/completions")
            self.assertNotIn("Authorization", headers)
            payload = json.loads(raw)
            self.assertEqual(payload.pop("model"), "nano-local")
            self.assertEqual(json.dumps(dict(model="gufo-nano", **payload)).encode(), body)
            self.assertNotIn(b"DO_NOT_REPLAY", raw)
            result, = self.path.parent.glob("Nano-G87-Referenz-*.json")
            text = result.read_text()
            info = json.loads(text)
            self.assertFalse(info["comparable"])
            self.assertEqual(info["status"], "fields_verified")
            self.assertEqual(info["reference"]["verified_fields"], 32)
            self.assertEqual(info["reference"]["draft_accepted"], 203)
            self.assertIn("context_limit_unknown", info["limitations"])
            for fragment in ("DO_NOT", "nano-local", "messages", "reasoning_content", str(self.path)):
                self.assertNotIn(fragment, text)
            result.unlink()

    def test_reject_before_network(self):
        report, _ = studio(True)
        with patch.object(c, "post") as send:
            for loc, key, wrong in [
                    (("native87", "total"), "timed", 149), ((), "generation", 86), ((), "trial87", "lab"), ((), "verdict", "fail"),
                    (("requests", 0), "cached_tokens", 1), (("requests", 0), "cache", "memory"),
                    (("requests", 0), "decode_tps", 111.), (("run_info",), "unchanged", False),
                    (("studio_calibration",), "rows", 999999), (("studio_calibration",), "tags", 0),
                    (("studio_calibration",), "counts", [1]), (("studio_sample",), "seed", 3),
                    (("studio_sample",), "fixture_digest", "wrong")]:
                with self.subTest(key=key):
                    changed = deepcopy(report)
                    dest = changed
                    for part in loc:
                        dest = dest[part]
                    dest[key] = wrong
                    self.path.write_text(json.dumps(changed))
                    with self.assertRaises(c.Stop):
                        c.run(self.path, 13305, "/v1", "nano", True)
            self.path.write_text(json.dumps(report))
            with self.assertRaises(c.Stop):
                c.run(self.path, 13305, "/v1", "nano", False)
            for args in [(0, "/v1", "nano"), (13305, "//other", "nano"),
                         (13305, "/v1", "http://other"), (13305, "/v1", None)]:
                with self.assertRaises(c.Stop):
                    c.run(self.path, *args, True)
            with patch("builtins.input", return_value="nein"), redirect_stdout(StringIO()):
                self.assertEqual(c.run(self.path, 13305, "/v1", "nano", True, True), 0)
            send.assert_not_called()

    def test_redirect_truncation_duplicate_size_and_failure(self):
        self.path.write_text(json.dumps(studio()[0]))
        for reply, status, size, error in [
                (b"", 307, None, "http_307"), (b"secret", 400, None, "http_400"),
                (b'{"a":1,"a":2}', 200, None, "duplicate_json"), (b"{}", 200, 8, "truncated"),
                (b"", 200, c.LIMIT + 1, "size"), (dict(choices=[]), 200, None, "finish")]:
            with loopback(reply, status, advertised=size) as (port, seen), redirect_stdout(StringIO()):
                with self.assertRaisesRegex(c.Stop, error):
                    c.run(self.path, port, "/v1", "nano", False)
                self.assertEqual(len(seen), 1)
            target, = self.path.parent.glob("Nano-G87-Referenz-*.json")
            self.assertEqual(json.loads(target.read_text())["status"], "failed")
            target.unlink()

    def test_timeout(self):
        with loopback(answer(), delay=.3) as (port, seen):
            with self.assertRaises((OSError, c.Stop, c.http.client.HTTPException)):
                c.post(port, "/v1", b"{}", .15)
            self.assertEqual(len(seen), 1)

    def test_unknowns_and_conflicts(self):
        base = studio()[0]["requests"][0]
        data = answer()
        data.pop("usage")
        out, reasons = c.reference(data, 10, "nano", base)
        self.assertEqual(out, dict(verified_fields=32, client_ms=10))
        self.assertIn("reference_cache_unknown", reasons)
        self.assertIn("model_echo_mismatch", reasons)
        data = answer()
        data["usage"]["gufo"].update(cache_hit=True, prefill_tokens=1584)
        data["usage"]["cached_tokens"] = 1
        self.assertIn("reference_cache_used", c.reference(data, 10, "nano", base)[1])
        for key, wrong in [("prompt_tokens_details", dict(cached_tokens=0)), ("cached_tokens", False),
                           ("draft_tokens_accepted", 400), ("total_tokens", 10)]:
            changed = deepcopy(data)
            changed["usage"][key] = wrong
            with self.assertRaises(c.Stop):
                c.reference(changed, 10, "nano", base)
        data["choices"][0]["message"]["content"] += "0"
        with self.assertRaisesRegex(c.Stop, "answer"):
            c.reference(data, 10, "nano", base)

    def test_interactive_confirmation_and_missing_metrics(self):
        self.path.write_text(json.dumps(studio()[0]))
        reply = answer()
        reply.pop("usage")
        with loopback(reply) as (port, seen), patch("builtins.input", side_effect=[
                f'"{self.path}"', "kurz", str(port), "", "nano-local", "JA"]), redirect_stdout(StringIO()):
            self.assertEqual(c.main([]), 0)
            self.assertEqual(len(seen), 1)
        result, = self.path.parent.glob("Nano-G87-Referenz-*.json")
        info = json.loads(result.read_text())
        self.assertIn("decode_ms_missing", info["limitations"])
        self.assertFalse(info["comparable"])
        self.assertNotIn("decode_tps", info["reference"])

    def test_check_install_offline(self):
        with patch.object(c, "post") as send:
            self.assertEqual(c.main(["--check-install"]), 0)
            send.assert_not_called()
