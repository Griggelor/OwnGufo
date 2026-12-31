"""Loopback Studio transport with a Gufo stand-in that stalls before headers."""
from contextlib import contextmanager
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import socket
import struct
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import bridge
import smoke71

KEY = "synthetic"
AUTH = {"Authorization": "Bearer " + KEY}
BODY = smoke71.body([smoke71.user("synthetic")])
ANSWER = {"choices": [{"message": {"role": "assistant", "content": "42"}, "finish_reason": "stop"}]}


class Backend(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        state = self.server
        raw = self.rfile.read(int(self.headers["Content-Length"]))
        state.calls.append((self.path, json.loads(raw)))
        result = {"input_tokens": 4001}
        if self.path == bridge.CHAT:
            if not state.started.is_set():
                if state.partial:
                    self.wfile.write(b"HTTP/1.1 200 OK\r\nX-Pending:")
                state.started.set()
                state.logs.extend([state.marker, *state.burst])
                self.connection.settimeout(4)
                try:
                    if self.connection.recv(1):
                        return
                except ConnectionResetError:
                    pass
                state.logs.extend([*state.after_cut,
                                   f"event=completed method=POST path={bridge.CHAT} status={state.status} "
                                   + state.finish])
                state.closed.set()
                return
            result = ANSWER
        data = bridge.encode(result)
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


@contextmanager
def servers(partial=False):
    args = SimpleNamespace(port=0, ctx_size=8192, chat_template_kwargs=None, reasoning_budget=None)
    with ThreadingHTTPServer((bridge.HOST, 0), Backend) as back, bridge.StudioServer(args, KEY) as front:
        back.started, back.closed = threading.Event(), threading.Event()
        back.partial, back.calls, back.logs = partial, [], []
        back.marker = "event=nano_prefill rows=512 wide=1 stage=submitted"
        back.burst, back.after_cut, back.status = [], [], 200
        back.finish = ("outcome=disconnected prompt_tokens=4001 prefill_tokens=0 generated_tokens=0 "
                       "finish=cancelled cache=miss cached_tokens=0 draft_accepted=0 draft_proposed=0 draft_rounds=0")
        front.inner = back.server_port
        front.proc = SimpleNamespace(pid=os.getpid(), poll=lambda: None)
        front.watch = Mock()
        front.live.set()
        threads = [threading.Thread(target=s.serve_forever, args=(.01,)) for s in (front, back)]
        with patch.object(bridge, "note", side_effect=lambda line: back.logs.append("G80 " + line)), \
                patch.object(bridge, "child_cpu_seconds", return_value=None):
            for thread in threads:
                thread.start()
            try:
                yield front, back
            finally:
                # Stop the accept loop, then let the previous POST finish logging
                # inside *its* patched sink, even after an intentionally early abort.
                front.shutdown()
                front.drain_post(timeout=5)
                back.shutdown()
                for thread in threads:
                    thread.join(2)


class CancelTests(unittest.TestCase):
    def test_abort_before_headers(self):
        for partial, reset in ((False, False), (True, True)):
            with self.subTest(partial=partial, reset=reset), servers(partial) as (front, back):
                conn = http.client.HTTPConnection(bridge.HOST, front.server_port, timeout=3)
                try:
                    conn.request("POST", bridge.CHAT, BODY, AUTH)
                    self.assertTrue(back.started.wait(2), back.logs)
                    if reset:
                        linger = struct.pack("HH" if os.name == "nt" else "ii", 1, 0)
                        conn.sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, linger)
                finally:
                    conn.close()
                self.assertTrue(back.closed.wait(2))
                # Immediately after Gufo sees the disconnect, use the normal one-slot path.
                try:
                    conn.request("POST", bridge.CHAT, BODY, AUTH)
                    with conn.getresponse() as res:
                        self.assertEqual(res.status, 200)
                        self.assertEqual(json.loads(res.read()), ANSWER)
                finally:
                    conn.close()
                front.drain_post()
                self.assertEqual([path for path, _ in back.calls], [bridge.COUNT, bridge.CHAT] * 2)
                self.assertEqual([c.args[0] for c in front.watch.phase.call_args_list],
                                 ["chat", "idle", "chat", "idle"])
                self.assertEqual(sum("event=adapter_cancel phase=before_headers shutdown=1" in line
                                     for line in back.logs), 1, back.logs)

    def test_count_observer_released_before_prefill(self):
        workers = []
        original = bridge.watch_cancel

        def observe(*args):
            workers.append(threading.current_thread())
            original(*args)

        with patch.object(bridge, "watch_cancel", observe), servers() as (front, back):
            conn = http.client.HTTPConnection(bridge.HOST, front.server_port, timeout=3)
            try:
                conn.request("POST", bridge.CHAT, BODY, AUTH)
                self.assertTrue(back.started.wait(2))
                self.assertFalse(workers[0].is_alive(), "count watcher outlived metadata request")
            finally:
                conn.close()
                self.assertTrue(back.closed.wait(2))
                front.drain_post()
            self.assertEqual(len(workers), 2)
            self.assertFalse(any(worker.is_alive() for worker in workers))

    def test_field_probe_via_real_adapter(self):
        import cancel79
        with servers() as (front, back):
            result = cancel79.probe(front.proc, front.server_port, KEY, back.logs, body=BODY)
            self.assertEqual(result["verdict"], "pass", (result, back.logs))
            self.assertEqual(result["prefill_submitted_rows"], 512)
            self.assertTrue(result["before_headers"] and result["native_cancelled"] and result["recovery_ok"])
            self.assertIsNone(result["gpu_stop_ms"])
            self.assertEqual([path for path, _ in back.calls], [bridge.COUNT, bridge.CHAT] * 2)
            self.assertFalse(any("tools" in obj for _, obj in back.calls))
            self.assertNotIn(KEY, json.dumps(result))

    def test_no_retry_or_recovery_on_inconclusive_abort(self):
        import cancel79
        for attribute, value, reason in [
            ("marker", "event=nano_prefill rows=0 stage=submitted", "cancel_prefill_marker"),
            ("marker", "event=nano_wait final_us=7", "cancel_window_missed"),
            ("status", 500, "cancel_unconfirmed"),
            ("finish", "outcome=disconnected finish=cancelled", "cancel_unconfirmed"),
            ("finish", "outcome=disconnected finish=cancelled generated_tokens=bogus", "cancel_unconfirmed"),
            ("finish", "outcome=completed finish=stop", "cancel_unconfirmed"),
            ("finish", "outcome=disconnected finish=cancelled error_code=synthetic", "cancel_unconfirmed"),
            ("finish", "outcome=completed outcome=disconnected finish=cancelled", "cancel_duplicate_field"),
        ]:
            with self.subTest(value=value), servers() as (front, back):
                setattr(back, attribute, value)
                result = cancel79.probe(front.proc, front.server_port, KEY, back.logs, body=BODY)
                verdict = "incomplete" if reason == "cancel_window_missed" else "fail"
                self.assertEqual(result["verdict"], verdict)
                self.assertEqual(result["reasons"], [reason], back.logs)
                self.assertFalse(result["recovery_ok"])
                self.assertTrue(back.closed.wait(2))
                front.drain_post()
                self.assertEqual([path for path, _ in back.calls], [bridge.COUNT, bridge.CHAT])

    def test_already_buffered_completion_or_decode_cannot_pass_as_prefill(self):
        import cancel79
        for line in ("event=nano_wait final_us=91", "event=nano_mtp source=top",
                     "event=nano_cost79 source=lookup", "event=nano_drafts source=tree"):
            with self.subTest(line=line), servers() as (front, back):
                # Single append to the pump list before a polling cycle.
                back.burst = [line]
                result = cancel79.probe(front.proc, front.server_port, KEY, back.logs, body=BODY)
                self.assertEqual(result["verdict"], "incomplete", back.logs)
                self.assertEqual(result["reasons"], ["cancel_window_missed"])
                self.assertFalse(result["recovery_ok"])
                self.assertTrue(back.closed.wait(2))
                self.assertEqual(len(back.calls), 2)

    def test_cancel_after_generated_work_is_not_a_prefill_result(self):
        import cancel79
        for key in ("generated_tokens", "draft_accepted", "draft_proposed", "draft_rounds"):
            with self.subTest(key=key), servers() as (front, back):
                back.finish = back.finish.replace(key + "=0", key + "=7")
                result = cancel79.probe(front.proc, front.server_port, KEY, back.logs, body=BODY)
                self.assertEqual(result["verdict"], "incomplete", back.logs)
                self.assertEqual(result["reasons"], ["cancel_window_missed"])
                self.assertTrue(back.closed.wait(2), back.logs)
                self.assertEqual([path for path, _ in back.calls], [bridge.COUNT, bridge.CHAT], back.logs)

    def test_wait_observed_after_disconnect_can_be_normal_cleanup(self):
        import cancel79
        with servers() as (front, back):
            back.marker = "event=nano_prefill rows=4001 stage=submitted"
            back.after_cut = ["event=nano_wait final_us=22"]
            back.status = 499
            result = cancel79.probe(front.proc, front.server_port, KEY, back.logs, body=BODY)
            self.assertEqual(result["verdict"], "pass", back.logs)
            self.assertIsNone(result["gpu_stop_ms"])
            self.assertEqual(len(back.calls), 4)

    def test_cancel_deadline_and_listener_check(self):
        import cancel79
        with servers() as (front, back):
            with patch.object(cancel79, "owns_listener", return_value=False):
                result = cancel79.probe(front.proc, front.server_port, KEY, back.logs, body=BODY)
                self.assertEqual(result["reasons"], ["listener_owner"])
                self.assertFalse(back.calls)
            with patch.object(cancel79, "CANCEL_SECONDS", 0):
                result = cancel79.probe(front.proc, front.server_port, KEY, back.logs, body=BODY)
                self.assertEqual(result["reasons"], ["cancel_timeout"])
                self.assertTrue(back.closed.wait(2))
                front.drain_post()
                self.assertEqual(len(back.calls), 2)
