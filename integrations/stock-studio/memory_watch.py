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
_SHARED_STOP_MIB = 4096
_HOST_FLOOR_MIB = 8192
_FIELDS = ("ram_free_mib", "commit_free_mib", "private_mib", "adapter_private_mib",
           "gpu_dedicated_mib", "gpu_shared_mib")
_PERIOD = 1.0
_FRESH_SECONDS = 1.0
_TIMEOUT_SECONDS = 5.0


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


PAL_LABELS81 = ("unset", "zero", "one", "other")


def pal_override81(env):
    # Configuration intent only. It is not proof of the loaded driver/backend.
    value = env.get("GPU_ENABLE_PAL")
    return "unset" if value is None else "zero" if value == "0" else "one" if value == "1" else "other"


def handles81(bucket, fields, size):
    """Fold only typed process-handle windows. Never infer GPU allocations."""
    keys = ("handle_samples81", "first_handles81", "last_handles81", "min_handles81", "max_handles81")
    if not any(k in fields for k in keys):
        return
    raw = [fields.get(k, "") for k in keys]
    if not all(isinstance(v, str) and 0 < len(v) <= 10 and v.isascii() and v.isdigit() for v in raw):
        bucket["handles_incomplete81"] = True
        return
    n, first, last, low, high = map(int, raw)
    if (not 0 < n <= size <= 61 or not low <= min(first, last) <= max(first, last) <= high < 2**32
            or n == 1 and low != high or n == 2 and (low, high) != (min(first,last), max(first,last))):
        bucket["handles_incomplete81"] = True
        return
    out = bucket.setdefault("handles81", dict(samples=0, first=first, low=low, high=high))
    out.update(samples=out["samples"] + n, last=last, low=min(out["low"], low), high=max(out["high"], high))
    if n < size:
        bucket["handles_incomplete81"] = True


class _Host:
    def __init__(self):
        dll = c.WinDLL("kernel32", winmode=0x800)  # LOAD_LIBRARY_SEARCH_SYSTEM32
        self.handle_count = _try(_bind, dll, "GetProcessHandleCount", _HANDLE, c.POINTER(_DWORD))
        self.memory = _bind(dll, "GlobalMemoryStatusEx", c.POINTER(_Memory))
        self.performance = _try(_bind, dll, "K32GetPerformanceInfo", c.POINTER(_Performance), _DWORD)
        self.process = _try(_bind, dll, "K32GetProcessMemoryInfo", _HANDLE, c.POINTER(_Process), _DWORD)

    def handles(self, handle):
        value = _DWORD()
        if self.handle_count and self.handle_count(handle, c.byref(value)):
            return value.value

    def ram(self):
        info = _Memory(c.sizeof(_Memory))
        if self.memory(c.byref(info)) and info.total and info.available <= info.total:
            return info.available

    def commit(self):
        # Global capacity is mandatory. The adapter can also be inside a
        # tighter job. The engine rechecks its own per-process limit natively.
        self.partial_commit_stop = False
        info = _Performance(c.sizeof(_Performance))
        system = process = None
        if (self.performance and _try(self.performance, c.byref(info), info.cb)
                and info.page_size and info.limit and info.limit >= info.committed):
            system = (info.limit - info.committed) * info.page_size
        local = _Memory(c.sizeof(_Memory))
        if _try(self.memory, c.byref(local)) and local.page and local.page_free <= local.page:
            process = local.page_free
        if system is not None and process is not None:
            return min(system, process)
        # One upper bound can prove pressure but never establish free room.
        self.partial_commit_stop = any(n is not None and n < _HOST_FLOOR_MIB * _MIB
                                       for n in (system, process))
        return None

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
        sample = self._counter(counter)
        return sample[0] if sample and sample[1] is not None else None

    def _counter(self, counter):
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
            if status or not count.value * c.sizeof(_Item) <= size.value <= len(buf):
                return None
            instances = {}
            complete = True
            start = c.addressof(buf)
            width = c.sizeof(c.c_wchar)
            names_start = start + count.value * c.sizeof(_Item)
            end = start + size.value
            for row in (_Item * count.value).from_buffer(buf):
                # Names follow the item array. Read full names only for our PID.
                if (not row.name or not names_start <= row.name < end
                        or row.name % width):
                    complete = False
                    continue
                room = (end - row.name) // width
                try:
                    if c.wstring_at(row.name, min(len(self.prefix), room)).lower() != self.prefix:
                        continue
                    name = (c.c_wchar * room).from_buffer(buf, row.name - start).value
                except ValueError:
                    complete = False
                    continue
                if (len(name) == room or len(name) == len(self.prefix)
                        or row.value.status not in (0, 1) or row.value.large < 0):
                    complete = False
                    continue
                key = name.lower()
                if key in instances:
                    complete = False  # Never count the same adapter twice.
                instances[key] = max(instances.get(key, 0), row.value.large)
            if instances:
                # None instead of the instance list means a lower bound only.
                return sum(instances.values()), sorted(instances) if complete else None
            return None

    def read(self):
        self.partial_shared_stop = False
        if not any(self.counters) or self.collect(self.query):
            return None, None
        dedicated, shared = (_try(self._counter, counter) for counter in self.counters)
        if dedicated and dedicated[1] is None:
            dedicated = None
        if shared and shared[1] is None:
            self.partial_shared_stop = shared[0] >= _SHARED_STOP_MIB * _MIB
            shared = None
        # A disappearing adapter instance must not create a false pair. Keep
        # shared independently so the hard stop still fires on a known spike.
        if dedicated and shared and dedicated[1] != shared[1]:
            dedicated = None
        return dedicated[0] if dedicated else None, shared[0] if shared else None


