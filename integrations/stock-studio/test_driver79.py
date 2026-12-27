"""Synthetic PnP responses and a live Windows enumeration smoke test."""
import ctypes as c
import sys
import unittest
from unittest.mock import patch

import driver79

AMD = r"PCI\VEN_1002&DEV_1586&REV_01\PRIVATE"
OTHER = r"PCI\VEN_8086&DEV_0001\OTHER"
VERSION = "32.0.21013.1000"


class ConfigManager:
    devices = (AMD,)
    status, problem = 8, 0
    value, kind = VERSION, 18
    fail = None

    def CM_Get_Device_ID_ListW(self, guid, buffer, length, flags):
        assert guid.lower() == "{4d36e968-e325-11ce-bfc1-08002be10318}"
        assert flags == 0x300 and length == len(buffer)
        raw = "\0".join(self.devices) + "\0\0"
        buffer[:len(raw)] = raw
        return self.fail == "list"

    def CM_Locate_DevNodeW(self, node, device, flags):
        assert device.upper() == AMD and flags == 0
        node._obj.value = 42
        return self.fail == "locate"

    def CM_Get_DevNode_Status(self, status, problem, node, flags):
        assert node.value == 42 and flags == 0
        status._obj.value = self.status
        problem._obj.value = self.problem
        return self.fail == "status"

    def CM_Get_DevNode_PropertyW(self, node, key, kind, data, size, flags):
        assert node.value == 42 and flags == 0
        assert bytes(key).hex() == "dd65b8a83d2e9440ad97e593a70c75d603000000"
        assert size._obj.value == c.sizeof(data)
        kind._obj.value = self.kind
        data.value = self.value
        size._obj.value = (len(self.value) + 1) * c.sizeof(c.c_wchar)
        return self.fail == "property"


class DriverTests(unittest.TestCase):
    def read(self, **changes):
        cm = ConfigManager()
        vars(cm).update(changes)
        with patch.object(sys, "platform", "win32"), patch.object(c, "WinDLL", create=True, return_value=cm):
            return driver79.version()

    def test_one_amd_display(self):
        for devices in ((AMD,), (OTHER, AMD), (AMD.lower(), OTHER)):
            self.assertEqual(self.read(devices=devices), VERSION)
        self.assertEqual(self.read(value="65535.65535.65535.65535"), "65535.65535.65535.65535")

    def test_ambiguous_absent_virtual_or_malformed(self):
        for devices in ((), (OTHER,), (AMD, AMD + "2"), (AMD, AMD),
                        ("ROOT\\" + AMD,), ("VMBUS\\" + AMD,), ("PCI\\VEN_1002&DEV_ZZZZ",)):
            self.assertEqual(self.read(devices=devices), "unknown")

    def test_failure_after_partial_results(self):
        for stage in ("list", "locate", "status", "property"):
            self.assertEqual(self.read(fail=stage), "unknown")
        for changes in (dict(status=0), dict(status=0x408), dict(problem=1), dict(kind=7)):
            self.assertEqual(self.read(**changes), "unknown")

    def test_reject_untrusted_values(self):
        for value in ("", "0.0.0.0", "1.2.3", "１.2.3.4", "1.2.3.4\n", "65536.0.0.1",
                      "1.2.3.4\0hidden", "1.2.3.4.5", "1.2.3.PRIVATE"):
            self.assertEqual(self.read(value=value), "unknown")

    def test_unavailable(self):
        with patch.object(c, "WinDLL", create=True, side_effect=OSError("private")) as dll:
            with patch.object(sys, "platform", "linux"):
                self.assertEqual(driver79.version(), "unknown")
                dll.assert_not_called()
            with patch.object(sys, "platform", "win32"):
                self.assertEqual(driver79.version(), "unknown")
                dll.assert_called_once_with("cfgmgr32.dll", winmode=0x800)

    @unittest.skipUnless(sys.platform == "win32", "Windows Configuration Manager only")
    def test_live_windows(self):
        cm = c.WinDLL("cfgmgr32.dll", winmode=0x800)
        driver79._displays(cm)  # API failure must fail the smoke, even on non-AMD CI
        self.assertEqual(driver79.version(), driver79._read(cm))
