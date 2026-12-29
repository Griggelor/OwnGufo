"""Local read-only correlation for the G64 incident. No model or driver call."""
import ctypes as c
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import secrets
import sys
import xml.etree.ElementTree as ET

# Server timestamps do not specify a UTC offset. Include both UTC and
# Europe/Berlin local time, plus a bounded interval for the subsequent boot.
START = "2026-12-22T23:50:00Z"
END = "2026-12-23T01:30:00Z"
TYPES = {("Microsoft-Windows-Resource-Exhaustion-Detector", "2004"): "resource",
         ("Display", "4101"): "display",
         ("Microsoft-Windows-Kernel-Power", "41"): "restart_report",
         ("EventLog", "6008"): "unexpected_shutdown_report"}
NS = "{http://schemas.microsoft.com/win/2004/08/events/event}"
LIMIT = 128
# Bound work before rendering. Keep the independent provider/time check below.
FILTER = " or ".join(f"(Provider[@Name='{name}'] and EventID={code})" for name, code in TYPES)
QUERY = (f"*[System[({FILTER}) "
         f"and TimeCreated[@SystemTime >= '{START}' and @SystemTime < '{END}']]]")


def read_event(xml):
    # Only the System header contributes fields. Do not retain free text,
    # raw event data, host or user identities, paths, or record identifiers.
    doc = ET.fromstring(xml)
    system = doc.find(NS+"System")
    if doc.tag != NS+"Event" or system is None:
        raise ValueError("header")
    def one(name):
        nodes = system.findall(NS+name)
        if len(nodes) != 1:
            raise ValueError("field")
        return nodes[0]
    if one("Channel").text != "System":
        raise ValueError("channel")
    raw = one("TimeCreated").attrib["SystemTime"]
    if not raw.endswith("Z"):
        raise ValueError("utc")
    when = datetime.fromisoformat(raw).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    provider, number = one("Provider").attrib["Name"], one("EventID").text
    if (provider, number) in TYPES and START <= when < END:
        return dict(kind=TYPES[provider, number], id=int(number), recorded_utc=when)


class Events:
    def __init__(self):
        dll = c.WinDLL("wevtapi.dll", use_last_error=True, winmode=0x800)
        handle, dword = c.c_void_p, c.c_uint32
        pd = c.POINTER(dword)
        def bind(name, result, *args):
            fn = getattr(dll, name)
            fn.argtypes, fn.restype = args, result
            return fn
        self.query = bind("EvtQuery", handle, handle, c.c_wchar_p, c.c_wchar_p, dword)
        self.next = bind("EvtNext", c.c_int, handle, dword, c.POINTER(handle), dword, dword, pd)
        self.render = bind("EvtRender", c.c_int, handle, handle, dword, dword, handle, pd, pd)
        self.close = bind("EvtClose", c.c_int, handle)

    def xml(self, event):
        # Size in bytes, inclusive of the terminal UTF-16 NUL.
        used, fields = c.c_uint32(), c.c_uint32()
        buf = c.create_unicode_buffer(131072)
        if not self.render(None, event, 1, c.sizeof(buf), buf, c.byref(used), c.byref(fields)):
            raise OSError("render")
        if not 0 < used.value <= c.sizeof(buf):
            raise ValueError("size")
        return buf.value

    def select(self, xpath, presence=False):
        result = self.query(None, "System", xpath, 1)  # EvtQueryChannelPath
        if not result:
            raise OSError("query")
        rows = []
        try:
            for i in range(LIMIT + 1):
                handle, count = c.c_void_p(), c.c_uint32()
                if not self.next(result, 1, c.byref(handle), 3000, 0, c.byref(count)):
                    if c.get_last_error() == 259:  # ERROR_NO_MORE_ITEMS
                        return False if presence else rows
                    raise OSError("next")
                try:
                    if count.value != 1 or not handle.value:
                        raise ValueError("count")
                    if presence:
                        return True
                    if i == LIMIT:
                        raise ValueError("limit")
                    entry = read_event(self.xml(handle))
                    if entry:
                        rows.append(entry)
                finally:
                    if handle.value:
                        self.close(handle)
        finally:
            self.close(result)


def report(api):
    earlier = api.select(f"*[System[TimeCreated[@SystemTime <= '{START}']]]", presence=True)
    later = api.select(f"*[System[TimeCreated[@SystemTime >= '{END}']]]", presence=True)
    rows = api.select(QUERY)
    return dict(schema="flash-events-g64-v1", launch_allowed=False, cause="unknown",
                window_utc=[START, END], earlier_record=earlier, later_record=later,
                events=sorted(rows, key=lambda x:x["recorded_utc"]))


def main(argv):
    if argv:
        return 2
    print("G64 am 23.12.2026. Nur lokale Systemereignisse, kein Modellstart.")
    print("Speichert nur Ereignistyp, Ereignis-ID, UTC-Zeit und Hinweise zum Zeitraum.")
    print("Systemprotokoll von", START, "bis", END, "(UTC, beide moeglichen Zeitbasen).")
    try:
        if input("Systemprotokoll lokal auswerten? [ja/Nein] ").strip().casefold() != "ja":
            print("Abgebrochen.")
            return 0
    except EOFError:
        print("Abgebrochen.")
        return 0
    try:
        if os.name != "nt":
            raise OSError("platform")
        data = report(Events())
        dest = Path(__file__).resolve().parents[1] / ("Flash-G64-Ereignisse-"+secrets.token_hex(6)+".json")
        with dest.open("x", encoding="ascii") as f:
            json.dump(data, f, indent=2)
        print("Bericht", dest.name, "Treffer", len(data["events"]))
        if not (data["earlier_record"] and data["later_record"]):
            print("Der Zeitraum ist im Protokoll nicht nachweisbar abgedeckt.")
        print("41/6008 sind nachtraegliche Meldungen. Protokollluecken sind moeglich.")
        print("Die Ursache bleibt offen. Flash Next bleibt gesperrt.")
        return 0
    except (OSError, ValueError, KeyError, ET.ParseError, AttributeError):
        print("Keine verlaessliche Auswertung. Flash Next bleibt gesperrt.")
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
