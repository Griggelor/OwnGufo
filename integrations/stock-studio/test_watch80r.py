"""Partial PDH readings can prove a stop, never an exact total or clearance."""
import ctypes as c
import unittest
from unittest.mock import Mock, patch

import memory_watch as m
from test_runtime72 import GOOD, MIB, gpu_counter


A = "pid_123_luid_0_phys_0"
B = "pid_123_luid_1_phys_0"
C = "pid_123_luid_2_phys_0"


def partial(rows, *, broken=0, fault="status"):
    gpu = gpu_counter([(A, 70000), (B, 1000), (C, 100)], rows)
    array = gpu.array

    def read(counter, fmt, size, count, buffer):
        status = array(counter, fmt, size, count, buffer)
        if counter == 0x20 and buffer is not None:
            items = (m._Item * len(rows)).from_buffer(buffer)
            entry = items[broken]
            if fault == "status":
                entry.value.status = 2
            elif fault == "pointer":
                entry.name = 1
            elif fault == "negative":
                entry.value.large = -1
            elif fault == "one_byte":
                entry.value.large -= 1
                items[-1].value.status = 2
        return status

    gpu.array = read
    gpu.close = Mock()
    return gpu


class PartialReadings(unittest.TestCase):
    def sample(self, gpu, *, strict=True):
        proc = Mock(pid=123, _handle=99)
        proc.poll.return_value = None
        logs = []
        watch = m._Watch(proc, logs.append, strict=strict, guard=True)
        watch.check(GOOD)
        host = Mock()
        host.ram.return_value = host.commit.return_value = 12000*MIB
        host.private.return_value = 0
        with patch.object(m, "_Host", return_value=host), patch.object(m, "_Gpu", return_value=gpu), \
                patch.object(watch.wake, "wait", side_effect=lambda _: watch.stop.set()):
            watch.run()
        return watch, "\n".join(logs)

    def test_partial_pressure_stops_without_publishing_a_total(self):
        for fault in ("status", "negative", "pointer"):
            for broken in (0, 1, 2):
                rows = [(A, 2048), (B.upper(), 2048)]
                rows.insert(broken, (C, 9000))
                with self.subTest(fault=fault, broken=broken):
                    watch, log = self.sample(partial(rows, broken=broken, fault=fault))
                    watch.proc.kill.assert_called_once()
                    self.assertFalse(watch.admits())
                    self.assertIn("reason=shared", log)
                    self.assertIn("gpu_pairs=0", log)
                    self.assertIn("max_gpu_shared_mib=unknown", log)
                    self.assertNotRegex(log, r"gpu_shared_mib=\d")

    def test_guard_without_strict_still_stops_on_proven_pressure(self):
        watch, _ = self.sample(partial([(A, 0), (B, 4096)]), strict=False)
        watch.proc.kill.assert_called_once()

    def test_no_partial_clearance_or_false_stop(self):
        for gpu in (partial([(A, 4096), (B, 0)], fault="one_byte"),
                    partial([(A, 9000), ("pid_1234_luid_0_phys_0", 9000), (C, 1)]),
                    partial([(A, 0), (B, 2048), (B.upper(), 2048)])):
            watch, log = self.sample(gpu)
            watch.proc.kill.assert_not_called()
            self.assertFalse(watch.admits())
            self.assertIn("max_gpu_shared_mib=unknown", log)

    def test_partial_stop_is_not_reused_by_the_next_collection(self):
        gpu = partial([(A, 0), (B, 4096)])
        self.assertIsNone(gpu.read()[1])
        gpu.collect = lambda _: 1
        self.assertEqual(gpu.read(), (None, None))
        self.assertFalse(gpu.partial_shared_stop)
        fresh = gpu_counter([(C, 100)], [(C, 128)])
        gpu.array, gpu.collect = fresh.array, fresh.collect
        watch, log = self.sample(gpu)
        watch.proc.kill.assert_not_called()
        self.assertTrue(watch.admits())
        self.assertIn("gpu_pairs=1", log)
        self.assertIn("max_gpu_shared_mib=128", log)

    def test_unknown_local_commit_is_not_free_system_capacity(self):
        host = object.__new__(m._Host)
        def performance(out, size):
            out._obj.page_size, out._obj.limit, out._obj.committed = 4096, 8 << 20, 4 << 20
            return 1
        host.performance = performance
        for success, limit, free in ((0, 0, 0), (1, 0, 0), (1, 4 << 30, 5 << 30)):
            def memory(out):
                out._obj.page, out._obj.page_free = limit, free
                return success
            host.memory = memory
            self.assertIsNone(host.commit())

    def test_low_global_commit_stops_even_when_local_query_fails(self):
        host = object.__new__(m._Host)
        host.ram = lambda: 12 << 30
        host.memory = lambda out: 0

        def performance(out, size):
            out._obj.page_size, out._obj.limit, out._obj.committed = 4096, 8 << 20, (6 << 20)+1
            return 1

        host.performance = performance
        proc = Mock(pid=123, _handle=99)
        proc.poll.return_value = None
        logs = []
        watch = m._Watch(proc, logs.append, strict=False, guard=True)
        with patch.object(m, "_Host", return_value=host), patch.object(m, "_Gpu") as gpu, \
                patch.object(watch.wake, "wait", side_effect=lambda _: watch.stop.set()):
            watch.run()
        proc.kill.assert_called_once()
        gpu.assert_not_called()
        self.assertIn("reason=commit", logs[0])
        self.assertIn("min_commit_free_mib=unknown", logs[-1])
