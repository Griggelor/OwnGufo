"""Synthetic SSE replay, including HTTP framing. No model or network timing."""
import http.client
from pathlib import Path
import re
import statistics
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bridge
from bridge import CHAT_ENDINGS, LIMIT, response_end

SSE_BOUNDARY = re.compile(rb"\r?\n\r?\n")


# Frozen G80 relay for paired replay and fragmentation regression tests.
def baseline(res, chat_stream, responses=False):
    # Gufo writes compact, single-line JSON SSE events. Bound the partial
    # event, search only new bytes plus a possible split separator, and hold
    # the terminal event until the transfer has actually finished.
    pending = bytearray()
    terminal = None
    while chunk := res.read1(65536):
        if not (chat_stream or responses):
            yield chunk
            continue
        scan = max(0, len(pending) - 3)
        pending.extend(chunk)
        start = 0
        for match in SSE_BOUNDARY.finditer(pending, scan):
            if match.end() - start > LIMIT:
                raise http.client.IncompleteRead(b"")
            event = bytes(memoryview(pending)[start:match.end()])
            start = match.end()
            if terminal is not None:
                # The HTTP writer can still queue a heartbeat after [DONE].
                if event.rstrip(b"\r\n") != b": ping":
                    raise http.client.IncompleteRead(b"")
            elif ((chat_stream and event in CHAT_ENDINGS)
                  or (responses and response_end(event))):
                terminal = event
            else:
                yield event
        if start:
            del pending[:start]
        if len(pending) > LIMIT:
            raise http.client.IncompleteRead(b"")
    if res.length or pending or ((chat_stream or responses) and terminal is None):
        raise http.client.IncompleteRead(b"", res.length)
    if terminal is not None:
        yield terminal


class Replay:
    def __init__(self, blocks, length=None):
        self.blocks = iter(blocks)
        self.length = length
        self.reads = 0

    def read1(self, size):
        self.reads += 1
        block = next(self.blocks, b"")
        if isinstance(block, Exception):
            raise block
        assert len(block) <= size
        return block


def replay(fn, blocks, responses, check=False):
    options = {} if fn is baseline else {"batch": True}
    chunks = fn(Replay(blocks), not responses, responses, **options)
    if check:
        output = list(chunks)
        if b"".join(output) != b"".join(blocks):
            raise AssertionError("incorrect payload")
        return len(output)
    start = time.perf_counter_ns()
    for chunk in chunks:
        frame = b"%x\r\n" % len(chunk) + chunk + b"\r\n"
    return (time.perf_counter_ns() - start) / 1e6


def benchmark(responses, burst):
    event = (b'event: response.output_text.delta\ndata: {"type":"response.output_text.delta","delta":"x"}\n\n'
             if responses else b'data: {"choices":[{"index":0,"delta":{"content":"x"},"finish_reason":null}]}\n\n')
    end = (b'event: response.completed\ndata: {"type":"response.completed"}\n\n'
           if responses else b'data: [DONE]\n\n')
    blocks = [event * burst] * (8192 // burst) + [end]
    runs = {baseline: [], bridge.relay_chunks: []}
    counts = [replay(fn, blocks, responses, True) for fn in runs]
    for i in range(10):
        for fn in (reversed(runs) if i % 2 else runs):
            duration = replay(fn, blocks, responses)
            if i >= 2:
                runs[fn].append(duration)
    print("responses" if responses else "chat", burst, "payload writes", *counts)
    for fn, times in runs.items():
        print(fn.__name__, "median ms", round(statistics.median(times), 3),
              "samples", *[round(t, 3) for t in times])


if __name__ == "__main__":
    print(sys.platform, sys.version)
    for responses in (False, True):
        for burst in (1, 8, 64):
            benchmark(responses, burst)
