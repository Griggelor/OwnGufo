"""Expire memory clearance during listener checks and during child exit."""
from contextlib import contextmanager, nullcontext
from email.message import Message
from io import BytesIO
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from urllib.parse import urlsplit

import bridge as b


class Admission(unittest.TestCase):
    def setUp(self):
        h = self.handler = b.Handler.__new__(b.Handler)
        h.connection = Mock()
        h.server = Mock()
        h.command = "POST"
        h.headers = Message()
        h.headers["Content-Length"] = "2"
        h.rfile = BytesIO(b"{}")
        h.path = "/completion"
        h.previous = None
        h.fail = Mock()
        h.server.watch.admits.return_value = True

    def expire(self, service, timeout):
        service.watch.admits.return_value = False
        return Mock()

    def test_expired_before_count(self):
        h = self.handler
        with patch.object(b, "connect", self.expire), patch.object(b,"CancelWatch"), \
                patch.object(b,"send_native") as send:
            with self.assertRaises(b.ClearanceLost):
                b.request_json(h.server,b.COUNT,b"{}",client=h.connection)
            send.assert_not_called()

    def test_expired_before_completion(self):
        h = self.handler
        h.handle_one = lambda: h.forward(h.server, urlsplit(h.path), h.path)
        with patch.object(b,"note"), patch.object(b,"connect",self.expire), \
                patch.object(b,"CancelWatch"), patch.object(b,"send_native") as send:
            h.do_POST()
            send.assert_not_called()
            self.assertTrue(h.close_connection)
            self.assertEqual(h.fail.call_args.args[:2], (503,"memory_guard"))

    def test_closing_stop_overrides_success(self):
        args = SimpleNamespace(strict_vram=True, memory_guard=True, engine_label=None,
                               ctx_size=131072, draft_mode="mtp")
        proc = Mock()
        proc.poll.return_value = None
        watch = Mock()
        watch.unhealthy.return_value = False

        @contextmanager
        def monitor(*args, **kwargs):
            watch.failed.is_set.return_value = False
            yield watch
            watch.failed.is_set.return_value = stop

        for stop, child, result in ((False,0,0), (True,0,1), (True,7,7)):
            with self.subTest(stop=stop,child=child), \
                    patch.object(b, "StudioServer", return_value=nullcontext(Mock())), \
                    patch.object(b, "child", return_value=nullcontext(proc)), \
                    patch.object(b, "monitor", monitor), patch.object(b, "cpu_report"), \
                    patch.object(b, "ready", return_value=True), patch.object(b,"note"), \
                    patch.object(b, "wait_guarded", return_value=child):
                self.assertEqual(b.run_studio(args, "key", Mock(), {}, None), result)
