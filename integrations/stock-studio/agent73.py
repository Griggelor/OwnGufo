"""One fixed, opt-in long Nano image and tool conversation."""
import hashlib
import json
import time

import compare71
import long73
import smoke71
from smoke71 import Stop, body, user

LIMITS = (320, 128, 24)
STEPS = long73.STEPS
# Require meaningful decode work in the cold image request itself. Keep
# ALPHA at the far end of the context. Interleave tags with the remaining
# fields so copying a contiguous range cannot answer the question.
CODES = tuple(" ".join(compare71.RUSH).split())
EXTRA = "\n".join(f"Item {i}: {code}" for i, code in enumerate(CODES[4:], 1))
QUESTION = ("Reply with the left color then the right color of the image in English. "
            "Then give the four ALPHA seal numbers from the opening register in order. "
            "After those, list all 28 six-digit item values below in order, omitting item numbers. "
            "Output only the two colors and 32 six-digit values separated by spaces. "
            "Do not call tools on this turn.\n" + EXTRA)


def _first(count, send, result, stage, tools):
    image = {"type": "image_url", "image_url": {"url": smoke71.image_url()}}

    def payload(rows, tags):
        text = long73.register(rows, tags) + "\n" + QUESTION
        message = user([image, {"type": "text", "text": text}])
        return body([message], LIMITS[0], stream=False, tools=tools, tool_choice="auto",
                    parallel_tool_calls=False)

    stage("long_calibration")
    initial = long73.calibrate(count, result, payload=payload)
    result.update(fixture=2, max_tokens=LIMITS[0])
    stage(STEPS[0])
    data = send(STEPS[0], initial)
    value = smoke71.reply(data)["content"]
    if (not isinstance(value, str) or not value.isascii() or len(value) > LIMITS[0]
            or value.lower().split() != ["red", "blue", *CODES]):
        raise Stop("vision_answer")
    long73.record_usage(data, 0, result, LIMITS[0])
    if data["usage"]["completion_tokens"] <= 64:
        raise Stop("output_length")
    # Only the fully verified public first answer. A tool call ID and the
    # fresh write receipt are private to the fixture and would vary by run.
    result.update(answers_verified=1, vision_answer=True, codes_verified=len(CODES),
                  cold_image_answer_digest=hashlib.sha256(value.encode("ascii")).hexdigest())
    return json.loads(initial)["messages"] + [dict(role="assistant", content=value)]


def exercise(count, send, result, stage):
    """Reuse Plus's single allowed tool, exclusive write, two reads and cleanup."""
    result.update(multimodal=True, turns=[], answers_verified=0, reuse_verified=False)
    prefix = []
    tools = None
    started = None

    def exchange(step, raw):
        nonlocal prefix, tools, started
        # The Plus fixture owns the exact tool schema. Obtain it before
        # calibration so even the first counted prompt has the same prefix.
        request = json.loads(raw)
        if step == "tool" and not prefix:
            tools = request["tools"]
            prefix = _first(count, send, result, stage, tools)
            index = 1
            started = time.monotonic()
        elif step == "receipt" and prefix and tools == request["tools"]:
            index = 2
            result["readback_ms"] = round((time.monotonic() - started) * 1000, 1)
        else:
            raise Stop("step_order")
        if request["max_tokens"] != LIMITS[index]:
            raise Stop("output_length")
        # Nano ToTools(kNone) removes the tool catalogue before [INST].
        # Keep it visible. Only the middle turn permits a tool response.
        data_request = body(prefix + request["messages"], LIMITS[index], stream=False,
                            tools=tools, tool_choice="required" if index == 1 else "auto",
                            parallel_tool_calls=False)
        stage(STEPS[index])
        data = send(STEPS[index], data_request)
        long73.record_usage(data, index, result, LIMITS[index])
        if index == 1:
            call = smoke71.tool_call(data, max_bytes=256)
            result["answers_verified"] = 2
        return data

    # Keep the temporary path, call ID and fresh receipt inside the fixture.
    effect = {}
    smoke71.check_effect(exchange, effect)
    result.update(answers_verified=3, readback=effect["readback"], tool_cleanup=effect["tool_cleanup"])
    long73.verify_reuse(result)
