"""A final sample can prove pressure, never new clearance. No GPU or network."""
from contextlib import nullcontext
import os
from pathlib import Path
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import memory_watch as m
import prefill82 as lab
from test_labcheck84 import transcript
from test_memory81r1 import host_snapshot
from test_runtime72 import GOOD, MIB
from test_watch80r import A, B, partial


class Shutdown(unittest.TestCase):
    def setUp(self):
        self.proc = Mock(pid=123, returncode=0)
        self.proc.poll.return_value = 0
        self.logs = []

    def sample(self, host, gpu, *, strict=True):
        watch = m._Watch(self.proc, self.logs.append, strict=strict, guard=True)
        watch.check(GOOD)
        with patch.object(m, "_Host", return_value=host), patch.object(m, "_Gpu", return_value=gpu):
            if gpu is None:
                probe = host.memory.side_effect

                def finish(out):
                    watch.stop.set()
                    return probe(out)

                host.memory.side_effect = finish
            else:
                gpu.collect = lambda _: watch.stop.set() or 0
            watch.run()
        self.proc.kill.assert_not_called()
        return watch

    def test_last_host_limits(self):
        floor = 8192 * MIB
        for ram, commit, reason in ((floor-1, floor, "ram"), (floor, floor-1, "commit"),
                                    (floor, floor, None)):
            with self.subTest(reason=reason):
                self.logs.clear()
                watch = self.sample(host_snapshot(ram, commit), None)
                self.assertEqual(watch.failed.is_set(), bool(reason))
                if reason:
                    self.assertIn("reason=" + reason, self.logs[0])

    def test_partial_shared_without_strict(self):
        gpu = partial([(A, 0), (B, 4096)])
        watch = self.sample(host_snapshot(), gpu, strict=False)
        self.assertTrue(watch.failed.is_set())
        self.assertIn("reason=shared", self.logs[0])
        self.assertIn("max_gpu_shared_mib=unknown", self.logs[-1])

    def test_final_system_limit_and_disappearing_host_counters(self):
        host = host_snapshot()

        def pressure(out, size):
            out._obj.page_size, out._obj.limit, out._obj.committed = 4096, 4 << 20, (2 << 20) + 1
            return 1

        host.performance.side_effect = pressure
        self.assertTrue(self.sample(host, None).failed.is_set())
        self.assertIn("reason=commit", self.logs[0])
        self.assertIn("min_commit_free_mib=8191", self.logs[-1])
        host.memory.side_effect = lambda _: 0
        self.assertFalse(self.sample(host, None).failed.is_set())
        host.performance.assert_called_once()

    def lab_run(self, shared):
        # The child finishes while the sampler is inside PDH. Complete that
        # exact query only when the monitor starts its bounded shutdown.
        started = threading.Event()
        gpu = Mock(partial_shared_stop=False)
        create = m._Watch

        def make(*args, **kwargs):
            self.watch = create(*args, **kwargs)
            return self.watch

        def read():
            started.set()
            if not self.watch.stop.wait(3):
                raise RuntimeError("missing stop")
            return 72000 * MIB, shared

        def finish(timeout):
            self.assertTrue(started.wait(2))
            return transcript(), None

        gpu.read.side_effect = read
        self.proc.communicate.side_effect = finish
        host = host_snapshot()
        with patch.dict(os.environ, SYSTEMROOT=str(Path.cwd())), \
                patch.object(m, "os", SimpleNamespace(name="nt", getpid=os.getpid)), \
                patch.object(m, "_Watch", side_effect=make), patch.object(m, "_Host", return_value=host), \
                patch.object(m, "_Gpu", return_value=gpu), patch.object(lab, "capacity"), \
                patch.object(lab.win_guard, "child", return_value=nullcontext(self.proc)):
            return lab.execute(Path.cwd(), False, "reuse")

    def test_last_shared_trip_invalidates_successful_operator(self):
        with self.assertRaisesRegex(lab.Stop, "^memory_stop_shared$"):
            self.lab_run(4096 * MIB)
        self.assertTrue(self.watch.failed.is_set())
        self.proc.kill.assert_not_called()

    def test_late_pair_cannot_grant_clearance_or_count_as_observed(self):
        for shared in (4096 * MIB - 1, None):
            with self.subTest(shared=shared):
                self.assertFalse(self.lab_run(shared)["gpu_pair_observed"])
                self.assertFalse(self.watch.admits())
                self.assertEqual(self.watch.count, 0)

    def test_unconfirmed_join_fails_closed_without_blocking_output(self):
        worker = Mock()
        worker.is_alive.return_value = True
        note = Mock()
        with patch.object(m, "os", SimpleNamespace(name="nt")), \
                patch.object(m.threading, "Thread", return_value=worker):
            with m.monitor(self.proc, note, strict=True) as watch:
                watch.check(GOOD)
                self.assertTrue(watch.admits())
            worker.join.assert_called_once_with(timeout=1)
            self.assertTrue(watch.unhealthy())
            self.assertFalse(watch.verified.is_set())
            note.assert_not_called()
