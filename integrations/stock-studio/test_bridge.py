from contextlib import contextmanager
import http.client
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

import bridge as b
import gufo_model as g
from vision_fixture import write_projector

HERE = Path(__file__).parent.resolve()
TOKEN = "temporary-synthetic-test"
AUTH = {"Authorization": "Bearer " + TOKEN}
ARGS = {"config": {"state": "Über\n{{ a - b }}\n\"W\"\\x", "flags": [False, 3]}}
TOOLS = [{"type": "function", "function": {"name": "mock-update", "parameters": {"type": "object"}}}]
BODY = {"messages": [
    {"role": "user", "content": [{"type": "image_url", "image_url": {"url": "data:image/png;base64,AA=="}}]},
    {"role": "assistant", "tool_calls": [{"id": "test-id", "type": "function",
     "function": {"name": "mock-update", "arguments": json.dumps(ARGS, ensure_ascii=False)}}]},
    {"role": "tool", "tool_call_id": "test-id", "content": "ok"}],
    "tools": TOOLS, "tool_choice": "auto", "top_p": 1.0, "min_p": 0.005, "temperature": 1,
    "return_progress": True, "stream_options": {"include_usage": True}}


def fetch(port, path, body=None, headers=AUTH):
    conn = http.client.HTTPConnection(b.HOST, port, timeout=5)
    try:
        conn.request("GET" if body is None else "POST", path,
                     None if body is None else b.encode(body), headers)
        res = conn.getresponse()
        return res.status, res.read()
    finally:
        conn.close()


@contextmanager
def launch(direct=False, via_env=False, profile=g.PROFILES[0], exiting=False, capture=None, text_only=False):
    packed = os.environ.get("TEST_G63_PACKED")
    with tempfile.TemporaryDirectory(prefix="G63 local ") as tmp:
        base = Path(tmp)
        port_reservation = socket.socket()
        port_reservation.bind((b.HOST, 0))
        port = port_reservation.getsockname()[1]
        key = base / "key"
        key.write_text(TOKEN, encoding="utf-8")
        pieces = [profile.first.replace("00001", f"{i:05d}") for i in
                  range(1, (4 if profile.name == "gufo-flash-next" else 2) + 1)]
        for file in (*pieces, profile.dflash or profile.mtp, g.MMPROJ):
            (base / file).write_bytes(b"GGUF")
        write_projector(base / g.MMPROJ, nano=profile == g.PROFILES[0])
        supplied = base / g.MMPROJ
        if not direct and not via_env:
            supplied = base / "mmproj-F16.gguf"
            write_projector(supplied, nano=profile == g.PROFILES[0], dtype=1)
        if packed:
            cmd = [str(Path(packed) / ("Gufo-Direct.exe" if direct else "llama-server.exe"))]
        else:
            # Exercise the actual process manager with a synthetic child on Linux and Windows.
            (base / "gufo.exe").touch()
            code = ("import sys,pathlib; sys.path.insert(0,sys.argv[1]); import bridge as b;"
                    "orig=b.command; b.command=lambda *a:[sys.executable,sys.argv[2]]+orig(*a)[1:];")
            if exiting:
                # Delay the final downstream write beyond serve_forever's poll interval.
                # The packaged Windows probe runs unmodified against the same exiting child.
                code += """
read1 = b.http.client.HTTPResponse.read1
def slow_read(res, size):
    data = read1(res, size)
    if res.getheader("X-Request-ID") == "fake-76" and data and not getattr(res, "held", False):
        res.held = True
        b.time.sleep(1)
    return data
b.http.client.HTTPResponse.read1 = slow_read
"""
            code += ("\ntry: sys.exit(b.main(sys.argv[4:],pathlib.Path(sys.argv[3])))"
                     "\nexcept KeyboardInterrupt: sys.exit(130)")
            cmd = [sys.executable, "-c", code, str(HERE), str(HERE / "fake_backend.py"), str(base)]
            if direct:
                cmd.append("--direct")
        cmd.extend(["-m", str(base / profile.first), "--port", str(port), "--parallel", "1",
                    "-c", "262144", "--fit", "off", "-ngl", "-1",
                    "--batch-size", "2048", "--ubatch-size", "512"])
        if profile == g.PROFILES[0] and not via_env:
            from test_launch_args import metadata
            (base / profile.first).write_bytes(metadata(b"nemochonk", 40))
            cmd[cmd.index("-ngl") + 1] = "41"
            cmd.extend(["--no-mmap", "--gufo-native-loading"])
        if not direct:
            cmd.append("--spec-default")
        cmd.extend(["--no-mmproj-auto"] if text_only else ["--mmproj", str(supplied)])
        if profile == g.PROFILES[0]:
            cmd.extend(["--alias", "test-text" if text_only else "test-nano"])
        env = os.environ.copy()
        env.pop("LLAMA_API_KEY", None)
        if via_env:
            cmd.extend(["--chat-template-kwargs", json.dumps({"enable_thinking": True, "preserve_thinking": False})])
            env["LLAMA_API_KEY"] = TOKEN
        elif not direct:
            cmd.extend(["--api-key-file", str(key)])
        port_reservation.close()
        proc = subprocess.Popen(cmd, cwd=base, env=env, stderr=capture)
        try:
            for _ in range(160):
                if proc.poll() is not None:
                    raise AssertionError(f"Child failed {proc.returncode}")
                try:
                    if fetch(port, "/ready" if direct else "/health", headers={})[0] == 200:
                        break
                except OSError:
                    pass
                time.sleep(.05)
            else:
                raise AssertionError("Startup timeout")
            yield port
            if exiting and proc.wait(timeout=8) != 0:
                raise AssertionError(f"Unexpected exit {proc.returncode}")
        finally:
            if proc.poll() is None:
                if os.name == "nt":
                    proc.kill()
                else:
                    proc.send_signal(__import__("signal").SIGINT)
            proc.wait(timeout=10)
        for _ in range(100):
            with socket.socket() as sock:
                if sock.connect_ex((b.HOST, port)):
                    break
            time.sleep(.05)
        else:
            raise AssertionError("Listener survived shutdown")


