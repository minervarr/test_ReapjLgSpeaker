#!/usr/bin/env python3
"""Tests for xboom_devices.py — parsing, ranking and selection, no Bluetooth."""
from __future__ import annotations

import contextlib
import io
import json
import os
import tempfile
import unittest
from unittest import mock

import xboom_cli
import xboom_devices as devices

DEVICES_TEXT = """\
Device AA:BB:CC:DD:EE:01 LG-PL7(01)
Device AA:BB:CC:DD:EE:FF WH-1000XM5
Device 11:22:33:44:55:66 Office Printer
"""

CONNECTED_TEXT = "Device AA:BB:CC:DD:EE:01 LG-PL7(01)\n"

LG_INFO = """\
Device AA:BB:CC:DD:EE:01 (public)
\tName: LG-PL7(01)
\tAlias: LG-PL7(01)
\tClass: 0x0024041c
\tIcon: audio-card
\tPaired: yes
\tTrusted: yes
\tBlocked: no
\tConnected: yes
\tUUID: Serial Port               (00001101-0000-1000-8000-00805f9b34fb)
\tUUID: Audio Sink                (0000110b-0000-1000-8000-00805f9b34fb)
"""

HEADSET_INFO = """\
Device AA:BB:CC:DD:EE:FF (public)
\tName: WH-1000XM5
\tAlias: WH-1000XM5
\tIcon: audio-card
\tPaired: yes
\tTrusted: yes
\tConnected: no
\tUUID: Serial Port               (00001101-0000-1000-8000-00805f9b34fb)
"""

PRINTER_INFO = """\
Device 11:22:33:44:55:66 (public)
\tName: Office Printer
\tAlias: Office Printer
\tIcon: printer
\tPaired: yes
\tTrusted: no
\tConnected: no
"""

SHOW_TEXT = """\
Controller 28:D0:EA:86:F3:CA (public)
\tName: arch
\tPowered: yes
"""


def make_device(name: str, addr: str, info: str) -> devices.Device:
    return devices.device_from_info(addr, name, devices.parse_info(info))


class ParsingTests(unittest.TestCase):
    def test_devices(self) -> None:
        found = devices.parse_devices(DEVICES_TEXT)
        self.assertEqual(len(found), 3)
        self.assertEqual(found[0], ("AA:BB:CC:DD:EE:01", "LG-PL7(01)"))

    def test_info(self) -> None:
        info = devices.parse_info(LG_INFO)
        self.assertEqual(info["name"], "LG-PL7(01)")
        self.assertEqual(info["paired"], "yes")
        self.assertTrue(any(devices.SPP_UUID in uuid for uuid in info["uuids"]))

    def test_adapter(self) -> None:
        adapter = devices.parse_adapter(SHOW_TEXT)
        self.assertEqual(adapter.addr, "28:D0:EA:86:F3:CA")
        self.assertEqual(adapter.name, "arch")
        self.assertTrue(adapter.powered)

    def test_mac_normalisation(self) -> None:
        self.assertEqual(devices.normalise_mac("aa-bb-cc-dd-ee-ff"),
                         "AA:BB:CC:DD:EE:FF")
        self.assertTrue(devices.is_mac("AA:BB:CC:DD:EE:01"))
        self.assertFalse(devices.is_mac("LG-PL7"))

    def test_device_tags(self) -> None:
        device = make_device("LG-PL7(01)", "AA:BB:CC:DD:EE:01", LG_INFO)
        self.assertTrue(device.is_lg)
        self.assertTrue(device.has_spp)
        self.assertIn("connected", device.tags())
        self.assertIn("SPP", device.tags())


class RankingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.lg = make_device("LG-PL7(01)", "AA:BB:CC:DD:EE:01", LG_INFO)
        self.headset = make_device("WH-1000XM5", "AA:BB:CC:DD:EE:FF", HEADSET_INFO)
        self.printer = make_device("Office Printer", "11:22:33:44:55:66", PRINTER_INFO)

    def test_tiers(self) -> None:
        self.assertEqual(devices.tier(self.lg), 0)
        self.assertEqual(devices.tier(self.headset), 3)
        self.assertEqual(devices.tier(self.printer), 6)

    def test_rank_prefers_the_speaker(self) -> None:
        self.assertEqual(devices.rank([self.printer, self.headset, self.lg])[0],
                         self.lg)

    def test_choose_unique(self) -> None:
        self.assertEqual(devices.choose([self.lg, self.headset]), self.lg)

    def test_choose_ambiguous_raises_without_prompt(self) -> None:
        twin = devices.Device("22:22:22:22:22:22", "xboom twin", alias="xboom twin",
                              connected=True, paired=True, has_spp=True)
        with self.assertRaises(devices.DeviceError):
            devices.choose([self.lg, twin], allow_prompt=False)

    def test_choose_prompts(self) -> None:
        twin = devices.Device("22:22:22:22:22:22", "xboom twin", alias="xboom twin",
                              connected=True, paired=True, has_spp=True)
        chosen = devices.choose([self.lg, twin], allow_prompt=True,
                                ask=lambda prompt: "2",
                                write=lambda text: None)
        self.assertEqual(chosen.addr, twin.addr)

    def test_find_by_mac_name_and_substring(self) -> None:
        pool = [self.lg, self.headset]
        self.assertEqual(devices.find(pool, "AA:BB:CC:DD:EE:01"), [self.lg])
        self.assertEqual(devices.find(pool, "lg-pl7"), [self.lg])
        self.assertEqual(devices.find(pool, "pl7"), [self.lg])
        self.assertEqual(devices.find(pool, "nope"), [])


