"""Gufo Responses shapes with independent answers, no model or external effects."""
import json
import unittest
from unittest.mock import patch

import bridge
import thinking80 as t
from smoke71 import Stop


def answer(body, reason=None):
    req = json.loads(body)
    if reason is None:
        reason = 153 if req["reasoning_budget_tokens"] == -1 else 128
    if "tools" in req:
        item = dict(type="function_call", status="completed", name="preview", call_id="DO_NOT_LOG",
                    arguments='{"cost":109,"route":"BLUE"}')
    else:
        text = '{"sum":76,"count":3}' if "text" in req else "No" if "1001" in req["input"] else "39"
        item = dict(type="message", role="assistant", status="completed",
                    content=[dict(type="output_text", text=text)])
    thought = dict(type="reasoning", status="completed", summary=[dict(type="summary_text", text="DO_NOT_LOG")])
    return dict(object="response", model="gufo-qwen4-q4", status="completed", error=None,
                incomplete_details=None, cache_persist=False, output=[thought, item],
                usage=dict(input_tokens=80, input_tokens_details=dict(cached_tokens=0),
                           output_tokens=reason+18, output_tokens_details=dict(reasoning_tokens=reason),
                           total_tokens=98+reason))


class Thinking(unittest.TestCase):
    def test_wire_and_effect(self):
        requests = []
        def send(body):
            self.assertEqual(body,bridge.translate("/v1/responses",body,{"enable_thinking":False},0))
            requests.append(json.loads(body))
            return answer(body)
        report = {}
        with patch.object(t, "perf_counter_ns", side_effect=range(16)):
            t.exercise(send,report)
        self.assertEqual([r.pop("reasoning_budget_tokens") for r in requests],[-1,128,128,-1]*2)
        self.assertEqual(requests[::2],requests[1::2])
        self.assertEqual(len(set(r["input"] for r in requests)),4)
        for r in requests:
            self.assertEqual((r["model"],r["reasoning"],r["temperature"],r["max_output_tokens"]),
                             ("gufo-qwen4-q4",{"effort":"high"},0,1024))
            self.assertFalse(r["stream"] or r["store"] or r["cache_prompt"] or r["cache_capture"] or r["cache_persist"])
            self.assertNotIn("logit_bias",r)
        self.assertEqual(requests[4]["text"]["format"]["type"],"json_schema")
        self.assertEqual(requests[6]["tool_choice"],"required")
        self.assertFalse(requests[6]["parallel_tool_calls"])
        self.assertEqual(report["status"],"cap_observed")
        self.assertEqual((report["cap_pairs"],report["reasoning_saved"],report["output_saved"]),(4,100,100))
        self.assertEqual(report["arms"]["limited"]["client_ns"],4)
        self.assertEqual(report["tool_executions"],0)
        self.assertNotIn("DO_NOT_LOG",json.dumps(report))
        for request in requests:
            self.assertNotIn(request["input"],json.dumps(report))

    def test_unbound_cap_and_asymmetric_cache(self):
        report = {}
        t.exercise(lambda body: answer(body,70),report)
        self.assertEqual((report["status"],report["quality_pass"],report["cache_free"]),
                         ("cap_unobserved",True,True))
        self.assertEqual(report["reasoning_saved"],0)
        def send(body):
            data = answer(body)
            if json.loads(body)["reasoning_budget_tokens"] == 128:
                data["usage"]["input_tokens_details"]["cached_tokens"] = 80
            return data
        report = {}
        with self.assertRaisesRegex(Stop,"thinking_cache"):
            t.exercise(send,report)
        self.assertEqual(report["status"],"cache_conflict")
        self.assertFalse(report["cache_free"])
        self.assertEqual(report["arms"]["limited"]["cached_tokens"],320)
        self.assertNotIn("client_delta_ns",report)

    def test_quality_failures_preserve_other_samples(self):
        for i,path,bad in (
            (0,("output",1,"content",0,"text"),"yes DO_NOT_LOG"),
            (1,("status",),"incomplete"),
            (2,("output",1,"status"),"incomplete"),
            (3,("incomplete_details",),{"reason":"max_output_tokens"}),
            (4,("output",1,"content",0,"text"),'{"count":3.0,"sum":76}'),
            (5,("output",1,"content",0,"text"),'{"count":0,"count":3,"sum":76}'),
            (6,("output",1,"name"),"other"),
            (7,("output",1,"arguments"),'{"cost":109,"route":"BLUE","extra":false}'),
            (7,("output",1,"arguments"),'{"cost":110,"route":"RED"}'),
            (7,("output",1,"arguments"),'{"cost":NaN,"route":"BLUE"}'),
            (7,("output",1,"call_id"),""),
            (7,("output",1,"arguments"),None),
            (7,("output",1,"arguments"),"duplicate_call"),
            (0,("status",),"length")):
            with self.subTest(i=i,path=path,bad=bad):
                calls = []
                def send(body):
                    data = answer(body)
                    calls.append(body)
                    if len(calls) == i+1:
                        obj = data
                        for key in path[:-1]:
                            obj = obj[key]
                        if bad == "duplicate_call":
                            data["output"].append(obj)
                        elif bad == "length":
                            data["usage"].update(output_tokens=1024,total_tokens=1104)
                        else:
                            obj[path[-1]] = bad
                    return data
                report = {}
                with self.assertRaisesRegex(Stop,"^thinking_quality$"):
                    t.exercise(send,report)
                self.assertEqual(len(calls),8)
                self.assertFalse(report["quality_pass"])
                self.assertEqual(sum(r["correct"] for r in report["arms"].values()),7)
                self.assertNotIn("DO_NOT_LOG", json.dumps(report))

    def test_protocol_and_budget(self):
        for mutation, code in (
                (lambda r:r.update(model="other"),"response"),
                (lambda r:r.pop("cache_persist"),"cache_persist"),
                (lambda r:r.update(cache_persist=True),"cache_persist"),
                (lambda r:r.update(cache_persist=0),"cache_persist"),
                (lambda r:r.update(cache_persist=None),"cache_persist"),
                (lambda r:r.update(error="DO_NOT_LOG"),"response"),
                (lambda r:r["usage"].update(total_tokens=5),"usage"),
                (lambda r:r["usage"].pop("output_tokens_details"),"usage"),
                (lambda r:r["usage"]["output_tokens_details"].update(reasoning_tokens=True),"usage"),
                (lambda r:r["usage"].update(input_tokens=79,total_tokens=225),"input")):
            with self.subTest(code=code):
                report = {}
                def send(body):
                    data = answer(body)
                    if json.loads(body)["reasoning_budget_tokens"] == 128:
                        mutation(data)
                    return data
                with self.assertRaisesRegex(Stop,"^thinking_"+code+"$"):
                    t.exercise(send,report)
                self.assertEqual(report["status"],"partial")
                self.assertNotIn("DO_NOT_LOG",json.dumps(report))

    def test_overrun_keeps_all_measurements_without_cap_claim(self):
        for overrun in (129, 256):
            calls = []
            def send(body):
                calls.append(body)
                return answer(body, overrun if len(calls) == 2 else None)
            report = {}
            with self.assertRaisesRegex(Stop,"^thinking_budget_unverified$"):
                t.exercise(send,report)
            self.assertEqual(len(calls),8)
            self.assertEqual(report["status"],"budget_unverified")
            self.assertTrue(report["quality_pass"])
            self.assertEqual(report["cases"][0]["limited"]["reasoning_tokens"],overrun)
            self.assertEqual(report["arms"]["limited"]["reasoning_tokens"],overrun+384)
            self.assertEqual(report["budget_overruns"],1)
            self.assertNotIn("cap_pairs",report)
            self.assertNotIn("reasoning_saved",report)
            self.assertNotIn("client_delta_ns",report)

    def test_silent_thinking_off(self):
        report = {}
        with self.assertRaisesRegex(Stop,"^thinking_unverified$"):
            t.exercise(lambda body:answer(body,0),report)
        self.assertEqual(report["status"],"thinking_unverified")

    def test_usage_alone_cannot_prove_thinking(self):
        def send(body):
            data = answer(body)
            data["output"][0]["summary"] = []
            return data
        report = {}
        with self.assertRaisesRegex(Stop,"^thinking_unverified$"):
            t.exercise(send,report)
        self.assertEqual(report["status"],"thinking_unverified")

    def test_transport_stop(self):
        report = {}
        def send(body):
            raise Stop("transport")
        with self.assertRaisesRegex(Stop,"^transport$"):
            t.exercise(send,report)
        self.assertEqual(report["arms"]["default"]["requests"],0)
