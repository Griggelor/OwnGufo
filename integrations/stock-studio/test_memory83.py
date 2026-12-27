"""Strict admission between Windows calls. Synthetic counters, no GPU load."""
import unittest
from unittest.mock import Mock, patch

from adapter_config import NATIVE81
import budget67 as b
import memory_watch as m
import test_g66
from test_memory81r1 import host_snapshot
from test_runtime72 import GOOD, MIB, gpu_counter
from test_watch80r import A, B, partial


class StrictProbeOrder(unittest.TestCase):
    def setUp(self):
        self.logs = []
        self.proc = Mock(pid=123, _handle=99)
        self.proc.poll.return_value = None
        self.host = host_snapshot()
        self.clock = patch.object(m.time, "monotonic", return_value=20.0)
        self.clock.start()
        self.addCleanup(self.clock.stop)
        self.watch = m._Watch(self.proc, self.logs.append, strict=True)
        self.watch.check(GOOD)
        self.assertTrue(self.watch.admits())

    def poll(self, gpu):
        gpu.close = Mock()
        with patch.object(m, "_Host", return_value=self.host), patch.object(m, "_Gpu", return_value=gpu), \
                patch.object(self.watch.wake, "wait", side_effect=lambda _: self.watch.stop.set()):
            self.watch.run()

    def test_strict_host_loss_stops_before_system_commit_query(self):
        self.host.memory.side_effect = lambda _: 0
        self.poll(Mock())
        self.proc.kill.assert_called_once()
        self.assertIn("reason=host_unknown", self.logs[0])
        self.host.performance.assert_not_called()

    def test_invalid_local_limit_stops_before_system_commit_query(self):
        self.host = host_snapshot(local=(64 << 30) + 1)
        self.poll(Mock())
        self.proc.kill.assert_called_once()
        self.assertIn("reason=host_unknown", self.logs[0])
        self.host.performance.assert_not_called()

    def check_dedicated_entry(self, gpu, expected):
        observed = []
        array = gpu.array

        def inspect(counter, fmt, size, count, buffer):
            if counter == 0x10 and buffer is None:
                # The caller can block here, check the exact admission state.
                observed.append(self.watch.admits())
            return array(counter, fmt, size, count, buffer)

        gpu.array = inspect
        self.poll(gpu)
        self.assertEqual(observed, [expected])
        self.assertEqual(self.watch.admits(), expected)
        self.proc.kill.assert_not_called()

    def test_missing_shared_revokes_before_dedicated_query(self):
        self.check_dedicated_entry(gpu_counter([(A, 74000)], []), False)
        self.assertIn("max_gpu_dedicated_mib=74000", self.logs[-1])
        self.assertIn("max_gpu_shared_mib=unknown", self.logs[-1])

    def test_partial_shared_revokes_before_dedicated_query(self):
        self.check_dedicated_entry(partial([(A, 0), (B, 4095)]), False)
        self.assertEqual(self.watch.lost, 1)
        self.watch.check(GOOD)
        self.assertTrue(self.watch.admits())
        self.assertEqual(self.watch.lost, 0)

    def test_zero_shared_retains_fresh_admission(self):
        self.check_dedicated_entry(gpu_counter([(A, 74000)], [(A, 0)]), True)
        self.assertIn("max_gpu_shared_mib=0", self.logs[-1])

    def test_non_strict_guard_still_checks_global_commit_on_local_loss(self):
        self.watch = m._Watch(self.proc, self.logs.append, guard=True)
        self.host.memory.side_effect = lambda _: 0

        def pressure(out, size):
            out._obj.page_size, out._obj.limit, out._obj.committed = MIB, 16384, 8193
            return 1

        self.host.performance.side_effect = pressure
        self.poll(Mock())
        self.proc.kill.assert_called_once()
        self.assertIn("reason=commit", self.logs[0])


class Preflight(unittest.TestCase):
    setUp = test_g66.Launch.setUp
    launch = test_g66.Launch.launch

    def run_preflight(self, snapshots, *, blocked):
        host = host_snapshot()
        samples = iter(snapshots)

        def status(out):
            ram, local = next(samples)
            out._obj.total, out._obj.available = 32 << 30, ram
            out._obj.page, out._obj.page_free = 64 << 30, local
            return 1

        host.memory.side_effect = status
        self.started.clear()
        with patch.object(b, "_Host", return_value=host), \
                patch.object(b, "_gpu", return_value=(96 << 30, 0, 94 << 30, 0)):
            if blocked:
                with self.assertRaisesRegex(ValueError, blocked):
                    self.launch(NATIVE81, ["-c131072"])
                self.assertFalse(self.started)
            else:
                self.assertEqual(self.launch(NATIVE81, ["-c131072"]), 0)
                self.assertEqual(len(self.started), 1)
                self.assertTrue(self.started[0][0].strict_vram)
        self.assertEqual(host.memory.call_count, 2)
        host.performance.assert_called_once()

    def test_complementary_pressure_cannot_grant_admission(self):
        floor = 10 << 30
        self.run_preflight([(floor, floor - 1), (floor - 1, floor)], blocked="ram_low, commit_low")

    def test_each_local_reading_at_and_around_floor(self):
        floor = 10 << 30
        for position, field in enumerate(("ram", "commit", "ram", "commit")):
            for delta in (-1, 0, 1):
                with self.subTest(position=position, delta=delta):
                    values = [floor] * 4
                    values[position] += delta
                    self.run_preflight([values[:2], values[2:]],
                                       blocked=field + "_low" if delta < 0 else None)

    def test_invalid_local_bounds_are_unknown(self):
        good = 12 << 30
        self.run_preflight([(good, 65 << 30), (good, good)], blocked="commit_unknown")
        self.run_preflight([(good, good), (33 << 30, good)], blocked="ram_unknown")


class Headroom(unittest.TestCase):
    def test_all_limits_must_hold_together(self):
        from itertools import product
        floor = 10 << 30
        readings = [None, 0, floor-1, floor, floor+1]
        host = object.__new__(m._Host)
        class Memory:
            def __init__(self, ram, commit):
                self.total = 0 if ram is None else 32 << 30
                self.available = ram
                self.page = 0 if commit is None else 64 << 30
                self.page_free = commit

        def perf(out, _):
            if system is None:
                return 0
            out._obj.page_size, out._obj.limit, out._obj.committed = 1, 32 << 30, (32 << 30)-system
            return 1

        host.performance = perf
        for r1,c1,system,r2,c2 in product(readings, repeat=5):
            pair = iter((Memory(r1,c1), Memory(r2,c2)))
            host.status = lambda: next(pair)
            ram, commit = b._host_limits(host)
            self.assertEqual(ram, None if None in (r1,r2) else min(r1,r2))
            self.assertEqual(commit, None if None in (c1,c2,system) else min(c1,c2,system))
