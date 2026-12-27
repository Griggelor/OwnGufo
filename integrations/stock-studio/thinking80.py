"""Optional Qwen4 Q4 Responses probe. No tool executor and no saved model content."""
import json
from time import perf_counter_ns

from smoke71 import Stop, unique

MODEL = "gufo-qwen4-q4"
CAP = 128
LIMIT = 1024
BUDGET = {"default": -1, "limited": CAP}
# Independent exact answers. The schemas enforce types, never the answer.
CASES = (
    ("prime", "Is 1001 a prime number? Think it through carefully, then reply only yes or no.", "no"),
    ("stock", "Inventory starts at 83 units. Sell 7 boxes of 9, receive 4 boxes of 6, "
     "then discard 5 units. Return only the final unit count as decimal digits.", "39"),
    ("json", "From 17, 26, 13, 26, 42, 19, 8 keep the even numbers, remove duplicates "
     "and sort them. Return only JSON with count and sum of these distinct even numbers.",
     {"count": 3, "sum": 76}),
    ("tool", "For a simulated shipment, use preview once. Select the lower cost route "
     "for 12 boxes. Route RED charges 8 per box plus 14 fixed. Route BLUE charges 9 "
     "per box plus 1 fixed. Pass the uppercase route and its total cost. No other output.",
     {"route": "BLUE", "cost": 109}),
)


def _body(label, prompt, arm):
    # Qwen4's native default is high. Both arms explicitly enable it.
    body = dict(model=MODEL, input=prompt, stream=False, store=False, cache_prompt=False,
                cache_capture=False, cache_persist=False,
                temperature=0, max_output_tokens=LIMIT, reasoning={"effort": "high"},
                reasoning_budget_tokens=BUDGET[arm])
    if label in ("json", "tool"):
        keys = ("count", "sum") if label == "json" else ("route", "cost")
        props = {k: {"type": "string" if k == "route" else "integer"} for k in keys}
        schema = dict(type="object", properties=props, required=list(keys), additionalProperties=False)
        if label == "json":
            body["text"] = {"format": dict(type="json_schema", name="result", strict=True, schema=schema)}
        else:
            body.update(tools=[dict(type="function", name="preview", strict=True, parameters=schema,
                                    description="Preview a synthetic quote. No actions are performed.")],
                        tool_choice="required", parallel_tool_calls=False)
    return json.dumps(body, allow_nan=False).encode("ascii")


def _match(items, label, expected):
    # A rehearsal in a reasoning item cannot count as a tool call.
    if len(items) != 1:
        return False
    item = items[0]
    if label == "tool":
        if (item.get("type") != "function_call" or item.get("name") != "preview"
                or not isinstance(item.get("call_id"), str) or not item["call_id"].strip()):
            return False
        raw = item.get("arguments")
    else:
        parts = item.get("content")
        if (item.get("type") != "message" or item.get("role") != "assistant"
                or not isinstance(parts, list) or len(parts) != 1 or not isinstance(parts[0], dict)
                or parts[0].get("type") != "output_text"):
            return False
        raw = parts[0].get("text")
    if not isinstance(raw, str):
        return False
    if isinstance(expected, str):
        return raw.strip().casefold() == expected
    try:
        actual = json.loads(raw, object_pairs_hook=unique)
    except (ValueError, RecursionError, Stop):
        return False
    return (actual == expected and
            all(type(actual[k]) is type(v) for k,v in expected.items()))


def _integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise Stop("thinking_usage")
    return value


