"""Windows memory samples and optional child-only circuit breaker for one adapter and its native child.

Process GPU counters sum matching WDDM instances across adapters. They are
neither device budgets nor additive with host RAM. Extrema are sampled values.
"""
from __future__ import annotations

import contextlib
import ctypes as c
import os
import threading
import time

_DWORD, _SIZE, _HANDLE = c.c_uint32, c.c_size_t, c.c_void_p
_MIB = 1 << 20
_FIELDS = ("ram_free_mib", "commit_free_mib", "private_mib", "adapter_private_mib",
           "gpu_dedicated_mib", "gpu_shared_mib")
_PERIOD = 1.0


class _Memory(c.Structure):
    _fields_ = [("length", _DWORD), ("load", _DWORD)] + [
        (name, c.c_uint64) for name in ("total", "available", "page", "page_free",
                                       "virtual", "virtual_free", "extended")]


class _Performance(c.Structure):
    _fields_ = ([("cb", _DWORD)] + [(name, _SIZE) for name in (
        "committed", "limit", "peak", "physical", "available", "cache", "kernel",
        "paged", "nonpaged", "page_size")] + [("counts", _DWORD * 3)])


class _Process(c.Structure):
    # PROCESS_MEMORY_COUNTERS_EX
    _fields_ = [("cb", _DWORD), ("faults", _DWORD), ("working_set_and_quota", _SIZE * 8),
                ("private", _SIZE)]


class _Value(c.Structure):
    _fields_ = [("status", _DWORD), ("large", c.c_int64)]


class _Item(c.Structure):
    _fields_ = [("name", c.c_void_p), ("value", _Value)]


def _bind(dll, name, *args):
    func = getattr(dll, name)
    func.argtypes = args
    func.restype = _DWORD
    return func


def _try(func, *args):
    # No exception text here: Windows errors can contain private paths.
    try:
        return func(*args)
    except (OSError, AttributeError, ValueError, TypeError, c.ArgumentError, MemoryError, OverflowError):
        return None


class _Host:
    def __init__(self):
        dll = c.WinDLL("kernel32", winmode=0x800)  # LOAD_LIBRARY_SEARCH_SYSTEM32
        self.memory = _bind(dll, "GlobalMemoryStatusEx", c.POINTER(_Memory))
        self.performance = _try(_bind, dll, "K32GetPerformanceInfo", c.POINTER(_Performance), _DWORD)
        self.process = _try(_bind, dll, "K32GetProcessMemoryInfo", _HANDLE, c.POINTER(_Process), _DWORD)

    def ram(self):
        info = _Memory(c.sizeof(_Memory))
        if self.memory(c.byref(info)) and info.total and info.available <= info.total:
            return info.available

    def commit(self):
        # ullAvailPageFile may be process-limited. Use system-wide page counts.
        info = _Performance(c.sizeof(_Performance))
        if (self.performance and self.performance(c.byref(info), info.cb)
                and info.page_size and info.limit and info.limit >= info.committed):
            return (info.limit - info.committed) * info.page_size

    def private(self, handle):
        info = _Process(c.sizeof(_Process))
        if self.process and self.process(handle, c.byref(info), info.cb):
            return info.private


