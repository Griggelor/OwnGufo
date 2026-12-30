"""G84 filter traces and persisted Nano evidence, including legacy separation."""
from copy import deepcopy
import unittest

from checks import compare79
import filter80
from test_filter80 import pair, replay


def events(n=32768, bad=1, dense=1, retained=511, partial=1, reads=1):
    groups = ((n + 511) // 512) * 8
    data = pair(n, 1, dense, n*8-dense, dense, 0, groups, groups, 8, bad, 0)
    data[-1].update(reads84=str(reads), selective84=str(partial), retained84=str(retained))
    return data


class Selective(unittest.TestCase):
    def test_trace(self):
        for data in (events(), events(513, 2, 2), events(513, 1, 1, 0, 0, 0),
                     events(33, 1, 16, 17), events(512, 0, 0, 0, 0, 0),
                     events(32768, 5, 516, 2044, 4, 4), events(512, 1, 512, 0, 0)):
            self.assertFalse(replay(data, dict(cached_tokens=49152), dict(generation=84)), data)
            self.assertTrue(replay(data, {}, dict(generation=83)))

    def test_bad_trace(self):
        for data in (events(32768, 1, 2), events(33, 1, 17, 16),
                     events(514, 2, 504, 10, 1, 2), events(513, 2, 2, 511, 2, 2), events(512, 1, 0, 512),
                     events(512, 1, 512, 0, 0, 0), events(512, 5, 5, 2555, 5, 5),
                     pair(), events(reads="01"), events(partial=0)):
            self.assertIn("filter80_marker", replay(data, {}, dict(generation=84)), data)

    def test_mixed_tail(self):
        # Overflow at sizes 512 and 2. Exactly one group is partially replayed.
        for saved in range(515):
            trace = events(514, 2, 514-saved, saved, 1, 2)
            result = replay(trace, {}, dict(generation=84))
            self.assertEqual(not result, saved == 1 or 256 <= saved <= 511, saved)

    def test_first_four_reads(self):
        # All groups overflow. Reads must stop after [512,2,512,2].
        for saved in (513, 514, 1024, 1025, 2044):
            trace = events(514, 16, 4112-saved, saved, 4, 4)
            self.assertEqual(not replay(trace, {}, dict(generation=84)), 514 <= saved <= 1024)
        # With one-row tails, the first four reads all hit full groups.
        self.assertFalse(replay(events(513, 16, 2060, 2044, 4, 4), {}, dict(generation=84)))

    def test_persistence(self):
        row = dict(cached_tokens=49152, prefill_tokens=32768)
        run = dict(generation=84, chats=1, requests=[row])
        self.assertFalse(replay(events(), row, run))
        for scope in (row, run):
            scope["prefill_passes"] = dict(wide=dict(rows=32768, dense_rows=1, passes=1,
                                                     filtered_rows=262143, fallback_rows=1))
        self.assertTrue(filter80.validate_run(run, 1))
        compare79.grouped(run, True)
        dense = deepcopy(run)
        for scope in (dense, dense["requests"][0]):
            scope["prefill_passes"]["wide"].update(dense_rows=512, filtered_rows=261632,
                                                    fallback_rows=512)
            scope["filter80"].update(retained84=0, selective84=0)
        self.assertTrue(filter80.validate_run(dense, 1))
        for scope in (dense, dense["requests"][0]):
            scope["filter80"]["reads84"] = 0
        self.assertFalse(filter80.validate_run(dense, 1))
        for key in filter80.RECOVERY:
            broken = deepcopy(run)
            broken["requests"][0]["filter80"][key] = True
            self.assertFalse(filter80.validate_run(broken, 1))
            del broken["requests"][0]["filter80"][key]
            self.assertFalse(filter80.validate_run(broken, 1))
        self.assertFalse(filter80.validate_run(dict(run, generation=83), 1))