class CacheTests(unittest.TestCase):
    def test_remember_and_load(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"XDG_STATE_HOME": tmp}):
                devices.remember("AA:BB:CC:DD:EE:01")
                self.assertEqual(devices.load_last(), "AA:BB:CC:DD:EE:01")

    def test_no_cache(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"XDG_STATE_HOME": tmp}):
                self.assertIsNone(devices.load_last())


class ResolveTests(unittest.TestCase):
    def setUp(self) -> None:
        self.lg = make_device("LG-PL7(01)", "AA:BB:CC:DD:EE:01", LG_INFO)
        self.headset = make_device("WH-1000XM5", "AA:BB:CC:DD:EE:FF", HEADSET_INFO)
        patcher = mock.patch("xboom_devices.load_last", return_value=None)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_resolve_auto(self) -> None:
        out = io.StringIO()
        chosen = devices.resolve(None, devices=[self.lg, self.headset],
                                 console=mock.Mock(write=out.write))
        self.assertEqual(chosen.addr, self.lg.addr)
        self.assertIn("using", out.getvalue())

    def test_resolve_by_name_and_mac(self) -> None:
        pool = [self.lg, self.headset]
        quiet = mock.Mock(write=lambda text: None)
        self.assertEqual(devices.resolve("LG-PL7", devices=pool, console=quiet).addr,
                         self.lg.addr)
        self.assertEqual(devices.resolve("AA:BB:CC:DD:EE:FF", devices=pool,
                                         console=quiet).addr, self.headset.addr)

    def test_resolve_unknown_name_raises(self) -> None:
        with self.assertRaises(devices.DeviceError):
            devices.resolve("nope", devices=[self.lg])

    def test_resolve_mac_passthrough(self) -> None:
        chosen = devices.resolve("99:99:99:99:99:99", devices=[self.lg],
                                 console=mock.Mock(write=lambda text: None))
        self.assertEqual(chosen.addr, "99:99:99:99:99:99")

    def test_adapter_off_is_reported(self) -> None:
        adapter = devices.Adapter("28:D0:EA:86:F3:CA", "arch", False)
        with mock.patch("xboom_devices.list_devices",
                        return_value=(adapter, [self.lg])):
            with self.assertRaises(devices.DeviceError):
                devices.resolve(None)

    def test_env_var_is_honoured(self) -> None:
        with mock.patch.dict(os.environ, {"XBOOM_ADDR": "LG-PL7"}):
            chosen = devices.resolve(None, devices=[self.lg],
                                     console=mock.Mock(write=lambda text: None))
        self.assertEqual(chosen.addr, self.lg.addr)

    def test_preferred_cache_wins_in_the_same_tier(self) -> None:
        twin = devices.Device("22:22:22:22:22:22", "xboom twin", alias="xboom twin",
                              connected=True, paired=True, has_spp=True)
        chosen = devices.choose([self.lg, twin], preferred=twin.addr)
        self.assertEqual(chosen.addr, twin.addr)


class CliTests(unittest.TestCase):
    def test_devices_json(self) -> None:
        adapter = devices.Adapter("28:D0:EA:86:F3:CA", "arch", True)
        lg = make_device("LG-PL7(01)", "AA:BB:CC:DD:EE:01", LG_INFO)
        out = io.StringIO()
        with mock.patch("xboom_cli.xboom_devices.list_devices",
                        return_value=(adapter, [lg])), \
             contextlib.redirect_stdout(out):
            code = xboom_cli.main(["devices", "--json"])
        payload = json.loads(out.getvalue())
        self.assertEqual(code, 0)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["devices"][0]["addr"], lg.addr)
        self.assertEqual(payload["adapter"]["name"], "arch")


if __name__ == "__main__":
    unittest.main()