class _Gpu:
    """Optional English wildcard counters, no HIP or graphics context."""
    def __init__(self, pid):
        self.prefix = f"pid_{pid}_"
        pdh = c.WinDLL("pdh.dll", winmode=0x800)
        open_query = _bind(pdh, "PdhOpenQueryW", c.c_wchar_p, _SIZE, c.POINTER(_HANDLE))
        self.close_query = _bind(pdh, "PdhCloseQuery", _HANDLE)
        self.collect = _bind(pdh, "PdhCollectQueryData", _HANDLE)
        add = _bind(pdh, "PdhAddEnglishCounterW", _HANDLE, c.c_wchar_p, _SIZE, c.POINTER(_HANDLE))
        self.array = _bind(pdh, "PdhGetFormattedCounterArrayW", _HANDLE, _DWORD,
                           c.POINTER(_DWORD), c.POINTER(_DWORD), c.c_void_p)
        self.query = _HANDLE()
        self.counters = []
        if open_query(None, 0, c.byref(self.query)) or not self.query:
            raise OSError("PDH unavailable")
        try:
            for field in ("Dedicated Usage", "Shared Usage"):
                counter = _HANDLE()
                path = rf"\GPU Process Memory(*)\{field}"
                status = add(self.query, path, 0, c.byref(counter))
                self.counters.append(counter if status == 0 and counter else None)
        except BaseException:
            self.close()
            raise

    def close(self):
        if self.query:
            self.close_query(self.query)
            self.query = None

    def total(self, counter):
        if not counter:
            return None
        fmt = 0x400 | 0x1000 | 0x8000  # PDH_FMT_LARGE | NOSCALE | NOCAP100
        for _ in range(2):  # Instance list may grow between calls.
            size, count = _DWORD(), _DWORD()
            more = 0x800007D2  # PDH_MORE_DATA
            if (self.array(counter, fmt, c.byref(size), c.byref(count), None) != more
                    or not 0 < size.value <= 4 * _MIB):
                return None
            buf = c.create_string_buffer(size.value)
            status = self.array(counter, fmt, c.byref(size), c.byref(count), buf)
            if status == more:
                continue
            if status or count.value * c.sizeof(_Item) > len(buf):
                return None
            total = None
            start = c.addressof(buf)
            width = c.sizeof(c.c_wchar)
            for row in (_Item * count.value).from_buffer(buf):
                # PDH stores instance names inside this same buffer. Read only
                # enough characters to match the exact PID including separator.
                if (not row.name or not start <= row.name < start + len(buf)
                        or row.name % width):
                    return None
                length = min(len(self.prefix), (start + len(buf) - row.name) // width)
                if c.wstring_at(row.name, length).lower() != self.prefix:
                    continue
                if row.value.status not in (0, 1) or row.value.large < 0:
                    return None  # Never report a partial per-process sum.
                total = (total or 0) + row.value.large
            return total

    def read(self):
        if not any(self.counters) or self.collect(self.query):
            return None, None
        return tuple(_try(self.total, counter) for counter in self.counters)


def _values(proc, host, gpu):
    base = (None,) * 4
    if host:
        base = (_try(host.ram), _try(host.commit),
                _try(lambda: host.private(int(proc._handle))), _try(host.private, -1))
    device = (_try(gpu.read) if gpu else None) or (None, None)
    return tuple(None if n is None else n // _MIB for n in base + device)


class _Watch:
    def __init__(self, proc, note, strict=False, guard=False):
        self.proc, self.note = proc, note
        self.strict = strict
        self.guard = guard or strict
        self.verified = threading.Event()
        self.failed = threading.Event()
        self.lost = 0
        self.seen_gpu = False
        self.last_check = time.monotonic()
        self.current = "load"
        self.stop = threading.Event()
        self.wake = threading.Event()
        self.last = None
        self.last_time = 0
        self.extrema = [None] * len(_FIELDS)
        self.count = 0
        self.window_phase = None
        self.window_start = 0
        self.window_count = self.window_pairs = 0
        self.window = [None] * len(_FIELDS)
        self.device_low = None

    def phase(self, name):
        if name in ("load", "ready", "prepare", "chat", "idle", "direct") and name != self.current:
            self.current = name
            self.wake.set()

    def emit(self, phase, values, summary=False):
        fields = []
        for i, (name, value) in enumerate(zip(_FIELDS, values)):
            if summary:
                name = ("min_" if i < 2 else "max_") + name
            fields.append(f"{name}={value if value is not None else 'unknown'}")
        line = (f"event={'memory_summary' if summary else 'memory'} "
                f"unix_ms={time.time_ns() // 1_000_000} pid={self.proc.pid} "
                f"adapter_pid={os.getpid()} phase={phase} samples={self.count} " + " ".join(fields))
        try:
            self.note(line)
        except Exception:
            pass  # Diagnostics must not interrupt serving or cleanup.

    def flush_window(self):
        # A change of <512 MiB between heartbeats may be important, especially
        # on shared memory. Record extrema, never an inferred simultaneous sum.
        if not self.window_count:
            return
        fields = []
        for i, (name, value) in enumerate(zip(_FIELDS, self.window)):
            if value is not None:
                fields.append(("min_" if i < 2 else "max_") + name + "=" + str(value))
        if self.device_low is not None:
            fields.append(f"min_gpu_dedicated_mib={self.device_low}")
        try:
            self.note(f"event=memory_window phase={self.window_phase} samples={self.window_count} "
                      f"gpu_pairs={self.window_pairs} " + " ".join(fields))
        except Exception:
            pass
        self.window_count = self.window_pairs = 0
        self.window = [None] * len(_FIELDS)
        self.device_low = None

    def record(self, phase, values, now):
        if self.guard:
            if phase != self.window_phase or now - self.window_start >= 15:
                self.flush_window()
                self.window_phase, self.window_start = phase, now
            self.window_count += 1
            if values[4] is not None:
                self.device_low = values[4] if self.device_low is None else min(self.device_low, values[4])
            self.window_pairs += int(values[4] is not None and values[5] is not None)
        self.count += 1
        for i, value in enumerate(values):
            old = self.extrema[i]
            if value is not None:
                self.extrema[i] = value if old is None else (min if i < 2 else max)(old, value)
                if self.guard:
                    old = self.window[i]
                    self.window[i] = value if old is None else (min if i < 2 else max)(old, value)
        # Compare with the last logged sample so slow drift is visible too.
        low = any(v is not None and v < 6144 for v in values[:2])
        if (not self.last or phase != self.last[0] or low or now - self.last_time >= 15
                or any((a is None) != (b is None) or
                       (a is not None and b is not None and abs(a - b) >= 512)
                       for a, b in zip(self.last[1], values))):
            self.emit(phase, values)
            self.last, self.last_time = (phase, values), now

    def halt(self, reason):
        if self.failed.is_set():
            return
        self.failed.set()
        self.verified.clear()
        action = "already_exited"
        try:
            if self.proc.poll() is None:
                self.proc.kill()  # only this adapter's child handle
                action = "requested"
        except OSError:
            action = "job_cleanup"
        finally:
            self.note(f"event=memory_stop phase={self.current} reason={reason} action={action}")

    def check(self, values):
        if not self.guard:
            return
        self.last_check = time.monotonic()
        ram, commit, _, _, dedicated, shared = values
        # A sampled cutoff limits damage, not a reservation or residency proof.
        if ram is not None and ram < 8192:
            return self.halt("ram")
        if commit is not None and commit < 8192:
            return self.halt("commit")
        if shared is not None and shared >= 4096:
            return self.halt("shared")
        if self.strict and (ram is None or commit is None):
            return self.halt("host_unknown")
        if dedicated is not None and dedicated > 0 and shared is not None:
            self.seen_gpu = True
            self.verified.set()
            self.lost = 0
        elif self.strict:
            # PDH GPU instances appear after HIP startup.
            self.verified.clear()
            self.lost += 1
            if self.lost >= (4 if self.seen_gpu else 60):
                return self.halt("gpu_unknown")

    def admits(self):
        # A stale positive reading cannot authorize a new request.
        return not self.unhealthy() and (not self.strict or
                (self.verified.is_set() and time.monotonic() - self.last_check <= 1.0))

    def unhealthy(self):
        return self.failed.is_set() or (self.guard and os.name == "nt" and time.monotonic() - self.last_check > 5)

    def run(self):
        gpu = None
        try:
            host = _try(_Host)
            gpu = _try(_Gpu, self.proc.pid)
            while not self.stop.is_set():
                self.wake.clear()
                phase = self.current
                values = _values(self.proc, host, gpu)
                if self.stop.is_set():
                    break
                self.check(values)
                self.record(phase, values, time.monotonic())
                if self.failed.is_set():
                    break
                self.wake.wait(0.25 if self.guard else _PERIOD)
        except Exception:
            if self.guard and not self.stop.is_set():
                self.halt("monitor")
            else:
                raise
        finally:
            if gpu:
                _try(gpu.close)
            self.flush_window()
            self.emit(self.current, self.extrema, summary=True)


@contextlib.contextmanager
def monitor(proc, note, *, strict=False, guard=False):
    watch = _Watch(proc, note, strict, guard)
    if os.name != "nt":
        if strict:
            raise ValueError("Strict VRAM requires live Windows monitoring.")
        yield watch
        return
    worker = threading.Thread(target=watch.run, name="memory-watch", daemon=True)
    try:
        worker.start()
    except RuntimeError:
        if watch.guard:
            raise ValueError("Cannot start Windows memory guard.") from None
        watch.emit("load", watch.extrema, summary=True)
        yield watch
        return
    try:
        yield watch
    finally:
        watch.stop.set()
        watch.wake.set()
        worker.join(timeout=1)
