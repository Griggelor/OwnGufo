"""Offline boundary probe, not a launcher. Pass the pinned Unsloth checkout as argv[1].

No server, model, tools, network or installation. Reads four unmodified Studio files
at 28affbc99932c51de59b0bb4809c0f0a12edd060, normalized to LF. Studio is AGPL-3.0-only.
Run as a standalone process. Requires Python 3.12, httpx and Pydantic 2.
"""
import ast
import asyncio
import hashlib
import json
from pathlib import Path
import sys
import threading
from types import SimpleNamespace
from unittest.mock import patch

import httpx

if not __debug__:
    raise SystemExit("Run without -O so all checks execute.")
if len(sys.argv) != 2:
    raise SystemExit("Expected the pinned Unsloth checkout directory.")

root = Path(sys.argv[1]) / "studio" / "backend"
pins = {
    "core/inference/engine_specs.py": "46a7ca99363e969072501f4dca84cdb998cf0457a3ba84b90b380270b66485c4",
    "core/inference/engine_transport.py": "75f1b03c830f8c07a17c52b501c92d763eafd885ea68901ba7b96b666611d635",
    "core/inference/http_stream.py": "44ab35266943d65b15413fa7caacc4d4741752e3e40a075166279e7c3ddd4143",
    "routes/managed_engine_chat.py": "362101853b3f3a925d38898940d111a5bf52ac4d57c03c219857ee049724696a",
}
sources = {}
for path, digest in pins.items():
    raw = (root / path).read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != digest:
        raise SystemExit("Different Studio revision: " + path)
    sources[Path(path).stem] = ast.parse(raw, filename=path)


def use(name, keep):
    module = sources[name]
    module.body = [node for node in module.body if keep(node)]
    exec(compile(module, name, "exec"), globals())


# Leave unrelated built-in registrations and application dependencies out.
use("engine_specs", lambda n: not isinstance(n, ast.ImportFrom) or not n.level)
use("http_stream", lambda n: True)
use("engine_transport", lambda n: isinstance(n, ast.Assign) or
    getattr(n, "name", "") in {"engine_messages", "_with_string_arguments"})
use("managed_engine_chat", lambda n: getattr(n, "name", "") in {
    "ManagedToolTransport", "_with_reasoning_content", "_has_image", "_message_fitter"})


class Probe(ServerEngine):
    id = "gufo_probe"
    name = "Gufo test double"
    systems = ("Windows",)
    formats = ("gguf",)
    gpu_platforms = ("rocm",)
    health_path = "/ready"
    exact_token_count = True

    def command(self, launch):
        return Command(argv=[
            str(launch.env_path / "gufo.exe"), "serve", "--host", "127.0.0.1",
            "--port", str(launch.port), "llm", "--model", launch.model_path,
            "--served-model-name", launch.served_name, "--context", str(launch.context),
            "--sessions", "1", "--speculative", "mtp",
            "--mtp-model", launch.options["mtp"], "--mmproj", launch.options["vision"],
        ])

    def ready(self, health, get):
        return health.get("status") == "ready" and self.served_context(health, get) > 0

    def served_context(self, health, get):
        return next((row["context_length"] for row in get("/v1/models")["data"]
                     if row["id"] == health.get("model")
                     and "image" in row["architecture"]["input_modalities"]), 0)

    def count_tokens(self, post, model, body):
        return post("/v1/chat/completions/input_tokens", dict(body, model=model))["input_tokens"]


class SplitStream(httpx.AsyncByteStream):
    def __init__(self, chunks):
        self.chunks = chunks

    async def __aiter__(self):
        # Split UTF-8, JSON and CRLF boundaries independently of tool deltas.
        for value in self.chunks:
            for byte in ("data: " + value + "\r\n\r\n").encode():
                yield bytes([byte])


