import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import time
import unittest

from win_guard import _format_device, child, child_cpu_seconds, device_lines, owns_listener


class GuardTest(unittest.TestCase):
    def test_device_line_matches_studio_parser(self):
        line = _format_device(0, 'AMD Radeon', 16304 * 1048576, 16152 * 1048576)
        listed = re.match(r'^\s+(\S+):\s(.*)$', line)
        self.assertIsNotNone(listed)
        self.assertEqual(listed.group(1), 'ROCm0')
        memory = re.match(r'^(.*?)\s*\((\d+) MiB, (\d+) MiB free\)\s*$', listed.group(2))
        self.assertEqual(memory.groups(), ('AMD Radeon', '16304', '16152'))

    def test_child_context_terminates_process(self):
        with child([sys.executable, '-c', 'import time; time.sleep(120)'], os.environ.copy(), None) as proc:
            self.assertIsNone(proc.poll())
        self.assertIsNotNone(proc.poll())

    def test_missing_hip_runtime_returns_no_devices(self):
        with tempfile.TemporaryDirectory() as home:
            self.assertEqual(device_lines(home), [])

    @unittest.skipUnless(os.name == 'nt', 'Windows Job Object and TCP owner table')
    def test_windows_listener_and_forced_wrapper_exit(self):
        # The wrapper and child are separate Python executables. Terminating the
        # wrapper bypasses context cleanup and must still release its Job Object.
        with tempfile.TemporaryDirectory() as tmp:
            port_file = Path(tmp) / 'port'
            code = ("import socket,time,sys; s=socket.socket(); "
                    "s.bind(('127.0.0.1',0)); s.listen(); "
                    "open(sys.argv[1],'w').write(str(s.getsockname()[1])); time.sleep(120)")
            with child([sys.executable, '-c', code, str(port_file)], os.environ.copy(), None) as proc:
                for _ in range(100):
                    if port_file.exists() and port_file.read_text():
                        break
                    time.sleep(.05)
                port = int(port_file.read_text())
                self.assertGreaterEqual(child_cpu_seconds(proc), 0.0)
                self.assertTrue(owns_listener(proc, port))
                self.assertFalse(owns_listener(proc, port + 1 if port < 65535 else port - 1))
            wrapper = ("import os,sys,time; sys.path.insert(0,sys.argv[1]); "
                       "from win_guard import child; "
                       "ctx=child([sys.executable,'-c','import time;time.sleep(120)'],os.environ.copy(),None); "
                       "p=ctx.__enter__(); open(sys.argv[2],'w').write(str(p.pid)); time.sleep(120)")
            pidfile = Path(tmp) / 'pid'
            wrapper_proc = subprocess.Popen([sys.executable, '-c', wrapper, str(Path(__file__).parent.resolve()), str(pidfile)])
            try:
                for _ in range(100):
                    if pidfile.exists() and pidfile.read_text():
                        break
                    time.sleep(.05)
                pid = int(pidfile.read_text())
                wrapper_proc.kill()
                wrapper_proc.wait(timeout=10)
                # Query the child's process object directly; no third-party package.
                import ctypes
                kernel = ctypes.WinDLL('kernel32', use_last_error=True)
                kernel.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
                kernel.OpenProcess.restype = ctypes.c_void_p
                handle = kernel.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
                if handle:
                    kernel.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
                    kernel.WaitForSingleObject.restype = ctypes.c_ulong
                    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
                    try:
                        self.assertEqual(kernel.WaitForSingleObject(handle, 10000), 0)
                    finally:
                        kernel.CloseHandle(handle)
            finally:
                if wrapper_proc.poll() is None:
                    wrapper_proc.kill()
                    wrapper_proc.wait()


if __name__ == '__main__':
    unittest.main()
