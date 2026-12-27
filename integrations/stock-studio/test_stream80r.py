"""Check read-by-read output, including the last valid prefix on errors."""
import http.client
import io
import itertools
import unittest
from unittest.mock import Mock, patch

import bridge
from checks.stream80r_bench import Replay, baseline, SSE_BOUNDARY

PING = b": ping\n\n"
DONE = b"data: [DONE]\n\n"
TOKEN = 'data: {"content":"🙂 data: [DONE]"}\r\n\r\n'.encode()
FINAL = b'event: response.completed\r\ndata: {"type":"response.completed"}\r\n\r\n'


def trace(fn, blocks, responses, length=None, **options):
    source = Replay(blocks, length)
    result = {}
    try:
        for chunk in fn(source, not responses, responses, **options):
            result.setdefault(source.reads, []).append(chunk)
    except http.client.IncompleteRead as exc:
        result["error"] = [source.reads, exc.expected, exc.partial]
    return result


class Stream80R(unittest.TestCase):
    def test_handler_writes_available_prefix_once(self):
        for path, end in (("/v1/completions", DONE), ("/v1/responses", FINAL)):
            prefix = TOKEN * 3 + PING
            res = Replay([prefix + TOKEN[:4], TOKEN[4:] + end + PING])
            res.status = 200
            res.getheader = lambda key, default=None: "text/event-stream" if key == "Content-Type" else default
            res.close = Mock()
            handler = Mock(command="POST", path=path)
            handler.headers.get_all.return_value = ["2"]
            handler.rfile.read.return_value = b"{}"
            writes = []
            handler.wfile.write.side_effect = lambda frame: writes.append((res.reads, frame))
            with patch.object(bridge, "connect") as conn, patch.object(bridge, "CancelWatch"), \
                    patch.object(bridge, "translate", return_value=b"{}"):
                conn.return_value.getresponse.return_value = res
                bridge.Handler.forward(handler, Mock(), None, path)
            expected = [(i, b"%x\r\n" % len(data) + data + b"\r\n")
                        for i, data in enumerate((prefix, TOKEN, end), 1)]
            expected.append((3, b"0\r\n\r\n"))
            self.assertEqual(writes, expected)

    def compare(self, blocks, responses, length=None):
        before = trace(baseline, blocks, responses, length)
        self.assertEqual(trace(bridge.relay_chunks, blocks, responses, length), before)
        for key in before:
            if key != "error":
                before[key] = [b"".join(before[key])]
        self.assertEqual(trace(bridge.relay_chunks, blocks, responses, length, batch=True), before)

    def test_splits_and_failures(self):
        for responses, end in ((False, DONE), (False, b"data:[DONE]\r\n\r\n"), (True, FINAL),
                               (True, FINAL.replace(b"completed", b"incomplete")),
                               (True, FINAL.replace(b"completed", b"failed"))):
            for tail in (end, end + PING, end + TOKEN, end + end, end[:-1], b"", PING,
                         FINAL.replace(b"completed", b"failed", 1)):
                wire = PING + TOKEN + TOKEN + tail
                self.compare([bytes([c]) for c in wire], responses)
                self.compare([wire, http.client.IncompleteRead(b"")], responses)
                self.compare([wire], responses, length=1)
                for cut in range(1, len(wire)):
                    self.compare([wire[:cut], wire[cut:]], responses)

    def test_limit_is_per_event(self):
        with patch.object(bridge, "LIMIT", len(TOKEN)), patch("checks.stream80r_bench.LIMIT", len(TOKEN)):
            for bad in (b"x" + TOKEN, b"x" * (len(TOKEN) + 1), DONE):
                self.compare([TOKEN * 3 + bad], False)
                self.compare([TOKEN[:-3], TOKEN[-3:] + TOKEN + bad], False)

    def test_boundary_offsets(self):
        for size in range(9):
            for chars in itertools.product((b"x", b"\r", b"\n"), repeat=size):
                wire = b"".join(chars)
                self.assertEqual([m.end() for m in SSE_BOUNDARY.finditer(wire)],
                                 [m.end() for m in bridge.SSE_BOUNDARY.finditer(wire)], wire)
        for sep in (b"\r\n\n", b"\n\r\n"):
            for responses, end in ((False, DONE), (True, FINAL)):
                wire = b"data: 1" + sep + PING + end.rstrip() + sep + end
                for cut in range(1, len(wire)):
                    self.compare([wire[:cut], wire[cut:]], responses)

    def test_http_chunk_boundaries_and_missing_zero(self):
        def read(blocks, finish):
            socket = Mock()
            wire = b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n"
            wire += b"".join(b"%x\r\n" % len(block) + block + b"\r\n" for block in blocks)
            socket.makefile.return_value = io.BytesIO(wire + finish)
            with http.client.HTTPResponse(socket) as res:
                res.begin()
                yield from bridge.relay_chunks(res, True, batch=True)

        self.assertEqual(list(read([TOKEN, TOKEN, DONE], b"0\r\n\r\n")), [TOKEN, TOKEN, DONE])
        self.assertEqual(list(read([TOKEN * 2 + DONE], b"0\r\n\r\n")), [TOKEN * 2, DONE])
        out = []
        with self.assertRaises(http.client.IncompleteRead):
            out.extend(read([TOKEN * 2 + DONE], b""))
        self.assertEqual(out, [TOKEN * 2])
