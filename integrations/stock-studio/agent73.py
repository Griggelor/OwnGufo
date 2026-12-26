"""One fixed, opt-in long Nano image and tool conversation."""
import json
import time

import long73
import smoke71
from smoke71 import Stop, body, user

LIMITS = (long73.LIMIT, 128, 24)
STEPS = long73.STEPS
QUESTION = ("Read the image and the opening register. Reply with the left color then the right color "
            "in English, followed by the four six-digit ALPHA seal numbers in original order. "
            "Use spaces only between fields. No other words. Do not call any tools on this turn.")


def _first(count, send, result, stage, tools):
    image = {"type": "image_url", "image_url": {"url": smoke71.image_url()}}

    def payload(rows, tags):
        text = long73.register(rows, tags) + "\n" + QUESTION
        message = user([image, {"type": "text", "text": text}])
        return body([message], LIMITS[0], stream=False, tools=tools, tool_choice="auto",
                    parallel_tool_calls=False)

    stage("long_calibration")
    initial = long73.calibrate(count, result, payload=payload)
    stage(STEPS[0])
    data = send(STEPS[0], initial)
    value = smoke71.reply(data)["content"]
    if (not isinstance(value, str) or not value.isascii() or len(value) > LIMITS[0]
            or value.lower().split() != ["red", "blue", *long73.KEYS[0][1].split()]):
        raise Stop("vision_answer")
    long73.record_usage(data, 0, result, LIMITS[0])
    result.update(answers_verified=1, vision_answer=True)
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
            call = smoke71.tool_call(data)
            if len(call["function"]["arguments"].encode("utf-8")) > 256:
                raise Stop("tool_arguments")
            result["answers_verified"] = 2
        return data

    # Keep the temporary path, call ID and fresh receipt inside the fixture.
    effect = {}
    smoke71.check_effect(exchange, effect)
    result.update(answers_verified=3, readback=effect["readback"], tool_cleanup=effect["tool_cleanup"])
    long73.verify_reuse(result)
