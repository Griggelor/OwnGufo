import copy
import json
import unittest

import memory_watch
from checks import replay82r1 as field


class FieldReplay(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(field.FIELD.read_text("ascii"))

    def test_observed(self):
        result = field.replay(self.data)
        self.assertEqual(result["native_loads"], 2)
        self.assertEqual(result["adapter_ready_records"], 1)
        self.assertEqual(result["first"], "guard_shared_chat")
        self.assertEqual(result["observed_shared_mib"], 4654)
        self.assertEqual(result["second"], "killed_cause_unknown")

    def test_missing_duplicate_reordered(self):
        for run, rows in enumerate(self.data):
            for i, row in enumerate(rows):
                for replacement in ([], [row, row]):
                    data = copy.deepcopy(self.data)
                    data[run][i:i+1] = replacement
                    with self.assertRaises(ValueError):
                        field.replay(data)
                if i:
                    data = copy.deepcopy(self.data)
                    data[run][i-1:i+1] = [row, rows[i-1]]
                    with self.assertRaises(ValueError):
                        field.replay(data)

    def test_conflicts(self):
        for i, j, value in [(1, 3, 4097), (-2, 1, 4097), (-3, 2, 8191), (-3, 3, 8191),
                            (-3, -1, 4653), (-4, -2, 4095), (-4, 1, 291), (6, 1, True),
                            (6, 5, 4096), (-5, 0, "stop_ram")]:
            data = copy.deepcopy(self.data)
            data[0][i][j] = value
            with self.assertRaises(ValueError):
                field.replay(data)

    def test_input_filter(self):
        launch = field.RULES["launch"]
        self.assertEqual(field.project([launch, "private text", "G82 event=chat_end unix_ms=987"]),
                         [["launch"], ["end"]])
        for extra in ("G82 event=memory_stop phase=chat reason=ram action=requested",
                      "event=load_failed", "G82 event=chat_end unix_ms=987 private",
                      "[studio] attempt end reason=killed exit_code=2"):
            with self.assertRaises(ValueError):
                field.project([launch, extra])

    def test_cutoff_independent_fresh_watch(self):
        for shared, expected in ((4095, None), (4096, "shared"), (4654, "shared")):
            child = field.Child()
            watch = memory_watch._Watch(child, lambda _: None, guard=True)
            watch.phase("chat")
            watch.check((13302, 101151, None, None, 32843, shared))
            self.assertEqual(watch.stop_reason, expected)
            self.assertEqual(child.requests, int(expected is not None))