def _sample(data, label, expected):
    if (not isinstance(data, dict) or data.get("object") != "response" or data.get("model") != MODEL
            or data.get("status") not in ("completed", "incomplete") or data.get("error") is not None
            or not isinstance(data.get("output"), list)):
        raise Stop("thinking_response")
    try:
        usage = data["usage"]
        inputs = _integer(usage["input_tokens"], 1, 8192 - LIMIT)
        cached = _integer(usage["input_tokens_details"]["cached_tokens"], 0, inputs)
        output = _integer(usage["output_tokens"], 0, LIMIT)
        reason = _integer(usage["output_tokens_details"]["reasoning_tokens"], 0, output)
        _integer(usage["total_tokens"], inputs + output, inputs + output)
    except (TypeError, KeyError):
        raise Stop("thinking_usage") from None
    if data.get("cache_persist") is not False:
        raise Stop("thinking_cache_persist")
    items = data["output"]
    if not all(isinstance(item, dict) for item in items):
        raise Stop("thinking_response")
    complete = (data["status"] == "completed" and data.get("incomplete_details") is None
                and all(item.get("status") == "completed" for item in items))
    truncated = not complete or output == LIMIT
    has_reason = bool(items and items[0].get("type") == "reasoning")
    summary = items[0].get("summary") if has_reason else None
    observed = (reason > 0 and isinstance(summary, list) and len(summary) == 1
                and isinstance(summary[0], dict) and summary[0].get("type") == "summary_text"
                and isinstance(summary[0].get("text"), str) and bool(summary[0]["text"].strip()))
    answer = items[1:] if has_reason else items
    correct = not truncated and output > reason and _match(answer, label, expected)
    return dict(correct=correct, truncated=truncated, reasoning_observed=observed,
                reasoning_tokens=reason, output_tokens=output, input_tokens=inputs, cached_tokens=cached)


def exercise(send, report):
    """send(bytes) returns one bounded, strictly decoded /v1/responses object."""
    report.update(status="partial", quality_pass=False, cases=[], arms={}, effort="high",
                  max_output_tokens=LIMIT, temperature=0, tool_executions=0)
    for arm, budget in BUDGET.items():
        report["arms"][arm] = dict(budget=budget, requests=0, correct=0, truncated=0,
                                   output_tokens=0, reasoning_tokens=0, cached_tokens=0, client_ns=0)
    for i, (label, prompt, expected) in enumerate(CASES):
        case = dict(task=label, order="BA" if i % 2 else "AB")
        report["cases"].append(case)
        for arm in (reversed(BUDGET) if i % 2 else BUDGET):
            body = _body(label, prompt, arm)
            started = perf_counter_ns()
            response = send(body)
            elapsed = perf_counter_ns() - started
            row = _sample(response, label, expected)
            del response
            row["client_ns"] = elapsed
            case[arm] = row
            totals = report["arms"][arm]
            totals["requests"] += 1
            for key in ("correct","truncated","output_tokens","reasoning_tokens","cached_tokens","client_ns"):
                totals[key] += row[key]
        a, b = case["default"], case["limited"]
        if a["input_tokens"] != b["input_tokens"]:
            raise Stop("thinking_input")

    a, b = report["arms"]["default"], report["arms"]["limited"]
    # Gufo may finish a UTF-8 character past the cap. Usage alone cannot
    # distinguish that case from an ignored budget. Preserve both arms.
    report.update(quality_pass=a["correct"] == b["correct"] == len(CASES),
                  budget_overruns=sum(case["limited"]["reasoning_tokens"] > CAP for case in report["cases"]),
                  cache_free=not (a["cached_tokens"] or b["cached_tokens"]))
    if not report["cache_free"]:
        report["status"] = "cache_conflict"
        raise Stop("thinking_cache")
    if report["budget_overruns"]:
        report["status"] = "budget_unverified"
        raise Stop("thinking_budget_unverified")
    for case in report["cases"]:
        control, limited = case["default"], case["limited"]
        case["cap_observed"] = control["reasoning_tokens"] > CAP and limited["reasoning_tokens"] == CAP
        case["client_delta_ns"] = limited["client_ns"] - control["client_ns"]
    report.update(cap_pairs=sum(case["cap_observed"] for case in report["cases"]),
                  reasoning_saved=a["reasoning_tokens"] - b["reasoning_tokens"],
                  output_saved=a["output_tokens"] - b["output_tokens"])
    report["client_delta_ns"] = b["client_ns"] - a["client_ns"]
    if not report["quality_pass"]:
        report["status"] = "quality_failed"
        raise Stop("thinking_quality")
    if not all(case[arm]["reasoning_observed"] for case in report["cases"] for arm in BUDGET):
        report["status"] = "thinking_unverified"
        raise Stop("thinking_unverified")
    report["status"] = "cap_observed" if report["cap_pairs"] else "cap_unobserved"
