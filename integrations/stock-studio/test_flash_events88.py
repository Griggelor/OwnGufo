"""No application messages, raw data or machine identifiers in the incident record."""
import ctypes as c
import json
import os
import unittest
from unittest.mock import patch, Mock

import flash_events88 as fe


def sample(provider="Display", event="4101", time="2026-12-23T00:00:19.1234567Z"):
    return f"""<Event xmlns="{fe.NS[1:-1]}"><System>
      <Provider Name="{provider}" /><EventID>{event}</EventID>
      <TimeCreated SystemTime="{time}" /><Channel>System</Channel>
      <Computer>PRIVATE</Computer><Security UserID="PRIVATE" /></System>
      <EventData><Data Name="path">PRIVATE</Data></EventData></Event>"""


class Events(unittest.TestCase):
    def test_exact_provider_id_and_time(self):
        for (provider, number), kind in fe.TYPES.items():
            entry = fe.read_event(sample(provider, number))
            self.assertEqual(entry, dict(kind=kind, id=int(number), recorded_utc="2026-12-23T00:00:19Z"))
            self.assertIsNone(fe.read_event(sample("Other", number)))
        self.assertIsNone(fe.read_event(sample(event="41")))
        self.assertIsNone(fe.read_event(sample(time="2026-12-22T23:49:59.9999999Z")))
        self.assertIsNotNone(fe.read_event(sample(time=fe.START)))
        self.assertIsNone(fe.read_event(sample(time=fe.END)))
        with self.assertRaises(ValueError):
            fe.read_event(sample(time="2026-12-23T01:00:19"))
        with self.assertRaises(ValueError):
            fe.read_event(sample().replace("</System>","<EventID>41</EventID></System>"))

    def test_empty_and_reboot_are_inconclusive(self):
        for rows in ([], [fe.read_event(sample("Microsoft-Windows-Kernel-Power","41"))]):
            api = Mock()
            api.select.side_effect = [False, True, rows]
            report = fe.report(api)
            self.assertFalse(report["earlier_record"])
            self.assertEqual(report["cause"], "unknown")
            self.assertFalse(report["launch_allowed"])
            self.assertNotIn("PRIVATE", json.dumps(report))

    def test_handles_closed_on_malformed_and_oversized_results(self):
        api = object.__new__(fe.Events)
        api.query = Mock(return_value=100)
        api.close = Mock()
        def step(q, n, handle, ms, flags, count):
            c.cast(handle, c.POINTER(c.c_void_p))[0] = 123
            c.cast(count, c.POINTER(c.c_uint32))[0] = 1
            return 1
        api.next = step
        api.xml = Mock(return_value=sample())
        self.assertTrue(api.select(fe.QUERY, presence=True))
        api.xml.assert_not_called()
        self.assertEqual(api.close.call_count, 2)
        with patch.object(fe, "LIMIT", 2), self.assertRaisesRegex(ValueError, "limit"):
            api.select(fe.QUERY)
        self.assertEqual(api.close.call_count, 6)
        api.xml.side_effect = OSError("read")
        with self.assertRaises(OSError):
            api.select(fe.QUERY)
        self.assertEqual(api.close.call_count, 8)

    def test_opt_in_only(self):
        with patch.object(fe, "Events", side_effect=AssertionError), \
                patch("builtins.input", side_effect=["", "nein", "y", EOFError]):
            for _ in range(4):
                self.assertEqual(fe.main([]), 0)
            self.assertEqual(fe.main(["--run"]), 2)

    @unittest.skipUnless(os.name == "nt" and os.environ.get("GITHUB_ACTIONS")=="true"
                         and os.environ.get("OWNGUFO_EVENT_TEST")=="github-hosted",
                         "read only the disposable Windows CI runner's System channel")
    def test_real_windows_api(self):
        # Exercise the actual time filter and a real render, keeping no raw event.
        api = fe.Events()
        self.assertFalse(fe.report(api)["launch_allowed"])
        capture = api.xml
        class Seen(Exception):
            pass
        def validate(handle):
            fe.read_event(capture(handle))
            raise Seen()
        api.xml = validate
        with self.assertRaises(Seen):
            api.select("*")
