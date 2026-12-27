"""G81R1 guard ordering and passive Windows observations, without memory pressure."""
import threading
import unittest
from unittest.mock import Mock, patch

import memory_watch as m
from test_runtime72 import MIB, gpu_counter
from test_watch80r import partial, A, B


def host_snapshot(ram=12288*MIB, local=20000*MIB):
    host = object.__new__(m._Host)

    def status(out):
        out._obj.total, out._obj.available = 32 << 30, ram
        out._obj.page, out._obj.page_free = 64 << 30, local
        return 1

    def system(out, size):
        out._obj.page_size, out._obj.limit, out._obj.committed = 4096, 8 << 20, 4 << 20
        return 1

    host.memory, host.performance = Mock(side_effect=status), Mock(side_effect=system)
    host.private, host.handles = Mock(return_value=MIB), Mock(return_value=90)
    return host


class GuardOrder(unittest.TestCase):
    def run_watch(self, host, gpu, *, strict=True):
        self.lines = []
        proc = Mock(pid=123, _handle=99)
        proc.poll.return_value = None
        watch = m._Watch(proc, self.lines.append, strict=strict, guard=True)
        gpu.close = Mock()
        with patch.object(m, "_Host", return_value=host), patch.object(m, "_Gpu", return_value=gpu), \
                patch.object(watch.wake, "wait", side_effect=lambda _: watch.stop.set()):
            watch.run()
        return watch

    def test_one_local_snapshot_per_poll_no_reuse(self):
        host = host_snapshot()
        self.assertEqual(m._host_values(host), (12288, 16384))
        host.memory.side_effect = lambda _: 0
        self.assertEqual(m._host_values(host), (None, None))
        self.assertEqual(host.memory.call_count, 2)
        self.assertEqual(host.performance.call_count, 2)

    def test_ram_and_local_commit_pressure_precede_system_call(self):
        for reason in ("ram", "commit"):
            host = host_snapshot(**{("ram" if reason == "ram" else "local"): 8192*MIB-1})
            watch = self.run_watch(host, Mock(), strict=False)
            watch.proc.kill.assert_called_once()
            self.assertIn("reason=" + reason, self.lines[0])
            host.performance.assert_not_called()
            host.private.assert_not_called()
            host.handles.assert_not_called()

    def test_shared_pressure_precedes_dedicated_private_and_handles(self):
        for gpu in (gpu_counter([(A, 74000)], [(A, 4096)]), partial([(A, 0), (B, 4096)])):
            host = host_snapshot()
            gpu.array = Mock(wraps=gpu.array)
            watch = self.run_watch(host, gpu)
            watch.proc.kill.assert_called_once()
            self.assertIn("reason=shared", self.lines[0])
            self.assertEqual({call.args[0] for call in gpu.array.call_args_list}, {0x20})
            host.private.assert_not_called()
            host.handles.assert_not_called()

    def test_loss_invalidates_clearance_before_private_probe(self):
        host = host_snapshot()
        gpu = gpu_counter([(A, 74000)], [(B, 12)])
        proc = Mock(pid=123, _handle=99)
        proc.poll.return_value = None
        watch = m._Watch(proc, lambda _: None, strict=True)
        watch.check((9000, 9000, 0, 0, 74000, 128))
        started, release = threading.Event(), threading.Event()

        def blocked(_):
            started.set()
            release.wait(3)
            return MIB

        host.private.side_effect = blocked
        gpu.close = Mock()
        with patch.object(m, "_Host", return_value=host), patch.object(m, "_Gpu", return_value=gpu):
            worker = threading.Thread(target=watch.run)
            worker.start()
            try:
                self.assertTrue(started.wait(2))
                self.assertFalse(watch.admits())
            finally:
                watch.stop.set()
                release.set()
                worker.join(2)
            self.assertFalse(worker.is_alive())
            proc.kill.assert_not_called()

    def test_slow_handle_does_not_restore_admission_or_allow_another_poll(self):
        host = host_snapshot()
        tick = [1.0]

        def delayed(_):
            tick[0] += 5.25
            return 500

        host.handles.side_effect = delayed
        with patch.object(m.time, "monotonic", side_effect=lambda: tick[0]):
            watch = self.run_watch(host, gpu_counter([(A, 74000)], [(A, 8)]))
            watch.proc.kill.assert_called_once()
            self.assertFalse(watch.admits())
            self.assertIn("reason=monitor", self.lines[0])
            self.assertIn("probe81=1,0,5250000,0,5250000", self.lines[-2])
            self.assertNotIn("handle_samples81", self.lines[-2])

    def test_boundaries_and_partial_failure_dont_grant_clearance(self):
        host = host_snapshot(8192*MIB, 8192*MIB)
        watch = self.run_watch(host, gpu_counter([(A, 74000)], [(A, 4095)]))
        self.assertTrue(watch.admits())
        self.assertIn("min_commit_free_mib=8192", self.lines[-1])
        original = host.memory.side_effect

        def failed(out):
            original(out)
            return 0

        host.memory.side_effect = failed
        watch = self.run_watch(host, Mock())
        self.assertIn("reason=host_unknown", self.lines[0])
        self.assertFalse(watch.admits())


