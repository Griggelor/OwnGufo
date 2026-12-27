"""Independent Chat tool envelopes. No model or external effects."""
from copy import deepcopy
import json
import unittest

import tool79


def envelope(*raw):
    calls = [dict(id=f"call-{i}", type="function", function=dict(name="record", arguments=text))
             for i, text in enumerate(raw)]
    msg = dict(role="assistant", tool_calls=calls)
    return dict(choices=[dict(message=msg, finish_reason="tool_calls")])


class BufferedToolTests(unittest.TestCase):
    def reject(self, data, code, **options):
        touched = []
        with self.assertRaises(tool79.Invalid) as error:
            for obj in tool79.check(data, **{"stream": False, **options}):
                touched.append(obj)
        self.assertEqual(touched, [])
        self.assertEqual((error.exception.code, str(error.exception)), (code, code))

    def test_batch_is_atomic_and_id_scope_is_one_reply(self):
        data = envelope('{"x":1}', '{"x":1}')
        msg = data["choices"][0]["message"]
        for _ in range(2):
            self.assertEqual(tool79.check(data, stream=False), ({"x": 1}, {"x": 1}))
        msg["tool_calls"][1]["id"] = "call-0"
        self.reject(data, "tool_count")
        self.reject(envelope("{}", '{"private":'), "tool_arguments")
        self.reject(envelope(), "tool_count")

    def test_missing_and_ambiguous_envelopes(self):
        for obj in (None, {}, {"choices": [None]}, {"choices": []}, {"choices": [{}]},
                    dict(envelope("{}"), error={}), dict(envelope("{}"), object="chat.completion.chunk")):
            self.reject(obj, "finish")
        for stream in (True, None, 0, "false"):
            self.reject(envelope("{}"), "finish", stream=stream)
        for finish in ("length", None, "stop", "content_filter"):
            data = envelope("{}")
            data["choices"][0]["finish_reason"] = finish
            self.reject(data, "finish")
        data = envelope("{}")
        data["choices"][0]["delta"] = {}
        self.reject(data, "finish")
        data = envelope("{}")
        data["choices"] *= 2
        self.reject(data, "finish")
        for override in ({"role": "user"}, {"function_call": {}}, {"refusal": "private"}):
            data = envelope("{}")
            data["choices"][0]["message"].update(override)
            self.reject(data, "answer")

    def test_names_and_ids(self):
        for override in ({"id": ""}, {"id": None}, {"id": "/"}, {"id": "a"*129},
                         {"type": "legacy"}, {"function": []}, {"function": {"name": " "}}):
            data = envelope("{}")
            data["choices"][0]["message"]["tool_calls"][0].update(override)
            self.reject(data, "tool_identity")
        data = envelope("{}")
        data["choices"][0]["message"]["tool_calls"][0]["id"] = "_A-9"*32
        self.assertEqual(tool79.check(data, stream=False), ({},))

    def test_duplicate_keys_in_nested_argument_objects(self):
        for raw in ('{"a":1,"a":2}', r'{"items":[{"x":0,"\u0078":0}]}'):
            self.reject(envelope(raw), "duplicate_json")

    def test_non_json_or_unusable_values(self):
        for raw in ("", "[]", "true", None, {}, 'null', '{"a":1}{"a":2}', '{"a":1}{}{}',
                    '{"n":NaN}', '{"n":[Infinity]}', '{"n":-Infinity}', '{"n":1e9999}',
                    r'{"a":["\ud800"]}', r'{"\udc00":0}', '{"a":"\ud800"}',
                    '{"items":[' + '1,'*128, '{"x":' + '['*2000 + '0' + ']'*1999 + '}'):
            with self.subTest(case=repr(raw)[:32]):
                self.reject(envelope(raw), "tool_arguments")

    def test_exact_loops_only_for_invalid_arguments(self):
        for raw in ('{"secret":0}'*2, ' \n' + '{"a":1} \r\n'*8,
                    '{"s":"' + 'private fragment '*11, '{"s":"' + '🙂'*9):
            self.reject(envelope(raw), "tool_loop")
        for raw in ('{"s":"abcabc', '{"s":"abcabcabcX', '{"s":"prefixabcabcabc',
                    '{"a":1}{"a":1}{"a":2}', '{"a":1}{"a":1}{'):
            self.reject(envelope(raw), "tool_arguments")

    def test_valid_repetition_content_and_parallel_calls_are_untouched(self):
        obj = {"a": [{"a": "x"*100}]*100, "b": [0]*200, "s": '{"secret":0}'*30}
        data = envelope(json.dumps(obj), r'{"s":"\ud83d\ude42"}')
        msg = data["choices"][0]["message"]
        msg.update(content='{"broken":'*1000, reasoning_content='a'*100000)
        before = deepcopy(data)
        args = tool79.check(data, stream=False)
        self.assertEqual(args, (obj, {"s": "🙂"}))
        self.assertEqual(data, before)

    def test_utf8_budget_is_inclusive_and_never_truncates(self):
        for limit in (256, 65536):
            raw = '{"x":"é"}'
            exact = raw.ljust(limit-1)
            self.assertEqual(len(exact.encode()), limit)
            self.assertEqual(tool79.check(envelope(exact), stream=False, max_bytes=limit), ({"x":"é"},))
            self.reject(envelope(exact + " "), "tool_arguments", max_bytes=limit)


if __name__ == "__main__":
    unittest.main()
