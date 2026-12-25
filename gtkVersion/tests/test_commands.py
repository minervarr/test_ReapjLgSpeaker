from __future__ import annotations

import ctypes
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from xboom_gtk import commands  # noqa: E402
from xboom_gtk import ffi  # noqa: E402


def frame(cmd: int, payload: bytes, major: int | None) -> str:
    out = (ffi.c_uint8 * ffi.XB_MAX_FRAME)()
    length = ffi.c_size_t()
    array, pointer = ffi.u8_array(payload)
    model = 7 if major is None else major
    result = ffi.get_lib().xb_frame_build(model, cmd, pointer, len(payload),
                                          out, len(out),
                                          ctypes.byref(length))
    del array
    if result != ffi.XB_OK:
        raise AssertionError(f"frame build failed: {result}")
    return bytes(out[: length.value]).hex(" ")


class LightingTests(unittest.TestCase):
    def test_party_theme(self):
        (action,) = commands.lighting_theme(int(commands.LightingTheme.PARTY))
        self.assertEqual(action.cmd, 0x49)
        self.assertEqual(action.payload, b"\x00\x10")
        self.assertIsNone(action.fixed_major)
        self.assertEqual(frame(action.cmd, action.payload, action.fixed_major),
                         "41 54 07 49 02 00 10 ee")

    def test_party_beat(self):
        actions = commands.lighting_theme(int(commands.LightingTheme.PARTY),
                                          beat=True)
        self.assertEqual(actions[1].payload, b"\x03\x01")
        (beat,) = commands.party_beat(True)
        self.assertEqual(beat.payload, b"\x03\x01")
        self.assertEqual(frame(beat.cmd, beat.payload, beat.fixed_major),
                         "41 54 07 49 02 03 01 fa")

    def test_jellybean(self):
        actions = commands.jellybean(
            int(commands.JellybeanColor.SOUR_LEMON),
            int(commands.JellybeanSpeed.FAST), beat=True)
        self.assertEqual(len(actions), 2)
        self.assertEqual(actions[0].payload, b"\x00\x1a")
        self.assertEqual(actions[1].payload, b"\x07\x02\x01\x16")
        self.assertEqual(frame(actions[1].cmd, actions[1].payload,
                               actions[1].fixed_major),
                         "41 54 07 49 04 07 02 01 16 dc")

    def test_jellybean_rejects_bad_speed(self):
        with self.assertRaises(ValueError):
            commands.jellybean(20, speed=3)

    def test_refresh_is_read_only(self):
        actions = commands.lighting_refresh()
        self.assertEqual([a.payload for a in actions],
                         [b"\x02", b"\x05", b"", b"\x07"])


class EqualizerTests(unittest.TestCase):
    def test_preset(self):
        (action,) = commands.eq_preset(int(commands.EqPreset.CUSTOM))
        self.assertEqual(action.cmd, 0x1F)
        self.assertEqual(action.payload, b"\x00\x91")
        self.assertEqual(frame(action.cmd, action.payload, action.fixed_major),
                         "41 54 07 1f 02 00 91 6d")

    def test_status(self):
        (action,) = commands.eq_status()
        self.assertEqual(action.cmd, 0x67)
        self.assertEqual(action.payload, b"\x00")

    def test_reset(self):
        (action,) = commands.eq_reset()
        self.assertEqual(action.cmd, 0x6B)
        self.assertEqual(action.payload, b"\x02")
        self.assertEqual(frame(action.cmd, action.payload, action.fixed_major),
                         "41 54 07 6b 01 02 fd")


class SettingsTests(unittest.TestCase):
    def test_toggle(self):
        (action,) = commands.settings_toggle(0x06, True)
        self.assertEqual(action.fixed_major, 0x0D)
        self.assertEqual(action.payload, b"\x01")
        self.assertEqual(frame(action.cmd, action.payload, action.fixed_major),
                         "41 54 0d 06 01 01 fe")

    def test_led_display(self):
        (action,) = commands.settings_enum(0x49, int(commands.LedDisplay.ON))
        self.assertEqual(frame(action.cmd, action.payload, action.fixed_major),
                         "41 54 0d 49 01 02 fd")

    def test_bt_auto_power(self):
        (action,) = commands.settings_enum(
            0x5B, int(commands.BtAutoPower.CHARGING))
        self.assertEqual(action.payload, b"\x01")

    def test_av_sync(self):
        (action,) = commands.settings_number(0x1A, 120)
        self.assertEqual(action.payload, b"\x78")

    def test_sleep_timer(self):
        (action,) = commands.sleep_timer(255)
        self.assertEqual(action.fixed_major, 0x0D)
        self.assertEqual(frame(action.cmd, action.payload, action.fixed_major),
                         "41 54 0d 14 02 01 ff fe")

    def test_sleep_off(self):
        (action,) = commands.sleep_timer(0)
        self.assertEqual(frame(action.cmd, action.payload, action.fixed_major),
                         "41 54 0d 14 02 00 00 fe")

    def test_sleep_rejects_range(self):
        with self.assertRaises(ValueError):
            commands.sleep_timer(256)

    def test_settings_table_is_consistent(self):
        commands_by_byte = {row.cmd for row in commands.SETTINGS}
        self.assertEqual(len(commands_by_byte), len(commands.SETTINGS))
        for row in commands.SETTINGS:
            self.assertIn(row.kind, {"toggle", "enum", "number"})
            self.assertTrue(row.group)
            if row.kind == "enum":
                self.assertTrue(row.options)
            if row.kind == "number":
                self.assertLessEqual(row.minimum, row.maximum)


if __name__ == "__main__":
    unittest.main()