class BridgeTests(unittest.TestCase):
    def test_studio_auto(self):
        args = ["--port", "9011"]
        self.assertIn("--spec-default", b.HELP)
        self.assertNotIn("--spec-type", b.HELP)
        self.assertFalse(b.parse(args).spec_default)
        for auto in [["--spec-default", "--mmproj", "first.gguf"], ["--mmproj", "first.gguf", "--spec-default"]]:
            parsed = b.parse(args + auto)
            self.assertTrue(parsed.spec_default)
            self.assertEqual(parsed.mmproj, "first.gguf")
        for extra in [["--spec-default=false"], ["--spec-default", "off"], ["--spec-type", "ngram-simple"],
                      ["--direct", "--chat-template-kwargs", '{"enable_thinking":true}']]:
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                b.parse(args + extra)
        with self.assertRaises(ValueError) as caught:
            b.parse(args + ["--unknown=redacted", "--other", "private-value"])
        self.assertIn("Unsupported Studio argument", str(caught.exception))
        self.assertNotIn("--other", str(caught.exception))
        self.assertNotIn("--unknown", str(caught.exception))
        self.assertNotIn("redacted", str(caught.exception))
        self.assertNotIn("private-value", str(caught.exception))

    def test_thinking_options(self):
        args = ["--port", "9011", "--chat-template-kwargs"]
        for invalid in ['{', '[]', '{"tools":[]}', '{"enable_thinking":1}', '{"preserve_thinking":null}',
                        '{"reasoning_effort":"weird"}', '{"enable_thinking":true,"enable_thinking":false}']:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                b.parse(args + [invalid])
        defaults = {"reasoning_effort": "high", "preserve_thinking": True}
        self.assertEqual(b.parse(args + [json.dumps(defaults)]).chat_template_kwargs, defaults)
        for path in (b.CHAT, b.COUNT, "/apply-template"):
            for extra in ({"reasoning_effort": "none"}, {"thinking": {"type": "disabled"}},
                          {"chat_template_kwargs": {"enable_thinking": False}}):
                request = dict(BODY, **extra)
                actual = json.loads(b.translate(path, b.encode(request), defaults))
                expected = dict(request, chat_template_kwargs=dict({"preserve_thinking": True},
                                **request.get("chat_template_kwargs", {})))
                self.assertEqual(actual, expected)
            self.assertEqual(json.loads(b.translate(path, b.encode(BODY), defaults)),
                             dict(BODY, chat_template_kwargs=defaults))
        self.assertEqual(defaults, {"reasoning_effort": "high", "preserve_thinking": True})
        self.assertEqual(b.translate("/tokenize", b"raw", defaults), b"raw")

    def test_bad_launch(self):
        for args in (["--parallel", "2"], ["--host", "0.0.0.0"], ["--nonsense"],
                     ["-ngl", "0"], ["--no-mmproj-auto"], ["-c", "-42"]):
            with self.subTest(args=args), self.assertRaises(ValueError):
                b.parse(["--port", "9011"] + args)
        with patch.dict(os.environ, {}, clear=True), self.assertRaises(ValueError):
            b.get_key(b.parse(["--port", "9011"]))

    def test_readiness(self):
        service = type("Service", (), {"args": b.parse(["--port", "1234", "--alias", "nano"])})
        for alias, ctx, modes in [("bad", 262144, ["text", "image"]), ("nano", 8192, ["text", "image"]),
                                  ("nano", 262144, ["text"])]:
            row = {"id": alias, "context_length": ctx, "architecture": {"input_modalities": modes}}
            with patch.object(b, "request_json", side_effect=[(200, {"status": "ready"}), (200, {"data": [row]})]):
                self.assertFalse(b.ready(service))

    def test_translation(self):
        for payload in [b'{"tools":[],"tools":[]}', b'{"logit_bias":{"3":-100}}',
                        b'{"repeat_penalty":1,"repetition_penalty":1.5}', b'{"continue_final_message":true}']:
            with self.assertRaises(ValueError):
                b.translate(b.CHAT, payload)
        info = dict(BODY, verbose=True, timings_per_token=True, response_fields=["id_slot"],
                    repetition_penalty=1.1, chat_template_kwargs={"tools": TOOLS, "enable_thinking": True})
        expected = dict(BODY, repeat_penalty=1.1, chat_template_kwargs={"enable_thinking": True})
        self.assertEqual(json.loads(b.translate(b.CHAT, b.encode(info))), expected)

    def test_text_only_strict_launch(self):
        import budget67
        from test_g66 import Launch
        from test_g69 import OK
        case = Launch()
        case.setUp()
        self.addCleanup(case.doCleanups)
        (case.root / g.MMPROJ).unlink()
        with patch.object(budget67, "_snapshot", return_value=OK):
            self.assertEqual(case.launch(b.NATIVE81, ["--no-mmproj-auto"]), 0)
        args, env, cmd = case.started[0]
        self.assertTrue(args.memory_guard and args.strict_vram)
        self.assertFalse(args.vision)
        self.assertEqual(env["OWNGUFO_STRICT_VRAM"], "1")
        self.assertNotIn("--mmproj", cmd)
        self.assertIn("--no-download", cmd)
        self.assertIn("--stream-experts=false", cmd)
        self.assertIn("--mtp-model", cmd)
        self.assertIn("vision_bytes=0", case.logs.getvalue())

    def test_text_only_contract(self):
        args = b.parse(["--port", "9011", "--alias", "nano"])
        args.vision = False
        service = type("Service", (), {"args": args})
        for inputs, enabled in ((["text", "image"], False), (["text"], True), (["text"], 0)):
            row = {"id": "nano", "context_length": 262144, "architecture": {"input_modalities": inputs}}
            props = {"total_slots": 1, "model_alias": "nano", "modalities": {"vision": enabled},
                     "default_generation_settings": {"n_ctx": 262144}}
            with patch.object(b, "request_json", side_effect=[(200, {"status": "ready"}),
                                                             (200, {"data": [row]}), (200, props)]):
                self.assertFalse(b.ready(service))

    def test_text_only_components(self):
        import budget67
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for profile in g.PROFILES:
                for i in range(1, 5 if profile == g.PROFILES[1] else 3):
                    (root / profile.first.replace("00001", f"{i:05d}")).write_bytes(b"GGUF")
                (root / (profile.mtp or profile.dflash)).write_bytes(b"GGUFx")
                if profile != g.PROFILES[0]:
                    with self.assertRaisesRegex(ValueError, "Nano"):
                        g.resolve(root / profile.first, studio=True, no_mmproj_auto=True)
            model = root / g.MODEL
            parts = g.resolve(model, studio=True, no_mmproj_auto=True)
            plan = budget67.offline_fields(parts, 262144)
            self.assertEqual((plan["vision_bytes"], plan["files_bytes"], plan["draft_bytes"]), (0, 13, 5))
            self.assertEqual(plan["gpu_est_bytes"], 77746 << 20)
            with self.assertRaisesRegex(ValueError, "Missing vision"):
                g.resolve(model, studio=True)
            with self.assertRaisesRegex(ValueError, "Studio"):
                g.resolve(model, no_mmproj_auto=True)
            write_projector(root / g.MMPROJ)
            write_projector(root / "mmproj-F16.gguf", dtype=1)
            for name in (g.MMPROJ, "mmproj-F16.gguf"):
                parts = g.resolve(model, studio=True, mmproj=root / name, no_mmproj_auto=True)
                self.assertEqual(parts.mmproj, root / g.MMPROJ)
            (root / g.MTP).unlink()
            with self.assertRaisesRegex(ValueError, "Missing MTP"):
                g.resolve(model, studio=True, no_mmproj_auto=True)

    def test_text_only(self):
        # Both BF16 and F16 exist. Neither may be sent to the child.
        with launch(text_only=True) as port:
            self.assertIs(json.loads(fetch(port, "/props")[1])["modalities"]["vision"], False)
            row = json.loads(fetch(port, "/v1/models")[1])["data"][0]
            self.assertEqual(row["architecture"]["input_modalities"], ["text"])
            message = {"role": "user", "content": [{"type": "input_image", "image_url": "data:image/png;base64,AA=="}]}
            for path in (b.CHAT, b.COUNT, "/apply-template", "/v1/responses", "/v1/responses/input_tokens"):
                body = {"input": [message]} if path.startswith("/v1/responses") else BODY
                status, data = fetch(port, path, body)
                self.assertEqual((status, json.loads(data)["error"]["code"]), (400, "vision_disabled"))
            text = {"messages": [{"role": "user", "content": "Explain image_url and input_image"}]}
            self.assertEqual(json.loads(fetch(port, b.CHAT, text)[1]), text)

    def test_studio(self):
        with launch() as port:
            self.assertEqual(fetch(port, "/props", headers={})[0], 401)
            self.assertEqual(fetch(port, "/props", headers=dict(AUTH, Origin="http://example.org"))[0], 400)
            self.assertEqual(json.loads(fetch(port, "/props")[1])["default_generation_settings"]["n_ctx"], 262144)
            for path in ("/completion", "/apply-template", "/tokenize"):
                self.assertEqual(fetch(port, path, {"prompt": "Hi"})[0], 200)
            self.assertEqual(fetch(port, "/slots/0?action=save", {})[0], 404)
            self.assertEqual(fetch(port, b.CHAT, dict(BODY, seed=10))[0], 422)
            status, data = fetch(port, b.CHAT, dict(BODY, seed=9))
            self.assertEqual((status, json.loads(data)["error"]["code"]), (400, "context_length_exceeded"))
            self.assertEqual(json.loads(fetch(port, b.CHAT, BODY)[1]), BODY)
            status, data = fetch(port, b.CHAT, dict(BODY, stream=True))
            self.assertEqual(status, 200)
            chunks = [line[6:] for line in data.decode().splitlines() if line.startswith("data: ")]
            self.assertEqual(chunks[-1], "[DONE]")
            self.assertEqual(json.loads(chunks[-2])["choices"][0]["finish_reason"], "tool_calls")
            calls = [json.loads(c)["choices"][0]["delta"]["tool_calls"][0] for c in chunks[:-2]]
            self.assertEqual(calls[0]["function"]["name"], "mock-update")
            self.assertEqual(json.loads("".join(c["function"]["arguments"] for c in calls)), ARGS)

    def test_large_media_then_stream(self):
        # Also exercised against the actual Windows launcher and packaged
        # interpreter. Only the backend process is synthetic.
        body = json.loads(b.encode(BODY))
        content = body["messages"][0]["content"]
        content[0]["image_url"]["url"] += "A" * (1 << 20)
        content.append({"type": "text", "text": "Grüße 🙂"})
        with tempfile.TemporaryFile() as log:
            with launch(capture=log) as port:
                status, data = fetch(port, b.CHAT, dict(body, enable_thinking=False))
                self.assertEqual(status, 200)
                expected = dict(body, chat_template_kwargs={"enable_thinking": False})
                self.assertTrue(json.loads(data) == expected)
                status, data = fetch(port, b.CHAT, dict(body, stream=True))
                self.assertEqual(status, 200)
                events = [line[6:] for line in data.decode().splitlines() if line.startswith("data: ")]
                self.assertEqual(events[-1], "[DONE]")
                args = (json.loads(e)["choices"][0]["delta"]["tool_calls"][0] for e in events[:-2])
                self.assertEqual(json.loads("".join(c["function"]["arguments"] for c in args)), ARGS)
            log.seek(0)
            lines = log.read().splitlines()
            kind = b"sse2" if os.environ.get("TEST_G63_PACKED") else b"python"
            markers = [l for l in lines if b"event=media_scan84 " in l]
            self.assertEqual(len(markers),2)
            self.assertTrue(all(b"path="+kind+b" images=1 " in l for l in markers))
            print("Large Studio requests PASS scanner="+kind.decode(),flush=True)

    def test_large_history86_reuses_image_for_count_and_chat(self):
        body = json.loads(b.encode(BODY))
        body["messages"][0]["content"][0]["image_url"]["url"] += "A" * (1 << 20)
        body["messages"][:0] = [{"role":"user","content":"Grüße 🙂 86private"}]*400
        with tempfile.TemporaryFile() as log:
            with launch(capture=log) as port:
                status, data = fetch(port, b.CHAT, dict(body, verbose=True))
                self.assertEqual(status, 200)
                self.assertTrue(json.loads(data) == body)
            log.seek(0)
            lines = log.read()
            self.assertNotIn(b"86private", lines)
            self.assertEqual(lines.count(b"event=media_history86 path=scaffold images=1 "),1)
            for label in (b"count", b"chat"):
                self.assertEqual(lines.count(b"event=media_wire81 route="+label+b" images=1 "),1)
            print("Studio long history PASS count + chat", flush=True)

    def test_nano_backend_errors_and_next_request(self):
        error = (b'{"error":{"message":"synthetic GPU wait","type":"server_error",'
                 b'"code":"test_step_failed"}}')
        stream = (b'data: {"choices":[{"index":0,"delta":{"content":"partial"}}]}\n\n'
                  b'data: ' + error + b'\n\ndata: [DONE]\n\n')
        with launch(profile=g.PROFILES[0]) as port:
            for seed, code, mime, expected in ((69, 500, "application/json", error),
                                                (70, 200, "text/event-stream", stream)):
                with self.subTest(seed=seed):
                    conn = http.client.HTTPConnection(b.HOST, port, timeout=5)
                    try:
                        conn.request("POST", b.CHAT, b.encode(dict(BODY, seed=seed, stream=seed == 70)), AUTH)
                        response = conn.getresponse()
                        self.assertEqual(response.status, code)
                        self.assertEqual(response.getheader("Content-Type"), mime)
                        self.assertEqual(response.getheader("X-Request-ID"), f"fake-{seed}")
                        self.assertEqual(response.read(), expected)
                    finally:
                        conn.close()
                    # The synthetic backend checks that this follows the fault
                    # in the same child, with no hidden replay of the failed POST.
                    next_body = dict(BODY, seed=seed+2, stream=False)
                    status, raw = fetch(port, b.CHAT, next_body)
                    self.assertEqual(status, 200)
                    self.assertEqual(json.loads(raw), next_body)

    def test_incomplete_responses(self):
        with launch() as port:
            for seed in (73, 75, 77):
                with self.subTest(seed=seed), self.assertRaises(http.client.IncompleteRead):
                    fetch(port, b.CHAT, dict(BODY, seed=seed, stream=seed != 75))
            with self.assertRaises(http.client.IncompleteRead) as broken:
                fetch(port, b.CHAT, dict(BODY, seed=79, stream=True))
            self.assertEqual(broken.exception.partial, b"data: 1\n\n")
            with self.subTest(seed=74):
                self.assertEqual(fetch(port, b.CHAT, dict(BODY, seed=74))[0], 502)
            status, data = fetch(port, b.CHAT, dict(BODY, seed=78))
            self.assertEqual((status, json.loads(data)), (200, [73, 75, 77, 79]))

    def test_final_stream_survives_engine_exit(self):
        with launch(exiting=True) as port:
            response = fetch(port, b.CHAT, dict(BODY, seed=76, stream=True))
            self.assertEqual(response, (200, b'data: {"content":"data: [DONE]"}\n\ndata: [DONE]\r\n\r\n'))

    def test_stream_boundaries(self):
        for newline in (b"\n", b"\r\n"):
            event = b"data: 1" + newline * 2
            end = b"data: [DONE]" + newline * 2
            wire = event + end
            for cut in range(1, len(wire)):
                res = Mock(length=None)
                res.read1.side_effect = [wire[:cut], wire[cut:], b""]
                chunks = list(b.relay_chunks(res, True))
                self.assertEqual(chunks[-1], end)
                self.assertEqual(b"".join(chunks), wire)
            res = Mock(length=None)
            res.read1.side_effect = [wire[:-1], b""]
            with self.assertRaises(http.client.IncompleteRead):
                list(b.relay_chunks(res, True))
            # Other protocols (e.g. Responses) have their own final events.
            res.read1.side_effect = [event, b""]
            self.assertEqual(list(b.relay_chunks(res, False)), [event])

    def test_sse_terminal_and_heartbeat(self):
        ping = b": ping\n\n"
        for responses in (True, False):
            for name in (b"completed", b"incomplete", b"failed") if responses else (b"",):
                if responses:
                    end = b'event: response.' + name + b'\ndata: {"type":"response.' + name + b'"}\n\n'
                else:
                    end = b"data: [DONE]\n\n"
                for tail in (b"", ping):
                    wire = ping + end + tail
                    for cut in range(1, len(wire)):
                        res = Mock(length=None)
                        res.read1.side_effect = [wire[:cut], wire[cut:], b""]
                        self.assertEqual(list(b.relay_chunks(res, not responses, responses)), [ping, end])
                for tail in (end, end + b"unexpected", end + end):
                    res = Mock(length=None)
                    res.read1.side_effect = [ping + tail, http.client.IncompleteRead(b"")]
                    delivered = []
                    with self.assertRaises(http.client.IncompleteRead):
                        delivered.extend(b.relay_chunks(res, not responses, responses))
                    self.assertNotIn(end, b"".join(delivered))

    def test_other_streams_hold_final_event(self):
        with launch() as port:
            for path, body, end in (
                ("/v1/responses", {"input": "hello", "reasoning": {"effort": "max"}},
                 b'event: response.completed\ndata: {"type":"response.completed"}\n\n'),
                ("/v1/completions", {"prompt": "hello"}, b"data: [DONE]\n\n"),
            ):
                self.assertEqual(fetch(port, path, dict(body, stream=True)), (200, b": ping\n\n" + end))
                with self.assertRaises(http.client.IncompleteRead) as broken:
                    fetch(port, path, dict(body, stream=True, seed=85))
                self.assertEqual(broken.exception.partial, b": ping\n\n")

    def test_post_drain_timeout(self):
        with b.StudioServer(type("Args", (), {"port": 0}), TOKEN) as server:
            server.busy.acquire()
            with patch.object(b, "note") as log:
                server.drain_post(timeout=0)
                log.assert_called_once_with("event=adapter_drain_timeout")
            self.assertFalse(server.busy.acquire(blocking=False))
            server.busy.release()
            server.drain_post(timeout=0)
            self.assertTrue(server.busy.acquire(blocking=False))

    def test_cancel_reaches_idle_stream(self):
        with launch() as port:
            conn = http.client.HTTPConnection(b.HOST, port, timeout=5)
            try:
                conn.request("POST", b.CHAT, b.encode(dict(BODY, seed=80, stream=True)), AUTH)
                with conn.getresponse() as res:
                    self.assertEqual(res.read(9), b"data: 1\n\n")
            finally:
                conn.close()
            # The child has no more output. Cancellation must reach its socket
            # without a new token or an attempted write to the Studio client.
            self.assertEqual(json.loads(fetch(port, "/slots")[1]), {"cancelled": True})
            self.assertEqual(json.loads(fetch(port, b.CHAT, BODY)[1]), BODY)

    def test_cancel_while_counting_and_resume(self):
        with launch() as port:
            conn = http.client.HTTPConnection(b.HOST, port, timeout=5)
            try:
                conn.request("POST", b.CHAT, b.encode(dict(BODY, seed=81)), AUTH)
                self.assertEqual(json.loads(fetch(port, "/v1/slots")[1]), {"counting": True})
            finally:
                conn.close()
            self.assertEqual(json.loads(fetch(port, "/slots")[1]), {"cancelled": True})
            self.assertEqual(json.loads(fetch(port, b.CHAT, BODY)[1]), BODY)
            self.assertEqual(fetch(port, b.CHAT, dict(BODY, seed=82))[0], 502)

    def test_cancel_during_prefill(self):
        for result in (b"", ConnectionResetError()):
            with self.subTest(result=result), patch.object(b.select, "select") as select:
                client, upstream = Mock(), Mock()
                client.recv.side_effect = [result]
                select.return_value = ([client], [], [])
                b.watch_cancel(client, upstream, b.threading.Event())
                upstream.shutdown.assert_called_once_with(socket.SHUT_RDWR)

    def test_cpu_intervals(self):
        from unittest.mock import patch
        with patch.object(b, "note") as log, patch.object(b, "cpu_snapshot") as sample:
            sample.return_value = (4, 2.25, 10)
            b.cpu_report(None, "chat", (2, 2, 7))
            log.assert_called_once_with("event=studio_cpu phase=chat wall_ms=2000.0 "
                                        "engine_cpu_ms=3000.0 engine_cores=1.500 "
                                        "adapter_cpu_ms=250.0 adapter_cores=0.125")
            log.reset_mock()
            for start in ((2, 2, None), (2, 2, 12), (4, 2, 10)):
                b.cpu_report(None, "chat", start)
            log.assert_not_called()

    def test_prepared_ids(self):
        with launch() as port:
            status, data = fetch(port, "/apply-template", BODY)
            self.assertEqual((status, json.loads(data)), (200, {"prompt": "☀ / template"}))
            payload = dict(content="☀ / template", add_special=True)
            self.assertEqual(fetch(port, "/tokenize", payload, headers={})[0], 401)
            for other in (dict(payload, content="☀ / template "), dict(payload, with_pieces=True)):
                self.assertEqual(fetch(port, "/tokenize", other)[0], 400)
            status, data = fetch(port, "/tokenize", payload)
            self.assertEqual((status, json.loads(data)), (200, {"tokens": [1, 0, 262143]}))
            self.assertEqual(fetch(port, "/tokenize", payload)[0], 400)
            self.assertEqual(fetch(port, "/apply-template", dict(BODY, seed=10))[0], 502)

    def test_release_template_count(self):
        with launch() as port:
            ask = {"content": "stock ☀ <image>", "add_special": True}
            def pair(seed, req, expected, size=7381):
                conn = http.client.HTTPConnection(b.HOST, port, timeout=5)
                try:
                    body = dict(BODY,seed=seed,reasoning={"effort":"max"})
                    conn.request("POST","/apply-template",b.encode(body),AUTH)
                    res = conn.getresponse()
                    self.assertEqual((res.status,json.loads(res.read())),(200,{"prompt":ask["content"]}))
                    # A second TCP client can neither steal the pending count nor get fake IDs.
                    self.assertEqual(fetch(port, "/tokenize", ask)[0],400)
                    conn.request("POST","/tokenize",b.encode(req),AUTH)
                    res = conn.getresponse()
                    data = res.read()
                    self.assertEqual(res.status,expected)
                    if expected == 200:
                        self.assertEqual(int(res.getheader("Content-Length")), len(data))
                        self.assertEqual(data, b.encode({"tokens":[None]*size,"input_tokens":size,"studio_count_only":True}))
                    self.assertEqual(fetch(port,"/tokenize",ask)[0],400)
                finally:
                    conn.close()
            pair(45,ask,200)
            pair(47,ask,200,130000)
            pair(48,ask,200,262144)
            pair(45,dict(ask,parse_special=True),400)
            pair(45,dict(ask,content="other"),400)
            pair(46,ask,502)
            self.assertEqual(json.loads(fetch(port, "/tokenize", dict(ask,add_special=False))[1])["tokens"], [1])

    def test_prepared_limits(self):
        from unittest.mock import patch
        cache = b.PreparedPrompts()
        query = {"content": "0", "add_special": True}
        for ids in (["1"], [True], [-1], [2**32], {}):
            with self.assertRaises(ValueError):
                cache.record("0", ids)
        with patch.object(b.time, "monotonic", return_value=1) as clock:
            cache.record("0", [1])
            cache.record("0", [2])
            self.assertIsNone(cache.take(query))
            clock.return_value = 32
            cache.record("0", [1])
            clock.return_value = 63
            self.assertIsNone(cache.take(query))
            for i in range(5):
                cache.record(str(i), [i])
            self.assertIsNone(cache.take(query))
            self.assertEqual(cache.take(dict(query, content="4")), {"tokens": [4]})

    def test_env(self):
        with launch(via_env=True) as port:
            self.assertEqual(fetch(port, "/v1/models")[0], 200)
            expected = dict(BODY, chat_template_kwargs={"enable_thinking": True, "preserve_thinking": False})
            self.assertEqual(json.loads(fetch(port, b.CHAT, BODY)[1]), expected)
            override = dict(BODY, chat_template_kwargs={"enable_thinking": False, "preserve_thinking": True})
            self.assertEqual(json.loads(fetch(port, b.CHAT, override)[1]), override)

    def test_direct(self):
        with launch(direct=True) as port:
            self.assertEqual(fetch(port, "/v1/models", headers={})[0], 200)

    def test_qwen_start(self):
        for profile in g.PROFILES[2:]:
            with self.subTest(qwen=profile.name), launch(profile=profile) as port:
                status, data = fetch(port, "/v1/models")
                self.assertEqual(status, 200)
                self.assertEqual(json.loads(data)["data"][0]["id"], profile.name)


if __name__ == "__main__":
    unittest.main()
