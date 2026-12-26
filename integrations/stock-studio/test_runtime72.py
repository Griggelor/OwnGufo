"""G72 guard regressions. Use synthetic counters, never real memory pressure."""
import ctypes as c
import subprocess
import sys
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import memory_watch as m
import win_guard


MIB = 1 << 20
GOOD = (9000, 9000, 0, 0, 74000, 128)


def gpu_counter(dedicated, shared):
    """Two PDH arrays, each with its own instance order and identity."""
    gpu = object.__new__(m._Gpu)
    gpu.prefix = "pid_123_"
    gpu.counters = (0x10, 0x20)
    gpu.query = 1
    gpu.collect = lambda _: 0

    def array(counter, fmt, size, count, buffer):
        if buffer is None:
            size._obj.value = 4096
            return 0x800007D2
        entries = dedicated if counter == 0x10 else shared
        count._obj.value = len(entries)
        rows = (m._Item * len(entries)).from_buffer(buffer)
        for i, (name, value) in enumerate(entries):
            ptr = c.addressof(buffer) + 512 + 256 * i
            label = c.create_unicode_buffer(name)
            c.memmove(ptr, label, c.sizeof(label))
            rows[i].name = ptr
            rows[i].value = m._Value(0, value * MIB)
        return 0

    gpu.array = array
    return gpu


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.proc = Mock(pid=123, _handle=99)
        self.proc.poll.return_value = None
        self.log = []
        self.watch = m._Watch(self.proc, self.log.append, strict=True)

    def test_require_the_same_instances_but_ignore_order_and_other_pids(self):
        a, b = "pid_123_luid_0_phys_0", "PID_123_luid_1_phys_0"
        gpu = gpu_counter([(a, 70000), (b, 4000), ("pid_1234_other", 999)],
                          [(b.lower(), 128), (a, 0)])
        self.assertEqual(gpu.read(), (74000 * MIB, 128 * MIB))
        self.watch.check(GOOD)
        for rows in ([(a, 128)], [(a, 128), ("pid_123_luid_2_phys_0", 0)]):
            gpu = gpu_counter([(a, 70000), (b, 4000)], rows)
            values = GOOD[:4] + m._values(self.proc, None, gpu)[4:]
            self.watch.check(values)
            self.assertFalse(self.watch.admits())
            self.watch.record("idle", values, 1)
        self.assertEqual(self.watch.window_pairs, 0)
        self.proc.kill.assert_not_called()
        self.watch.check(GOOD)
        self.assertTrue(self.watch.admits())

    def test_unpaired_shared_pressure_still_stops_immediately(self):
        gpu = gpu_counter([("pid_123_gpu_a", 74000)], [("pid_123_gpu_b", 4096)])
        self.watch.check(GOOD[:4] + m._values(self.proc, None, gpu)[4:])
        self.proc.kill.assert_called_once()
        self.assertIn("reason=shared", self.log[-1])

    def run_sample(self, watch, host, gpu):
        with patch.object(m, "_Host", return_value=host), patch.object(m, "_Gpu", return_value=gpu), \
                patch.object(watch.wake, "wait", side_effect=lambda _: watch.stop.set()):
            watch.run()

    def test_host_trip_precedes_optional_counters_with_real_child(self):
        with win_guard.child([sys.executable, "-c", "import time; time.sleep(20)"]) as proc:
            host, gpu = Mock(), Mock()
            host.ram.return_value = 8192 * MIB
            host.commit.return_value = 8192 * MIB - 1
            host.private.return_value = 0
            gpu.read.return_value = (74000 * MIB, 128 * MIB)
            watch = m._Watch(proc, self.log.append, strict=True)
            self.run_sample(watch, host, gpu)
            self.assertNotEqual(proc.wait(timeout=4), 0)
            self.assertIn("reason=commit", self.log[0])
            self.assertIn("min_commit_free_mib=8191", self.log[-1])
            gpu.read.assert_not_called()
            host.private.assert_not_called()

    def test_slow_pdh_cannot_refresh_an_old_host_sample(self):
        host, gpu = Mock(), Mock()
        host.ram.return_value = host.commit.return_value = 9000 * MIB
        host.private.return_value = 0
        now = [10.0]

        def delayed():
            now[0] += 1.01
            return 74000 * MIB, 128 * MIB

        gpu.read.side_effect = delayed
        with patch.object(m.time, "monotonic", side_effect=lambda: now[0]):
            watch = m._Watch(self.proc, self.log.append, strict=True)
            watch.check(GOOD)
            self.run_sample(watch, host, gpu)
            self.assertFalse(watch.admits())
            self.assertEqual(watch.window_pairs, 0)
            self.assertIn("gpu_pairs=0", self.log[-2])
            self.proc.kill.assert_not_called()

    def overlap(self, initial, phases, shared=700):
        host, gpu = Mock(), Mock()
        host.ram.return_value = host.commit.return_value = 9000 * MIB
        host.private.return_value = 0
        self.watch.phase(initial)

        def read():
            if gpu.read.call_count == 1:
                for phase in phases:
                    self.watch.phase(phase)
                self.log.append("event=adapter_input")
                return 74000 * MIB, shared * MIB
            return 74000 * MIB, 128 * MIB

        gpu.read.side_effect = read
        self.run_sample(self.watch, host, gpu)
        return [s for s in self.log if s.startswith("event=memory ")]

    def test_ready_read_crossing_chat_is_replaced_before_wait(self):
        samples = self.overlap("ready", ("chat",))
        self.assertEqual(len(samples), 1)
        self.assertIn("phase=chat samples=1", samples[0])
        self.assertIn("gpu_shared_mib=128", samples[0])
        self.assertIn("max_gpu_shared_mib=700", self.log[-1])
        self.assertIn("max_gpu_shared_mib=128", self.log[-2])
        self.assertIn("peak_since_ready_mib=700", samples[0])
        self.assertIn("peak_since_ready_mib=700", self.log[-1])

    def test_monitor_phase_change_does_not_wait_for_pending_gpu(self):
        started, resume, sampled = (threading.Event() for _ in range(3))
        host, gpu = Mock(), Mock()
        host.ram.return_value = host.commit.return_value = 9000 * MIB
        host.private.return_value = 0

        def read():
            if gpu.read.call_count == 1:
                started.set()
                resume.wait(3)
                return 74000 * MIB, 700 * MIB
            return 74000 * MIB, 128 * MIB

        def note(line):
            self.log.append(line)
            if line.startswith("event=memory ") and "phase=chat" in line:
                sampled.set()

        gpu.read.side_effect = read
        with patch.object(m, "os", SimpleNamespace(name="nt", getpid=m.os.getpid)), \
                patch.object(m, "_Host", return_value=host), patch.object(m, "_Gpu", return_value=gpu), \
                m.monitor(self.proc, note, strict=True) as watch:
            try:
                self.assertTrue(started.wait(2))
                watch.phase("chat")
                self.log.append("event=adapter_input")
            finally:
                resume.set()
            self.assertTrue(sampled.wait(2))
        self.assertEqual(self.log[0], "event=adapter_input")
        self.assertIn("phase=chat samples=1", self.log[1])
        self.assertIn("phase_overlaps=1", self.log[-1])

    def test_stalled_publication_closes_admission(self):
        self.watch.check(GOOD)
        with patch.object(m, "_TIMEOUT_SECONDS", 0.001), self.watch._publish:
            self.watch.phase("chat")
        self.assertTrue(self.watch.failed.is_set())
        self.assertFalse(self.watch.admits())

    def test_fast_calibration_reentry_does_not_restore_old_sample(self):
        samples = self.overlap("prepare", ("idle", "prepare"))
        self.assertEqual(len(samples), 1)
        self.assertIn("phase=prepare samples=1", samples[0])
        self.assertIn("gpu_shared_mib=128", samples[0])

    def test_cross_phase_spike_still_kills_before_resampling(self):
        samples = self.overlap("idle", ("chat",), shared=4096)
        self.proc.kill.assert_called_once()
        self.assertFalse(self.watch.admits())
        self.assertIn("reason=shared", self.log[1])
        self.assertIn("max_gpu_shared_mib=4096", self.log[-1])
        self.assertEqual(samples, [])

    def test_monitor_gap_cannot_recover_before_supervisor_polls(self):
        self.watch.check(GOOD)
        self.watch.last_check -= 5.1
        self.watch.check(GOOD)
        self.assertFalse(self.watch.admits())
        self.proc.kill.assert_called_once()
        self.assertIn("reason=monitor", self.log[-1])

    def test_stop_stays_terminal_even_if_diagnostics_fail(self):
        self.watch.note = Mock(side_effect=OSError("private"))
        self.watch.check((0,) + GOOD[1:])
        self.watch.check(GOOD)
        self.proc.kill.assert_called_once()
        self.assertFalse(self.watch.verified.is_set())
        self.assertFalse(self.watch.admits())

    def test_readiness_waiter_observes_the_new_timestamp(self):
        self.watch.last_check -= 2
        publish = self.watch.verified.set
        observed = []

        def notify():
            publish()
            observed.append(self.watch.admits())

        with patch.object(self.watch.verified, "set", side_effect=notify):
            self.watch.check(GOOD)
        self.assertEqual(observed, [True])

    def test_unterminated_instance_name_is_not_a_valid_pair(self):
        gpu = gpu_counter([("pid_123_a", 74000)], [("pid_123_a", 128)])
        array = gpu.array

        def truncate(*args):
            status = array(*args)
            buffer = args[-1]
            if buffer is not None:
                # The last reported byte precedes the terminator.
                args[2]._obj.value = 512 + len("pid_123_a") * c.sizeof(c.c_wchar)
            return status

        gpu.array = truncate
        self.assertEqual(gpu.read(), (None, None))

    def test_four_unmatched_samples_after_readiness_are_terminal(self):
        self.watch.check(GOOD)
        gpu = gpu_counter([("pid_123_a", 74000)], [("pid_123_b", 128)])
        for _ in range(3):
            self.watch.check(GOOD[:4] + m._values(self.proc, None, gpu)[4:])
        self.proc.kill.assert_not_called()
        self.watch.check(GOOD[:4] + m._values(self.proc, None, gpu)[4:])
        self.proc.kill.assert_called_once()
        self.assertIn("reason=gpu_unknown", self.log[-1])

    def test_failed_job_close_cannot_report_success(self):
        kernel, ntdll = Mock(), Mock()
        kernel.CloseHandle.return_value = 0
        ntdll.NtResumeProcess.return_value = 0
        with patch.object(win_guard, "os", SimpleNamespace(name="nt", environ={})), \
                patch.object(c, "WinDLL", side_effect=[kernel, ntdll], create=True), \
                patch.object(subprocess, "Popen", return_value=self.proc):
            with self.assertRaises(OSError):
                with win_guard.child(["private"]):
                    pass
        self.proc.kill.assert_called_once()
        self.proc.wait.assert_called_once()

    def test_windows_job_cleanup_has_bounded_exit_confirmation(self):
        kernel, ntdll = Mock(), Mock()
        ntdll.NtResumeProcess.return_value = 0
        self.proc.kill.side_effect = PermissionError
        self.proc.wait.side_effect = subprocess.TimeoutExpired(["private"], 10)
        with patch.object(win_guard, "os", SimpleNamespace(name="nt", environ={})), \
                patch.object(c, "WinDLL", side_effect=[kernel, ntdll], create=True), \
                patch.object(subprocess, "Popen", return_value=self.proc):
            with self.assertRaises(OSError) as exc:
                with win_guard.child(["private"]):
                    pass
        self.assertNotIn("private", str(exc.exception))
        kernel.CloseHandle.assert_called_once_with(kernel.CreateJobObjectW.return_value)
        self.assertGreater(self.proc.wait.call_args.kwargs["timeout"], 0)


if __name__ == "__main__":
    unittest.main()
