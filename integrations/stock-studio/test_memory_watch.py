import ctypes as c
import os
import subprocess
import sys
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import memory_watch as m


class WatchTests(unittest.TestCase):
    def setUp(self):
        self.proc = SimpleNamespace(pid=4321, _handle=99)
        self.logs = []

    def test_idle_pressure_sequence_and_sampled_extrema(self):
        w = m._Watch(self.proc, self.logs.append)
        for t, (phase, ram) in enumerate([("load", 21000), ("chat", 20000), ("idle", 20000),
                                          ("idle", 19990), ("idle", 4091), ("idle", 3504)]):
            w.record(phase, (ram, None, t, 3, 0, None), t)
        self.assertEqual(len(self.logs), 5)
        self.assertIn("phase=idle samples=5 ram_free_mib=4091", self.logs[-2])
        self.assertIn("phase=idle samples=6 ram_free_mib=3504", self.logs[-1])
        self.assertEqual(w.extrema, [3504, None, 5, 3, 0, None])
        w.emit("idle", w.extrema, True)
        for field in ("event=memory_summary", "min_ram_free_mib=3504", "min_commit_free_mib=unknown",
                      "max_private_mib=5", "max_gpu_dedicated_mib=0", "max_gpu_shared_mib=unknown"):
            self.assertIn(field, self.logs[-1])

    def test_heartbeat_drift_loss_and_recovery(self):
        w = m._Watch(self.proc, self.logs.append)
        for t, n in [(0, 10000), (1, 9800), (2, 9488), (16, 9488), (17, 9488),
                     (18, None), (19, 9488)]:
            w.record("idle", (n,) + (None,) * 5, t)
        self.assertEqual([int(line.split("samples=")[1].split()[0]) for line in self.logs],
                         [1, 3, 5, 6, 7])

    def test_host_units_and_independent_failures(self):
        h = object.__new__(m._Host)
        def ram(out):
            self.assertEqual(out._obj.length, 64)
            out._obj.total, out._obj.available = 128 << 30, 20 << 30
            out._obj.page, out._obj.page_free = 64 << 30, 32 << 30
            return 1
        def system(out, size):
            self.assertEqual(size, 104 if c.sizeof(c.c_void_p) == 8 else 56)
            out._obj.page_size = 4096
            out._obj.limit, out._obj.committed = 5000 * 256, 2000 * 256
            return 1
        def private(handle, out, size):
            self.assertEqual(size, 80 if c.sizeof(c.c_void_p) == 8 else 44)
            out._obj.private = (19 if handle == -1 else 6000) << 20
            return 1
        h.memory, h.performance, h.process = ram, system, private
        self.assertEqual(m._values(self.proc, h, None), (20480, 3000, 6000, 19, None, None))
        h.performance = lambda *args: 0
        h.process = lambda *args: (_ for _ in ()).throw(OSError("secret"))
        self.assertEqual(m._values(self.proc, h, None), (20480,) + (None,) * 5)
        self.assertEqual(m._values(self.proc, None, None), (None,) * 6)

    def test_process_commit_can_tighten_but_not_raise_global_limit(self):
        h = object.__new__(m._Host)
        def system(out, size):
            out._obj.page_size, out._obj.limit, out._obj.committed = 4096, 8 << 20, 4 << 20
            return 1
        h.performance = system
        for free in (0, (8 << 30)-1, 8 << 30, 20 << 30):
            def status(out):
                out._obj.page, out._obj.page_free = 64 << 30, free
                return 1
            h.memory = status
            with self.subTest(free=free):
                self.assertEqual(h.commit(), min(16 << 30, free))
        h.performance = None
        self.assertIsNone(h.commit())

    def test_pdh_exact_pid_multiple_adapters_partial_failure_and_resize(self):
        gpu = object.__new__(m._Gpu)
        gpu.prefix = "pid_4321_"
        entries = [("pid_43210_luid_x", 0, 1000), ("pid_4321_luid_0", 1, 1 << 35),
                   ("pid_4321_luid_1", 0, 1 << 34)]
        first = True
        def array(handle, fmt, size, count, buffer):
            nonlocal first
            self.assertEqual(fmt, 0x9400)
            if buffer is None or first:
                if buffer is not None:
                    first = False
                size._obj.value = 2048
                return 0x800007D2
            count._obj.value = len(entries)
            rows = (m._Item * len(entries)).from_buffer(buffer)
            for i, (name, status, value) in enumerate(entries):
                ptr = c.addressof(buffer) + 512 + 128 * i
                s = c.create_unicode_buffer(name)
                c.memmove(ptr, s, c.sizeof(s))
                rows[i].name = ptr
                rows[i].value = m._Value(status, value)
            return 0
        gpu.array = array
        self.assertEqual(gpu.total(1), 48 << 30)
        entries[-1] = ("pid_4321_luid_1", 2, 0)
        self.assertIsNone(gpu.total(1))
        entries[:] = entries[:1]
        self.assertIsNone(gpu.total(1))
        entries.append(("pid_4321_luid_2", 0, 0))
        self.assertEqual(gpu.total(1), 0)
        def corrupt(*args):
            result = array(*args)
            if args[-1] is not None:
                m._Item.from_buffer(args[-1]).name = 1
            return result
        gpu.array = corrupt
        self.assertIsNone(gpu.total(1))
        gpu.array = lambda *args: 0x800007D2
        self.assertIsNone(gpu.total(1))
        gpu.query, gpu.counters, gpu.collect = 1, (1, 2), lambda _: 1
        self.assertEqual(gpu.read(), (None, None))

    def test_simulated_windows_worker_no_dll_and_caller_exception(self):
        signal = threading.Event()
        def log(line):
            self.logs.append(line)
            signal.set()
        with patch.object(m, "os", SimpleNamespace(name="nt", getpid=os.getpid)), \
                patch.object(m.c, "WinDLL", side_effect=OSError("private_path"), create=True), \
                self.assertRaisesRegex(ValueError, "caller"):
            with m.monitor(self.proc, log) as watch:
                self.assertTrue(signal.wait(2))
                for phase in ("direct", "ready", "prepare", "chat", "idle"):
                    signal.clear()
                    watch.phase(phase)
                    self.assertTrue(signal.wait(2))
                    self.assertIn("phase=" + phase, self.logs[-1])
                watch.phase("private_path")
                raise ValueError("caller")
        self.assertIn("event=memory_summary", self.logs[-1])
        self.assertIn("private_mib=unknown", self.logs[0])
        self.assertNotIn("private_path", str(self.logs))

    def test_optional_pdh_query_closed_even_after_error(self):
        closed = []
        def function(dll, name, *args):
            def call(*params):
                if name == "PdhOpenQueryW":
                    params[-1]._obj.value = 12
                if name == "PdhAddEnglishCounterW":
                    raise OSError("no counter")
                if name == "PdhCloseQuery":
                    closed.append(params[0].value)
                return 0
            return call
        with patch.object(m.c, "WinDLL", create=True), patch.object(m, "_bind", function):
            with self.assertRaises(OSError):
                m._Gpu(123)
        self.assertEqual(closed, [12])

    def test_stays_active_while_idle_without_repeated_requests(self):
        stop = threading.Event()
        def log(line):
            self.logs.append(line)
            if "phase=idle" in line and "samples=3 " in line:
                stop.set()
        with patch.object(m, "os", SimpleNamespace(name="nt", getpid=os.getpid)), \
                patch.object(m, "_Host", return_value=None), patch.object(m, "_Gpu", return_value=None), \
                patch.object(m, "_PERIOD", .02), \
                patch.object(m, "_values", return_value=(4091, 10000, 25, 30, None, 0)):
            with m.monitor(self.proc, log) as watch:
                watch.phase("idle")
                self.assertTrue(stop.wait(2))
        self.assertIn("event=memory_summary", self.logs[-1])
        self.assertIn("min_ram_free_mib=4091", self.logs[-1])

    def test_noop_posix(self):
        with patch.object(m, "os", SimpleNamespace(name="posix")):
            with m.monitor(self.proc, self.logs.append) as w:
                w.phase("idle")
        self.assertEqual(self.logs, [])

    @unittest.skipUnless(os.name == "nt", "requires live Windows kernel counters")
    def test_native_windows_process_and_invalid_handle(self):
        host = m._Host()
        self.assertGreater(host.ram(), 0)
        self.assertGreaterEqual(host.commit(), 0)
        self.assertIsNone(host.private(None))
        self.assertIsNone(host.handles(None))
        with subprocess.Popen([sys.executable, "-c", "import sys; sys.stdin.read()"],
                              stdin=subprocess.PIPE) as proc:
            try:
                self.assertGreater(host.private(int(proc._handle)), 0)
                self.assertGreater(host.handles(int(proc._handle)), 0)
                signal = threading.Event()
                def log(line):
                    self.logs.append(line)
                    signal.set()
                with m.monitor(proc, log) as watch:
                    watch.phase("idle")
                    self.assertTrue(signal.wait(10))
                self.assertIsNone(proc.poll())
                self.assertIn("event=memory_summary", self.logs[-1])
                self.assertRegex(self.logs[0], r" private_mib=\d+ ")
                self.assertRegex(self.logs[0], r" gpu_shared_mib=(unknown|\d+)$")
            finally:
                proc.stdin.close()
                proc.wait(timeout=10)


if __name__ == "__main__":
    unittest.main()
