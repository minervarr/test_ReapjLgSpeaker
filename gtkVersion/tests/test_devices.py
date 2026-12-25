from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from xboom_gtk import devices  # noqa: E402

SHOW = """Controller 28:D0:EA:86:F3:CA (public)
\tName: arch
\tPowered: yes
"""

DEVICES = """Device 54:15:89:22:C5:D9 LG-PL7(D9)
Device AA:BB:CC:DD:EE:FF Keyboard
"""

CONNECTED = "Device 54:15:89:22:C5:D9 LG-PL7(D9)\n"

INFO_PL7 = """Device 54:15:89:22:C5:D9 (public)
\tName: LG-PL7(D9)
\tAlias: LG-PL7(D9)
\tClass: 0x0024041c (2360348)
\tIcon: audio-card
\tPaired: yes
\tBonded: yes
\tTrusted: yes
\tBlocked: no
\tConnected: yes
\tUUID: Serial Port               (00001101-0000-1000-8000-00805f9b34fb)
\tUUID: Audio Sink                (0000110b-0000-1000-8000-00805f9b34fb)
"""

INFO_KEYBOARD = """Device AA:BB:CC:DD:EE:FF (public)
\tName: Keyboard
\tPaired: yes
\tTrusted: yes
\tConnected: no
\tIcon: input-keyboard
"""


class FakeRunner:
    def __init__(self):
        self.calls = []

    def __call__(self, args, timeout=4.0):
        self.calls.append((list(args), timeout))
        if args == ["show"]:
            return SHOW
        if args == ["devices"]:
            return DEVICES
        if args == ["devices", "Connected"]:
            return CONNECTED
        if args[:1] == ["info"]:
            return {"54:15:89:22:C5:D9": INFO_PL7,
                    "AA:BB:CC:DD:EE:FF": INFO_KEYBOARD}.get(args[1], "")
        if "--timeout" in args:
            return ""
        return ""


class ParsingTests(unittest.TestCase):
    def test_parse_devices(self):
        self.assertEqual(devices.parse_devices(DEVICES), [
            ("54:15:89:22:C5:D9", "LG-PL7(D9)"),
            ("AA:BB:CC:DD:EE:FF", "Keyboard"),
        ])

    def test_parse_adapter(self):
        adapter = devices.parse_adapter(SHOW)
        self.assertEqual(adapter.addr, "28:D0:EA:86:F3:CA")
        self.assertEqual(adapter.name, "arch")
        self.assertTrue(adapter.powered)

    def test_parse_info(self):
        info = devices.parse_info(INFO_PL7)
        self.assertEqual(info["name"], "LG-PL7(D9)")
        self.assertEqual(info["icon"], "audio-card")
        self.assertTrue(info["paired"])
        self.assertTrue(info["connected"])
        self.assertTrue(any(devices.SPP_UUID in uuid
                            for uuid in info["uuids"]))

    def test_normalise_mac(self):
        self.assertEqual(devices.normalise_mac("54-15-89-22-c5-d9"),
                         "54:15:89:22:C5:D9")
        self.assertEqual(devices.normalise_mac("not a mac"), "")


class SelectionTests(unittest.TestCase):
    def sample(self) -> list[devices.Device]:
        return [
            devices.Device("54:15:89:22:C5:D9", "LG-PL7(D9)",
                           "LG-PL7(D9)", paired=True, trusted=True,
                           connected=True, has_spp=True, icon="audio-card"),
            devices.Device("AA:BB:CC:DD:EE:FF", "Keyboard", "Keyboard",
                           paired=True, trusted=True, icon="input-keyboard"),
            devices.Device("11:22:33:44:55:66", "xboom-mini", "xboom-mini",
                           paired=True, has_spp=True, icon="audio-card"),
        ]

    def test_target_filter(self):
        pl7, keyboard, xboom = self.sample()
        self.assertTrue(pl7.is_target)
        self.assertTrue(xboom.is_target)
        self.assertFalse(keyboard.is_target)
        self.assertEqual(devices.Device("00:00:00:00:00:00",
                                        "A501 Speaker").is_target, True)

    def test_rank_prefers_connected_spp_target(self):
        ranked = devices.rank(self.sample())
        self.assertEqual(ranked[0].addr, "54:15:89:22:C5:D9")

    def test_recommended_prefers_last_address_in_top_tier(self):
        first = devices.Device("54:15:89:22:C5:D9", "LG-PL7(D9)",
                               paired=True, connected=True, has_spp=True,
                               icon="audio-card")
        second = devices.Device("11:22:33:44:55:66", "xboom-mini",
                                paired=True, connected=True, has_spp=True,
                                icon="audio-card")
        chosen = devices.recommended([first, second],
                                     "11:22:33:44:55:66")
        self.assertEqual(chosen.addr, "11:22:33:44:55:66")

    def test_recommended_ignores_unrelated_devices(self):
        keyboard = self.sample()[1]
        self.assertIsNone(devices.recommended([keyboard]))

    def test_recommended_empty(self):
        self.assertIsNone(devices.recommended([]))

    def test_find_by_name(self):
        matches = devices.find(self.sample(), "pl7")
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0].addr, "54:15:89:22:C5:D9")


class BlueZTests(unittest.TestCase):
    def test_list_devices(self):
        runner = FakeRunner()
        adapter, found = devices.list_devices(runner=runner)
        self.assertEqual(adapter.addr, "28:D0:EA:86:F3:CA")
        by_addr = {device.addr: device for device in found}
        pl7 = by_addr["54:15:89:22:C5:D9"]
        self.assertTrue(pl7.connected)
        self.assertTrue(pl7.has_spp)
        self.assertTrue(pl7.paired)
        self.assertIn("SPP", pl7.tags)
        self.assertFalse(by_addr["AA:BB:CC:DD:EE:FF"].has_spp)

    def test_scan_uses_timeout(self):
        runner = FakeRunner()
        devices.scan(5, runner=runner)
        self.assertIn((["--timeout", "5", "scan", "on"], 8.0),
                      runner.calls)

    def test_discover_scans_first(self):
        runner = FakeRunner()
        devices.discover(scan_first=True, seconds=2, runner=runner)
        self.assertEqual(runner.calls[0][0],
                         ["--timeout", "2", "scan", "on"])
        self.assertIn(["show"], [args for args, _timeout in runner.calls])

    def test_missing_adapter(self):
        def runner(args, timeout=4.0):
            if args == ["show"]:
                return "No default controller available\n"
            return ""
        with self.assertRaises(devices.DeviceError):
            devices.list_devices(runner=runner)

    def test_info_failure_uses_fallback_name(self):
        base = FakeRunner()

        def runner(args, timeout=4.0):
            if args[:1] == ["info"] and args[1] == "AA:BB:CC:DD:EE:FF":
                raise devices.DeviceError("device disappeared")
            return base(args, timeout)

        _adapter, found = devices.list_devices(runner=runner)
        keyboard = next(device for device in found
                        if device.addr == "AA:BB:CC:DD:EE:FF")
        self.assertEqual(keyboard.name, "Keyboard")
        self.assertFalse(keyboard.connected)


if __name__ == "__main__":
    unittest.main()