def _mib(*values):
    return tuple(None if n is None else n // _MIB for n in values)


def _host_values(host):
    return _mib(_try(host.ram), _try(host.commit)) if host else (None, None)


def _host_stop(ram, commit, strict):
    if ram is not None and ram < _HOST_FLOOR_MIB:
        return "ram"
    if commit is not None and commit < _HOST_FLOOR_MIB:
        return "commit"
    if strict and (ram is None or commit is None):
        return "host_unknown"


def _values(proc, host, gpu, host_values=None):
    if host_values is None:
        host_values = _host_values(host)
    private = (None, None)
    if host:
        private = (_try(lambda: host.private(int(proc._handle))), _try(host.private, -1))
    device = (_try(gpu.read) if gpu else None) or (None, None)
    return host_values + _mib(*private, *device)


class _Watch:
    def __init__(self, proc, note, strict=False, guard=False):
        self.proc, self.note = proc, note
        self.pal81 = pal_override81(os.environ) if hasattr(os, "environ") else None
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
        self._publish = threading.Lock()
        self.overlaps = 0
        self.peak_since_ready = None
        self.last = None
        self.last_time = 0
        self.extrema = [None] * len(_FIELDS)
        self.count = 0
        self.window_phase = None
        self.window_start = 0
        self.window_count = self.window_pairs = 0
        self.window = [None] * len(_FIELDS)
        self.device_low = None
        self.handle_window = []

    def phase(self, name):
        if name not in ("load", "ready", "prepare", "chat", "idle", "direct"):
            return
        # Order the previous log write before the caller's next request marker.
        # Never hold this lock across the host or PDH probes. A stalled output
        # pipe must not hold the supervisor indefinitely during readiness.
        if not self._publish.acquire(timeout=_TIMEOUT_SECONDS):
            if self.guard:
                self.failed.set()
                self.verified.clear()
            return
        try:
            if name != self.current:
                self.current = name
                self.last = None
                self.wake.set()
        finally:
            self._publish.release()

    def emit(self, phase, values, summary=False):
        fields = []
        for i, (name, value) in enumerate(zip(_FIELDS, values)):
            if summary:
                name = ("min_" if i < 2 else "max_") + name
            fields.append(f"{name}={value if value is not None else 'unknown'}")
        line = (f"event={'memory_summary' if summary else 'memory'} "
                f"unix_ms={time.time_ns() // 1_000_000} pid={self.proc.pid} "
                f"adapter_pid={os.getpid()} phase={phase} samples={self.count} " + " ".join(fields))
        if summary and self.pal81 is not None:
            line += " pal_override81=" + self.pal81
        if summary and self.overlaps:
            line += f" phase_overlaps={self.overlaps}"
        if self.peak_since_ready is not None:
            line += f" peak_since_ready_mib={self.peak_since_ready}"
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
        h = self.handle_window
        if h:
            fields.append(f"handle_samples81={len(h)} first_handles81={h[0]} last_handles81={h[-1]} "
                          f"min_handles81={min(h)} max_handles81={max(h)}")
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
        self.handle_window = []

    @staticmethod
    def _accumulate(target, values):
        for i, value in enumerate(values):
            old = target[i]
            if value is not None:
                target[i] = value if old is None else (min if i < 2 else max)(old, value)

    def _runtime_peak(self, phase, values):
        if phase in ("ready", "prepare", "chat", "idle") and values[5] is not None:
            self.peak_since_ready = max(self.peak_since_ready or 0, values[5])

    def record(self, phase, values, now, handles=None):
        self._runtime_peak(phase, values)
        if self.guard:
            if phase != self.window_phase or now - self.window_start >= 15 or self.window_count >= 60:
                self.flush_window()
                self.window_phase, self.window_start = phase, now
            self.window_count += 1
            if type(handles) is int and 0 <= handles < 2**32:
                self.handle_window.append(handles)
            if values[4] is not None:
                self.device_low = values[4] if self.device_low is None else min(self.device_low, values[4])
            self.window_pairs += int(values[4] is not None and values[5] is not None)
            self._accumulate(self.window, values)
        self.count += 1
        self._accumulate(self.extrema, values)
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
            with contextlib.suppress(Exception):
                self.note(f"event=memory_stop phase={self.current} reason={reason} action={action}")

    def check(self, values, sampled_at=None):
        if not self.guard or self.failed.is_set():
            return
        now = time.monotonic()
        if sampled_at is None:
            sampled_at = now
        ram, commit, _, _, dedicated, shared = values
        # A sampled cutoff limits damage, not a reservation or residency proof.
        if reason := _host_stop(ram, commit, self.strict):
            return self.halt(reason)
        if shared is not None and shared >= _SHARED_STOP_MIB:
            return self.halt("shared")
        # A blocked sampler may return just before the supervisor polls.
        if now - self.last_check > _TIMEOUT_SECONDS:
            return self.halt("monitor")
        if dedicated is not None and dedicated > 0 and shared is not None:
            self.seen_gpu = True
            self.lost = 0
            self.last_check = sampled_at
            self.verified.set()
            return
        if self.strict:
            # PDH GPU instances appear after HIP startup.
            self.verified.clear()
            self.lost += 1
            if self.lost >= (4 if self.seen_gpu else 60):
                return self.halt("gpu_unknown")
        # Publish only after invalidating an earlier clearance on counter loss.
        self.last_check = sampled_at

    def admits(self):
        # A stale positive reading cannot authorize a new request.
        sampled_at = self.last_check
        return not self.unhealthy() and (not self.strict or
                (self.verified.is_set() and time.monotonic() - sampled_at <= _FRESH_SECONDS))

    def unhealthy(self):
        return self.failed.is_set() or (self.guard and os.name == "nt" and
                                        time.monotonic() - self.last_check > _TIMEOUT_SECONDS)

    def run(self):
        gpu = None
        try:
            host = _try(_Host)
            initialized = False
            while not self.stop.is_set():
                with self._publish:
                    self.wake.clear()
                    phase = self.current
                sampled_at = time.monotonic()
                host_values = _host_values(host)
                if (self.guard and not self.stop.is_set()
                        and getattr(host, "partial_commit_stop", False) is True):
                    self.halt("commit")
                if self.guard and (self.failed.is_set() or _host_stop(*host_values, self.strict)):
                    # Stop before any optional private or PDH query can block.
                    values = host_values + (None,) * 4
                else:
                    if not initialized:
                        gpu = _try(_Gpu, self.proc.pid)
                        initialized = True
                    values = _values(self.proc, host, gpu, host_values)
                    # A partial sum can prove pressure even though the exact
                    # reading stays unknown in samples, windows and summaries.
                    if (self.guard and not self.stop.is_set()
                            and getattr(gpu, "partial_shared_stop", False) is True):
                        self.halt("shared")
                if self.stop.is_set():
                    break
                if self.strict and time.monotonic() - sampled_at > _FRESH_SECONDS:
                    # No current host/device pair; preserve the shared stop.
                    values = (*values[:4], None, values[5])
                self.check(values, sampled_at)
                # A child process count, not the adapter's own handles. Only
                # after all stop decisions and never under the phase lock.
                handles = None
                if self.guard and host and not self.failed.is_set():
                    handles = _try(lambda: host.handles(int(self.proc._handle)))
                with self._publish:
                    if self.wake.is_set():
                        # Even A -> B -> A during a query is not a phase sample.
                        # Retain global peaks and trips, then poll immediately.
                        self.overlaps += 1
                        # A sample spanning readiness may include runtime
                        # pressure. Never assign it to a single phase.
                        self._runtime_peak(self.current, values)
                        self._runtime_peak(phase, values)
                        self._accumulate(self.extrema, values)
                        if self.failed.is_set():
                            break
                        continue
                    self.record(phase, values, time.monotonic(), handles)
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
