import unittest

from pack_adapter import select


class AdapterOnly(unittest.TestCase):
    def test_select(self):
        self.assertEqual(select(["integrations/stock-studio/bridge.py", "README.md",
                                 "integrations/stock-studio/checks/placement64.cpp"]),
                         ["bridge.py"])

    def test_needs_full(self):
        for name in ("src/a.cpp", "integrations/stock-studio/host.cpp", "CMakeLists.txt",
                     "integrations/stock-studio/engine64.json", "other/bridge.py"):
            with self.assertRaises(ValueError):
                select(["integrations/stock-studio/bridge.py", name])
        with self.assertRaises(ValueError):
            select(["README.md"])
