"""A terminal event alone cannot complete a truncated chunked response."""
import http.client
import io
import unittest
from unittest.mock import patch, Mock

import bridge


class ChunkEnd(unittest.TestCase):
    def relay(self, body, responses=False):
        service = Mock(inner=8080)
        service.proc.poll.return_value = None
        with patch.object(http.client.HTTPConnection, "connect"), patch.object(bridge, "owns_listener", return_value=True):
            conn = bridge.connect(service, 5)
        sock = Mock()
        sock.makefile.return_value = io.BytesIO(
            b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nContent-Type: text/event-stream\r\n\r\n"+body)
        with conn.response_class(sock) as res:
            res.begin()
            yield from bridge.relay_chunks(res, not responses, responses, batch=True)

    def test_only_a_complete_transfer_releases_the_terminal(self):
        token = b"data: 1\n\n"
        for responses, end in [(False,b"data: [DONE]\n\n"),
                               (True,b'event: response.completed\ndata: {"type":"response.completed"}\n\n')]:
            block = token + end
            frame = b"%x\r\n" % len(block) + block + b"\r\n"
            for finish in [b"0\r\n\r\n", b"00;a=1\r\nX-Trace: yes\r\n\r\n"]:
                self.assertEqual(list(self.relay(frame+finish, responses)), [token, end])
                for i in range(len(finish)):
                    got = []
                    with self.subTest(responses=responses, cut=i), self.assertRaises(http.client.IncompleteRead):
                        got.extend(self.relay(frame+finish[:i], responses))
                    self.assertEqual(got, [token])

    def test_all_chat_line_endings_wait_for_http_completion(self):
        for space in (b"", b" "):
            for first in (b"\n", b"\r\n"):
                for second in (b"\n", b"\r\n"):
                    end = b"data:" + space + b"[DONE]" + first + second
                    with self.subTest(end=end):
                        for cut in range(1, len(end)):
                            frames = b"".join(b"%x\r\n" % len(part) + part + b"\r\n"
                                              for part in (end[:cut], end[cut:]))
                            with self.assertRaises(http.client.IncompleteRead):
                                next(self.relay(frames + b"0\r\n"))
                            self.assertEqual(list(self.relay(frames + b"0\r\n\r\n")), [end])

    def test_bad_boundaries_do_not_release_done(self):
        done = b"data: [DONE]\n\n"
        frame = b"%x\r\n" % len(done) + done
        for malformed in (b"xx0\r\n\r\n", b"\r\n0\n\n", b"\r\n+0\r\n\r\n",
                          b"\r\n0\r\nX: y\r\n", b"\r\n0\r\n"+b"X: y\r\n"*101+b"\r\n",
                          b"\r\n0\r\n"+b"x"*65535+b"\r\n\r\n"):
            with self.subTest(tail=malformed[:24]), self.assertRaises(http.client.IncompleteRead):
                next(self.relay(frame+malformed))

    def test_terminal_status_matches_event(self):
        for kind in (b"completed", b"incomplete", b"failed"):
            for status in (b"completed", b"incomplete", b"failed", b"in_progress", b""):
                event = (b"event: response."+kind+b'\ndata: {"type":"response.'+kind+
                         b'","response":{"status":"'+status+b'"}}\n\n')
                if kind == status:
                    self.assertTrue(bridge.response_end(event))
                else:
                    with self.assertRaises(http.client.IncompleteRead):
                        bridge.response_end(event)
