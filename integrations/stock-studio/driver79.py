"""Optional Windows display INF version. No inference about HIP device selection."""
import ctypes as c
import re
import sys
from uuid import UUID

_DISPLAY = "{4d36e968-e325-11ce-bfc1-08002be10318}"
_PRESENT_CLASS = 0x100 | 0x200  # CM_GETIDLIST_FILTER_PRESENT | CLASS
_DRIVER_VERSION = UUID("a8b865dd-2e3d-4094-ad97-e593a70c75d6").bytes_le + (3).to_bytes(4, "little")
_UNKNOWN = "unknown"


def _displays(cm):
    # Fixed WCHAR budget. CR_BUFFER_SMALL invalidates the entire enumeration.
    ids = c.create_unicode_buffer(16384)
    if cm.CM_Get_Device_ID_ListW(_DISPLAY, ids, len(ids), _PRESENT_CLASS):
        raise OSError("display enumeration failed")
    return ids[:].rstrip("\0").split("\0")


def _read(cm):
    devices = [d for d in _displays(cm) if d.upper().startswith("PCI\\VEN_1002&")]
    if len(devices) != 1 or not re.match(r"PCI\\VEN_1002&DEV_[0-9A-F]{4}[&\\]", devices[0].upper()):
        return _UNKNOWN
    node, status, problem = c.c_uint32(), c.c_uint32(), c.c_uint32()
    if cm.CM_Locate_DevNodeW(c.byref(node), devices[0], 0):
        return _UNKNOWN
    if cm.CM_Get_DevNode_Status(c.byref(status), c.byref(problem), node, 0):
        return _UNKNOWN
    if problem.value or status.value & 0x408 != 8:  # DN_STARTED, no DN_HAS_PROBLEM
        return _UNKNOWN

    data = c.create_unicode_buffer(24)
    kind, size = c.c_uint32(), c.c_uint32(c.sizeof(data))
    key = (c.c_uint32 * 5).from_buffer_copy(_DRIVER_VERSION)
    if cm.CM_Get_DevNode_PropertyW(node, key, c.byref(kind), data, c.byref(size), 0):
        return _UNKNOWN
    value = data.value
    if kind.value != 0x12 or size.value != (len(value) + 1) * c.sizeof(c.c_wchar):
        return _UNKNOWN  # DEVPROP_TYPE_STRING, including its single terminator
    if not re.fullmatch(r"[0-9]{1,5}(?:\.[0-9]{1,5}){3}", value):
        return _UNKNOWN
    return value if 0 < max(map(int, value.split("."))) < 65536 else _UNKNOWN


def version():
    """Only return a version for a single present AMD PCI display in started state."""
    if sys.platform == "win32":
        try:
            return _read(c.WinDLL("cfgmgr32.dll", winmode=0x800))  # System32
        except (OSError, AttributeError, ValueError, c.ArgumentError):
            pass
    return _UNKNOWN
