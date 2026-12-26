"""One-slot Strix preflight. No HIP context, allocation or engine startup.

The snapshot is taken in the adapter process. DXGI LOCAL alone may include
shared RAM. Cap it with the adapter's dedicated size less global WDDM usage.
Neither a snapshot nor an estimated allowance reserves memory for the child.
"""
from __future__ import annotations

import ctypes as c
from copy import copy
from uuid import UUID

from adapter_config import plan
from flash70 import offline_flash
from memory_watch import _Host, _try, _bind, _Value

MIB = 1 << 20
GPU_RESERVE = 4096 * MIB
HOST_RESERVE = 8192 * MIB


def _splits(parts):
    count = int(parts.profile.first[-10:-5])
    paths = [parts.model] + [
        parts.model.with_name(parts.profile.first.replace("-00001-", f"-{i:05d}-"))
        for i in range(2, count + 1)]
    return paths


def _estimate(parts, context):
    paths = _splits(parts)
    count = len(paths)
    try:
        sizes = [p.stat().st_size for p in (*paths, parts.draft, parts.mmproj)]
    except OSError:
        raise ValueError("Cannot size all GGUF components. Check local files.") from None
    if min(sizes) <= 0:
        raise ValueError("Empty GGUF component.")
    fields = dict(splits=count, weights_bytes=sum(sizes[:count]), draft_bytes=sizes[-2],
                  vision_bytes=sizes[-1], files_bytes=sum(sizes), kv_state_est_bytes=None,
                  workspace_est_bytes=None, gpu_est_bytes=None, gpu_reserve_bytes=GPU_RESERVE)
    if parts.profile.name == "gufo-nano" and parts.mode == "mtp":
        # FIELD64: 2911 MiB session at 262144. Allow a fixed 1 GiB plus
        # 12 KiB/position (4 GiB total). Workspace includes repacking,
        # driver, speculative and vision scratch. FIELD65: 77746 MiB HIP
        # device occupancy after load is a conservative floor, not a peak.
        state = 1024*MIB + context*12288
        workspace = 16384*MIB
        fields.update(kv_state_est_bytes=state, workspace_est_bytes=workspace,
                      gpu_est_bytes=max(77746*MIB, sum(sizes) + state + workspace))
    elif parts.profile.name == "gufo-flash-next":
        # FIELD64: disk includes an n-gram table. No residency assumption.
        # The existing target/index and speculative estimates are partial.
        fields["offline_only"] = 1
        # db9b741 models.lock.json. Show a like-for-like sensitivity calculation
        # only for sizes from FIELD64. This is not a forecast of peak memory.
        if sizes == [10946618, 49720539552, 32803030176, 28800138432, 362124704, 907542944]:
            def known_kv(n):
                return 12 * (2048*n + 256*(n//4 + 1))
            delta = known_kv(262000) - known_kv(context)
            fields.update(field64_size_match=1, field64_load_mib=94581,
                          field64_kv_adjusted_bytes=94581*MIB - delta,
                          field64_target_kv_delta_bytes=abs(delta),
                          field64_delta_is_saving=int(delta > 0))
    elif (parts.profile.name == "gufo-qwen4-q4" and parts.mode == "mtp"
          and 8192 <= context <= 131072
          and sizes == [24719106144, 11520258240, 2006805984, 902822144]):
        # #2560, Q4 MTP with vision only. Sizes from the pinned models.lock.
        # This is an early rejection screen, not an estimate of resident bytes.
        # Allow all files plus our 16 GiB staging margin. Native G69 separately
        # checks the counted tensors, scratch, context growth and pinned host.
        fields.update(qwen_size_match=1, workspace_est_bytes=16384*MIB,
                      gpu_est_bytes=sum(sizes) + 16384*MIB)
    return fields


def _format(fields):
    return " ".join(f"{key}={value if value is not None else 'unknown'}"
                    for key, value in fields.items())


def plan67(args, parts):
    offline = copy(args)
    offline.allow_flash_next = False
    fields = offline_fields(parts, args.ctx_size) if args.memory_plan else _estimate(parts, args.ctx_size)
    return plan(offline, parts) + " " + _format(fields)


def offline_fields(parts, context):
    fields = _estimate(parts, context)
    if fields.get("offline_only"):
        paths = _splits(parts)
        table = offline_flash(paths)
        fields.update(table)
        ngram = table["ngram_encoded_bytes"]
        # The table is already inside the splits. Show two separate
        # accounting scenarios, neither admits an engine launch.
        if ngram:
            fields["weights_excluding_ngram_bytes"] = fields["weights_bytes"] - ngram
            fields["ngram_host_if_resident_bytes"] = ngram
    return fields


_U, _P = c.c_uint32, c.c_void_p


class _Desc(c.Structure):
    # DXGI_ADAPTER_DESC1
    _fields_ = ([("description", c.c_wchar * 128), ("vendor", _U), ("device", _U),
                 ("subsystem", _U), ("revision", _U), ("dedicated", c.c_size_t),
                 ("system", c.c_size_t), ("shared", c.c_size_t), ("low", _U),
                 ("high", _U), ("flags", _U)])


class _Local(c.Structure):
    _fields_ = [(name, c.c_uint64) for name in ("budget", "usage", "available", "reservation")]


def _usage(high, low):
    """Use a single LUID-specific counter, never process totals."""
    dll = c.WinDLL("pdh.dll", winmode=0x800)
    open_query = _bind(dll, "PdhOpenQueryW", c.c_wchar_p, c.c_size_t, c.POINTER(_P))
    close = _bind(dll, "PdhCloseQuery", _P)
    add = _bind(dll, "PdhAddEnglishCounterW", _P, c.c_wchar_p, c.c_size_t, c.POINTER(_P))
    collect = _bind(dll, "PdhCollectQueryData", _P)
    read = _bind(dll, "PdhGetFormattedCounterValue", _P, _U, c.POINTER(_U), c.POINTER(_Value))
    path = rf"\GPU Adapter Memory(luid_0x{high:08x}_0x{low:08x}_phys_0)\Dedicated Usage"
    query, counter, value = _P(), _P(), _Value()
    if open_query(None, 0, c.byref(query)) or not query:
        return None
    try:
        if (add(query, path, 0, c.byref(counter)) or not counter or collect(query)
                or read(counter, 0x9400, None, c.byref(value))
                or value.status not in (0, 1) or value.large < 0):
            return None
        return value.large
    finally:
        close(query)


def _iid(value):
    return (c.c_ubyte * 16).from_buffer_copy(UUID(value).bytes_le)


def _invoke(obj, index, types=(), *args):
    vtable = c.cast(obj, c.POINTER(c.POINTER(_P)))[0]
    return c.WINFUNCTYPE(_U, _P, *types)(vtable[index])(obj, *args)


def _adapter_info(adapter, desc):
    iid = _iid("645967A4-1392-4310-A798-8053CE3E93FD")  # IDXGIAdapter3
    obj, info = _P(), _Local()
    if _invoke(adapter, 0, (_P, _P), iid, c.byref(obj)) or not obj:
        return None
    try:
        # QueryVideoMemoryInfo, node 0, DXGI_MEMORY_SEGMENT_GROUP_LOCAL
        if _invoke(obj, 14, (_U, _U, _P), 0, 0, c.byref(info)) or not info.budget:
            return None
        return desc.dedicated, _usage(desc.high, desc.low), info.budget, info.usage
    finally:
        _invoke(obj, 2)


def _gpu():
    dll = c.WinDLL("dxgi.dll", winmode=0x800)
    create = _bind(dll, "CreateDXGIFactory1", _P, c.POINTER(_P))
    iid = _iid("770aae78-f26f-4dba-a829-253c83d1b387")  # IDXGIFactory1
    factory = _P()
    if create(iid, c.byref(factory)) or not factory:
        return None
    try:
        result = None
        for index in range(32):
            adapter, desc = _P(), _Desc()
            status = _invoke(factory, 12, (_U, _P), index, c.byref(adapter))  # EnumAdapters1
            if status == 0x887A0002:  # DXGI_ERROR_NOT_FOUND
                return result
            if status or not adapter:
                return None
            try:
                if _invoke(adapter, 10, (_P,), c.byref(desc)):  # GetDesc1
                    return None
                if desc.flags & 2:  # software
                    continue
                if result is not None or desc.vendor != 0x1002 or not desc.dedicated:
                    return None  # ambiguous device mapping or unsupported hardware
                result = _adapter_info(adapter, desc)
                if result is None:
                    return None
            finally:
                _invoke(adapter, 2)
    finally:
        _invoke(factory, 2)


def _snapshot():
    host = _try(_Host)
    return (_try(_gpu) or (None,) * 4,
            _try(host.ram) if host else None, _try(host.commit) if host else None)


def require67(args, parts, note):
    if not getattr(args, "strict_vram", False) or args.memory_plan:
        return
    fields = _estimate(parts, args.ctx_size)
    estimate = fields["gpu_est_bytes"]
    if estimate is None or args.cache_ram_mib is None:
        note("event=memory_preflight result=blocked reason=unknown_plan")
        raise ValueError("Strict memory estimate unavailable. Use --memory-plan.")
    (size, used, budget, current), ram, commit = _snapshot()
    dedicated = size - used if size and used is not None and 0 <= used <= size else None
    local = max(0, budget - current) if budget and current is not None else None
    gpu_need = estimate + GPU_RESERVE
    host_need = args.cache_ram_mib*MIB + max(HOST_RESERVE, (args.cache_reserve_mib or 0)*MIB)
    # Invert only the same monotone estimate. Never change the actual request.
    max_ctx = None
    if parts.profile.name == "gufo-nano" and local is not None and dedicated is not None:
        room = min(local, dedicated) - GPU_RESERVE
        fixed = fields["files_bytes"] + fields["workspace_est_bytes"] + 1024*MIB
        max_ctx = 0 if room < 77746*MIB else max(0, min(262144, (room-fixed)//12288))
    failures = []
    for key, value, need in (("dedicated", dedicated, gpu_need), ("dxgi_local", local, gpu_need),
                             ("ram", ram, host_need), ("commit", commit, host_need)):
        if value is None or value < need:
            failures.append(key + ("_unknown" if value is None else "_low"))
    note("event=memory_preflight " + _format(dict(
        dedicated_free_bytes=dedicated, dxgi_local_free_bytes=local,
        ram_free_bytes=ram, commit_free_bytes=commit, gpu_required_bytes=gpu_need,
        host_required_bytes=host_need, gpu_est_context_limit=max_ctx, result="blocked" if failures else "pass",
        reason=",".join(failures) or "within_estimate")))
    if failures:
        advice = ""
        if any(key in failures for key in ("dedicated_low", "dxgi_local_low")) and max_ctx is not None:
            advice = (f" Estimated GPU context limit: {max_ctx} positions." if max_ctx else
                      " No context fits the conservative GPU estimate. Free GPU memory first.")
        raise ValueError("Strict memory preflight blocked launch. Check " + ", ".join(failures) + "." + advice)
