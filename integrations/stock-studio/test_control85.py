"""Studio 2a8a0417 control-token discovery over the real adapter socket."""
from contextlib import closing
import http.client
import json
import tempfile
import unittest

from test_bridge import AUTH, BODY, b, fetch, launch


ASK = {"content": "stock ☀ <image>", "add_special": True}
PROBE = {"content": "a \n<s>a \n[INST]", "add_special": False,
         "parse_special": False, "with_pieces": True}


class ControlProbeTests(unittest.TestCase):
    def post(self, conn, path, body, status, keep, headers=AUTH):
        conn.request("POST", path, b.encode(body), headers)
        res = conn.getresponse()
        data = json.loads(res.read())
        self.assertEqual(res.status, status)
        self.assertEqual(res.getheader("Connection"), "keep-alive" if keep else "close")
        return data

    def render(self, conn, seed=47):
        data = self.post(conn, "/apply-template", dict(BODY, seed=seed, reasoning={"effort": "max"}), 200, True)
        self.assertEqual(data, {"prompt": ASK["content"]})

    def probe(self, conn, keep, body=PROBE):
        data = self.post(conn, "/tokenize", body, 400, keep)
        self.assertEqual(data["error"]["code"], "invalid_request")
        self.assertEqual(data["error"]["message"], "'parse_special' is supported only as true")

    def test_control_then_image_count(self):
        with launch() as port, closing(http.client.HTTPConnection(b.HOST, port, timeout=5)) as conn:
            for seed, count, text in ((47, 130000, PROBE["content"]), (45, 7381, "a \n[IMG]")):
                self.render(conn, seed)
                original = conn.sock
                self.probe(conn, True, dict(PROBE, content=text))
                self.assertIs(conn.sock, original)
                self.assertEqual(fetch(port, "/tokenize", ASK)[0], 400)
                result = self.post(conn, "/tokenize", ASK, 200, False)
                self.assertEqual(result, {"input_tokens": count, "studio_count_only": True,
                                          "tokens": [None] * count})
                self.assertEqual(fetch(port, "/tokenize", ASK)[0], 400)

    def test_probe_is_single_use_and_bound_to_prompt(self):
        with launch() as port, closing(http.client.HTTPConnection(b.HOST, port, timeout=5)) as conn:
            for other in (PROBE, dict(ASK, content=ASK["content"] + " "), dict(ASK, parse_special=True)):
                with self.subTest(other=other):
                    self.render(conn)
                    self.probe(conn, True)
                    self.post(conn, "/tokenize", other, 400, False)
                    self.assertEqual(fetch(port, "/tokenize", ASK)[0], 400)
            self.render(conn)
            self.probe(conn, True)
            self.post(conn, "/tokenize", ASK, 401, False, headers={})
            self.assertEqual(fetch(port, "/tokenize", ASK)[0], 400)

    def test_unrelated_tokenize_cannot_extend_pair(self):
        with launch() as port, closing(http.client.HTTPConnection(b.HOST, port, timeout=5)) as conn:
            self.probe(conn, False)
            self.render(conn)
            self.post(conn, "/tokenize", PROBE, 400, False, headers=dict(AUTH, Connection="close"))
            self.assertEqual(fetch(port, "/tokenize", ASK)[0], 400)
            for change in ({"content": "other"}, {"content": "a \n<s>extra"}, {"content": "a \n[]"},
                           {"add_special": 0}, {"with_pieces": 1}, {"extra": True}):
                with self.subTest(change=change):
                    self.render(conn)
                    self.probe(conn, False, dict(PROBE, **change))
                    self.assertEqual(fetch(port, "/tokenize", ASK)[0], 400)

    def test_canonical_and_fallback_over_http(self):
        with tempfile.TemporaryFile() as log:
            with launch(capture=log) as port, closing(http.client.HTTPConnection(b.HOST, port, timeout=5)) as conn:
                for raw in (b.encode(ASK), json.dumps(ASK).encode()):
                    self.render(conn)
                    self.probe(conn, True)
                    conn.request("POST", "/tokenize", raw, AUTH)
                    res = conn.getresponse()
                    self.assertEqual(res.status, 200)
                    self.assertEqual(json.loads(res.read())["input_tokens"], 130000)
            log.seek(0)
            output = log.read()
            self.assertEqual(output.count(b"event=studio_pair85 match=wire"), 1)
            self.assertEqual(output.count(b"event=studio_pair85 match=parsed"), 1)
            self.assertNotIn(b"<image>", output)
            self.assertNotIn(b"[INST]", output)

    def test_slow_ordinary_body_can_outlive_pair(self):
        import time
        with launch() as port, closing(http.client.HTTPConnection(b.HOST, port, timeout=12)) as conn:
            self.render(conn)
            raw = b.encode(dict(content="ordinary", add_special=False))
            conn.putrequest("POST", "/tokenize")
            conn.putheader("Authorization", AUTH["Authorization"])
            conn.putheader("Content-Length", str(len(raw)))
            conn.endheaders()
            time.sleep(5.3)
            conn.send(raw)
            res = conn.getresponse()
            self.assertEqual(res.status, 200)
            self.assertEqual(json.loads(res.read())["tokens"], [1])
            self.assertEqual(res.getheader("Connection"), "close")

    def test_new_template_replaces_first_pair(self):
        with launch() as port, closing(http.client.HTTPConnection(b.HOST, port, timeout=5)) as conn:
            self.render(conn, seed=45)
            original = conn.sock
            self.probe(conn, True)
            self.render(conn, seed=47)
            self.probe(conn, True)
            self.assertIs(conn.sock, original)
            result = self.post(conn, "/tokenize", ASK, 200, False)
            self.assertEqual(result["input_tokens"], 130000)