class Observations(unittest.TestCase):
    def test_no_cross_window_or_missing_counter_pairs(self):
        from checks import field64
        log = []
        watch = m._Watch(Mock(pid=123), log.append, strict=True)
        for t, n, ram, commit, private, shared in (
                (0, 100, 10000, 12000, 5, 6), (1, 101, 10000, 11999, 6, 6),
                (2, 102, 9999, 11999, 6, 7), (3, None, 9998, 11998, 7, 8),
                (4, 105, 9997, 11997, 8, 9), (5, 106, 9996, 11996, None, 10),
                (6, 107, 9995, 11995, 10, 11), (16, 110, 9994, 11994, 11, 12)):
            watch.record("chat", (ram, commit, private, 2, 74000, shared), t, n, (20, 10))
        watch.flush_window()
        data = field64.summarize(log)["memory_sampled"]["chat"]
        self.assertEqual(data["resource_steps81"], dict(pairs=2, handles_up=2, with_commit_free_drop=1,
            with_ram_free_drop=1, with_private_rise=1, with_shared_rise=1))
        self.assertEqual(data["probe81"], dict(samples=8, guard_us=160, diagnostic_us=80,
            max_guard_us=20, max_diagnostic_us=10))
        self.assertTrue(data["handles_incomplete81"])

    def test_live_and_offline_agree_without_changing_verdict(self):
        from checks import field64
        from test_evidence73 import run81
        import field70
        lines = run81()
        windows = [i for i, line in enumerate(lines) if "memory_window phase=idle " in line]
        for i in windows:
            lines[i] += (" handle_samples81=60 first_handles81=50 last_handles81=51 min_handles81=48"
                         " max_handles81=55 probe81=60,1200,600,50,12 resource_steps81=59,8,2,4,0,1")
        live = field70.evaluate(lines, measure=True)
        self.assertEqual(live["verdict"], "pass")
        idle = live["phases"]["idle"]
        self.assertEqual(idle["probe81"]["guard_us"], 1200 * len(windows))
        self.assertEqual(idle["probe81"]["max_guard_us"], 50)
        self.assertEqual(idle["resource_steps81"]["handles_up"], 8 * len(windows))
        offline = field64.summarize(lines)["memory_sampled"]["idle"]
        for key in ("probe81", "resource_steps81"):
            self.assertEqual(idle[key], offline[key])

    def test_impossible_and_malformed_diagnostics(self):
        for raw in ("2,1,1,1,1,1", "3,2,1,1,1,1", "1,1,2,1,1,1", "1,1,1,1,-1,1"):
            out = {}
            m.handles81(out, dict(handle_samples81="3", first_handles81="12", last_handles81="13",
                min_handles81="10", max_handles81="14", gpu_pairs="3",
                probe81="3,0,secret,0,0", resource_steps81=raw), 3)
            self.assertEqual(out, dict(resource_steps81_invalid=True, probe81_invalid=True,
                                       handles_incomplete81=True))

    def test_bad_steps_cannot_discard_valid_counts_and_costs(self):
        for raw in ("3,1,1,0,0,0", "2,3,1,0,0,0", "2,1,2,0,0,0", "2,1,1,0,0,-1"):
            out = {}
            m.handles81(out, dict(handle_samples81="3", first_handles81="12", last_handles81="13",
                min_handles81="12", max_handles81="14", gpu_pairs="3",
                probe81="3,30,6,12,2", resource_steps81=raw), 3)
            self.assertTrue(out["resource_steps81_invalid"])
            self.assertNotIn("resource_steps81", out)
            self.assertEqual(out["handles81"]["high"], 14)
            self.assertEqual(out["probe81"]["diagnostic_us"], 6)