async def test():
    probe = register(Probe())
    assert server_engine(checked_engine(probe.id)) is probe
    model = "nano-test"
    options = dict(mtp="weights/mtp head.gguf", vision="weights/vision part.gguf")
    launch = Launch(Path("test bin"), "weights/part one.gguf", model, 8473,
                    "unused-probe-key", 262144, [0], Path("."), options)
    args = probe.command(launch).argv
    assert launch.model_path in args and options["mtp"] in args and options["vision"] in args
    assert launch.key not in args and args[args.index("--context")+1] == "262144"
    row = dict(id=model, context_length=262144, architecture={"input_modalities": ["text", "image"]})

    def get(path):
        assert path == "/v1/models"
        return {"data": [row]}

    ready = {"status": "ready", "model": model}
    assert not probe.ready({"status": "ok"}, get)
    assert not probe.ready(dict(ready, model="other"), get)
    assert probe.ready(ready, get)
    row["architecture"]["input_modalities"].pop()
    assert not probe.ready(ready, get)
    row["architecture"]["input_modalities"].append("image")

    tools = [{"type": "function", "function": {"name": "mock-update", "parameters": {
        "type": "object", "properties": {"config": {"type": "object"}}}}}]
    values = {"config": {"state": "Übersicht\n{{ a - b }}\u2028\"W\"\\x", "flags": [False, 3]}}
    text = [{"role": "user", "content": "test"}]
    image = {"type": "image_url", "image_url": {"url": "data:image/png;base64,AA=="}}
    media = [{"role": "user", "content": [image]}]  # Opaque marker, no image decoder.
    call = {"id": "test-id", "type": "function", "function": {
        "name": "mock-update", "arguments": values}}
    history = media + [{"role": "assistant", "tool_calls": [call]},
                       {"role": "tool", "tool_call_id": "test-id", "content": "ok"}]
    counts = []

    def post(path, body):
        assert path == "/v1/chat/completions/input_tokens"
        assert body["tools"] == tools and body["model"] == model
        counts.append("exact")
        return {"input_tokens": 113}  # Sentinel, not a measured token count.

    def count(messages, tools, **kwargs):
        return probe.count_tokens(post, model, {"messages": messages, "tools": tools}), model

    def estimate(messages):
        counts.append("estimate")
        return 17

    def fit(messages, payload, count_tokens, **kw):
        seen.append(count_tokens(messages))
        return messages, None, None

    engine = SimpleNamespace(engine=probe.id, model=model, context=262144, count_tokens=count,
                             headers={}, reasoning_parser="native", base_url="https://probe.invalid",
                             replay_reasoning=lambda messages, preserve: messages)
    payload = SimpleNamespace(model_copy=lambda **kw: None, enable_thinking=True,
                              reasoning_effort=None, preserve_thinking=None)
    api = SimpleNamespace(_rolling_context_policy=lambda p: "truncate_oldest",
                          _effective_max_tokens=lambda p: 0, _continue_final_message=lambda p: False,
                          _EXTERNAL_COMPACTION_THRESHOLD_MAX=262144, _fit_external_context=fit,
                          _tool_calls_are_disabled=lambda p: False,
                          _external_token_counter=lambda p, t: estimate)
    seen = []
    with patch.dict(sys.modules, {"routes": SimpleNamespace(inference=api)}):
        fitter = _message_fitter(payload, engine, model, tools, studio_loop=True)
        await fitter(text)
        await fitter(media)
        assert counts == ["exact", "estimate"] and seen == [113, 17]
        assert count(media, tools)[0] == 113  # A direct call can reach the counter.

        wire = json.dumps(values, ensure_ascii=False)

        def frame(delta, reason=None):
            return json.dumps({"choices": [{"index": 0, "delta": delta,
                                             "finish_reason": reason}]}, ensure_ascii=False)

        def part(piece, first=False):
            entry = {"index": 0, "function": {"arguments": piece}}
            if first:
                entry.update(id="new", type="function")
                entry["function"]["name"] = "mock-update"
            return frame({"tool_calls": [entry]})

        fixture = [frame({"reasoning_content": "only a test"}), part(wire[:12], True),
                   part(wire[12:]), frame({}, "tool_calls"), "[DONE]"]
        requests = []

        def send(request):
            assert request.url.path == "/v1/chat/completions" and request.method == "POST"
            body = json.loads(request.content)
            assert body["messages"][0] == media[0] and body["tools"] == tools
            fn = body["messages"][1]["tool_calls"][0]["function"]
            assert json.loads(fn["arguments"]) == values and body["messages"][2]["tool_call_id"] == "test-id"
            assert body["stream"] is True and body["stream_options"]["include_usage"] is True
            requests.append(1)
            return httpx.Response(200, stream=SplitStream(fixture),
                                  headers={"content-type": "text/event-stream"})

        async with httpx.AsyncClient(transport=httpx.MockTransport(send), trust_env=False) as client:
            transport = ManagedToolTransport(client, engine, {"model": model})
            transport.thought_closers = lambda *_: ()
            stopped = threading.Event()

            async def stream():
                return [line async for line in transport._stream(
                    messages=history, tools=tools, tool_choice="auto", cancel_event=stopped)]

            frames = await stream()
            assert frames == ["data: " + item for item in fixture]
            assert history[1]["tool_calls"][0]["function"]["arguments"] == values
            stopped.set()
            assert await stream() == [] and len(requests) == 1
    print("PASS registry, argv, readiness doubles, synthetic argument replay and split SSE, pre-send cancellation")
    print("OBSERVED managed fitter: text -> counter, image -> estimate. No live Gufo, GPU, Studio app or MCP.")


if __name__ == "__main__":
    asyncio.run(test())
