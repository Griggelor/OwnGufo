"""Native child lifetime, listener ownership and HIP discovery for the Gufo shim.

Windows children are assigned to a kill-on-close Job before they can run.
No external dependency is required; POSIX support exists for local tests.
"""
from __future__ import annotations

import contextlib
import ctypes
import errno
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys


def child_cpu_seconds(process):
    """Cumulative kernel + user CPU time for this child handle, or unavailable."""
    if os.name != "nt":
        return None
    try:
        from ctypes import wintypes
        query = ctypes.WinDLL("kernel32").GetProcessTimes
        query.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
        query.restype = wintypes.BOOL
        stamps = [wintypes.FILETIME() for _ in range(4)]
        if query(int(process._handle), *(ctypes.byref(stamp) for stamp in stamps)):
            return sum((stamp.dwHighDateTime << 32) + stamp.dwLowDateTime
                       for stamp in stamps[2:]) / 10_000_000
    except (OSError, AttributeError, TypeError, ValueError, ctypes.ArgumentError):
        pass
    return None


@contextlib.contextmanager
def child(argv, env=None, cwd=None, *, capture=False):
    """Start argv, inherit output, and stop the process tree when the owner exits."""
    pipes = {}
    if capture:
        pipes = dict(stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    elif os.environ.get("OWNGUFO_FIELD_TEST") == "1":
        # Keep the control pipe private to the adapter. Explicitly duplicate
        # its output handles for the nested Windows child.
        pipes = dict(stdin=subprocess.DEVNULL, stdout=sys.stdout, stderr=sys.stderr)
    if os.name != "nt":
        process = subprocess.Popen(argv, env=env, cwd=cwd, start_new_session=True, **pipes)
        try:
            yield process
        finally:
            import signal
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
        return

    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    ntdll = ctypes.WinDLL("ntdll")
    kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    kernel.SetInformationJobObject.restype = wintypes.BOOL
    kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    kernel.AssignProcessToJobObject.restype = wintypes.BOOL
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    ntdll.NtResumeProcess.argtypes = [wintypes.HANDLE]
    ntdll.NtResumeProcess.restype = ctypes.c_long

    class BasicLimits(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong),
                    ("PerJobUserTimeLimit", ctypes.c_longlong),
                    ("LimitFlags", wintypes.DWORD),
                    ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t),
                    ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t),
                    ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD)]

    class IoCounters(ctypes.Structure):
        _fields_ = [(name, ctypes.c_ulonglong) for name in (
            "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
            "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

    class ExtendedLimits(ctypes.Structure):
        _fields_ = [("BasicLimitInformation", BasicLimits), ("IoInfo", IoCounters),
                    ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

    job = kernel.CreateJobObjectW(None, None)
    if not job:
        raise ctypes.WinError(ctypes.get_last_error())
    process = None
    try:
        limits = ExtendedLimits()
        limits.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not kernel.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
            raise ctypes.WinError(ctypes.get_last_error())
        # Popen closes the primary thread handle, so resume through NtResumeProcess.
        process = subprocess.Popen(argv, env=env, cwd=cwd, creationflags=0x00000004, **pipes)
        if not kernel.AssignProcessToJobObject(job, wintypes.HANDLE(int(process._handle))):
            raise ctypes.WinError(ctypes.get_last_error())
        status = ntdll.NtResumeProcess(wintypes.HANDLE(int(process._handle)))
        if status != 0:
            raise OSError(f"NtResumeProcess failed: NTSTATUS 0x{status & 0xffffffff:08x}")
        yield process
    finally:
        # Closing the last job handle kills all members, including on abrupt wrapper exit.
        closed = kernel.CloseHandle(job)
        if process is not None:
            if process.poll() is None:
                # Assignment may have failed; that suspended process is not in the job.
                try:
                    process.kill()
                except (ProcessLookupError, PermissionError):
                    # The job can terminate it between poll() and kill().
                    pass
            # A requested termination is asynchronous. A stuck driver or
            # denied kill must not block adapter shutdown indefinitely.
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                # TimeoutExpired includes the child command line.
                raise TimeoutError(errno.ETIMEDOUT, "Windows child exit unconfirmed after job cleanup.") from None
        if not closed:
            raise OSError(errno.EIO, "Windows job closure unconfirmed.")


def owns_listener(process, port):
    """On Windows require a loopback listener owned by the exact child PID."""
    if os.name != "nt":
        return True  # test-only fallback
    if process.poll() is not None or not 1 <= port <= 65535:
        return False
    from ctypes import wintypes
    iphlp = ctypes.WinDLL("iphlpapi", use_last_error=True)
    get_table = iphlp.GetExtendedTcpTable
    get_table.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.ULONG), wintypes.BOOL,
                          wintypes.ULONG, ctypes.c_int, wintypes.ULONG]
    get_table.restype = wintypes.ULONG

    class Row(ctypes.Structure):
        _fields_ = [(name, wintypes.DWORD) for name in
                    ("state", "local_addr", "local_port", "remote_addr", "remote_port", "pid")]

    size = wintypes.ULONG(0)
    result = get_table(None, ctypes.byref(size), False, socket.AF_INET, 3, 0)
    if result != 122:  # ERROR_INSUFFICIENT_BUFFER
        return False
    for _ in range(3):
        buf = ctypes.create_string_buffer(size.value)
        result = get_table(buf, ctypes.byref(size), False, socket.AF_INET, 3, 0)
        if result == 122:
            continue
        if result != 0:
            return False
        count = ctypes.c_uint32.from_buffer(buf).value
        offset = ctypes.sizeof(wintypes.DWORD)
        if offset + count * ctypes.sizeof(Row) > len(buf):
            return False
        for i in range(count):
            row = Row.from_buffer(buf, offset + i * ctypes.sizeof(Row))
            addr = socket.inet_ntoa(struct.pack("=I", row.local_addr))
            if (row.state == 2 and row.pid == process.pid and addr == "127.0.0.1"
                    and socket.ntohs(row.local_port & 0xffff) == port):
                return process.poll() is None
        return False
    return False


def _format_device(index, name, total, free):
    return f"  ROCm{index}: {name} ({total // (1024 * 1024)} MiB, {free // (1024 * 1024)} MiB free)"


def device_lines(home, *, pinned71=False):
    """Return HIP devices discovered from the release's runtime, or [] on failure."""
    if os.name != "nt":
        print("HIP device discovery requires Windows", file=sys.stderr)
        return []
    names = ("amdhip64_7.dll",) if pinned71 else ("amdhip64.dll", "amdhip64_7.dll", "amdhip64_6.dll")
    dll = next((Path(home) / name for name in names
                if (Path(home) / name).is_file()), None)
    if dll is None:
        print(f"HIP runtime not found in release directory: {home}", file=sys.stderr)
        return []
    try:
        with os.add_dll_directory(str(dll.parent.resolve())):
            hip = ctypes.CDLL(str(dll.resolve()))
            hip.hipGetDeviceCount.argtypes = [ctypes.POINTER(ctypes.c_int)]
            hip.hipGetDeviceCount.restype = ctypes.c_int
            hip.hipDeviceGetName.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int]
            hip.hipDeviceGetName.restype = ctypes.c_int
            hip.hipSetDevice.argtypes = [ctypes.c_int]
            hip.hipSetDevice.restype = ctypes.c_int
            hip.hipMemGetInfo.argtypes = [ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(ctypes.c_size_t)]
            hip.hipMemGetInfo.restype = ctypes.c_int
            count = ctypes.c_int()
            status = hip.hipGetDeviceCount(ctypes.byref(count))
            if status != 0 or count.value < 0 or count.value > 1024:
                raise RuntimeError(f"hipGetDeviceCount failed ({status}, count {count.value})")
            lines = []
            for i in range(count.value):
                name = ctypes.create_string_buffer(256)
                free, total = ctypes.c_size_t(), ctypes.c_size_t()
                if (hip.hipDeviceGetName(name, len(name), i) != 0
                        or hip.hipSetDevice(i) != 0
                        or hip.hipMemGetInfo(ctypes.byref(free), ctypes.byref(total)) != 0):
                    raise RuntimeError(f"HIP device {i} query failed")
                size, room = total.value, free.value
                if pinned71:
                    from budget67 import inventory71
                    bounded = inventory71(size, room) if count.value == 1 else None
                    if bounded is None:
                        print("G84 event=device_inventory source=hip_unverified", file=sys.stderr)
                    else:
                        size, room = bounded
                        print(f"G84 event=device_inventory source=dedicated total_bytes={size} free_bytes={room}",
                              file=sys.stderr)
                lines.append(_format_device(i, name.value.decode('utf-8', errors='replace'), size, room))
            return lines
    except (OSError, AttributeError, RuntimeError) as exc:
        print(f"HIP device discovery failed: {exc}", file=sys.stderr)
        return []
