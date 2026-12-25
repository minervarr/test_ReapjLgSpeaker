from __future__ import annotations

import ctypes
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from xboom_gtk import ffi  # noqa: E402
from xboom_gtk.state import Jellybean, Snapshot, from_c_state  # noqa: E402


class SnapshotTests(unittest.TestCase):
    def make_state(self) -> ffi.State:
        state = ffi.State()
        state.struct_size = ctypes.sizeof(ffi.State)
        state.model = 7
        state.volume_state = 0x1E
        state.volume_max = 30
        state.has_peer_id = 1
        state.peer_id = 7
        state.has_firmware = 1
        state.firmware_major = 1
        state.firmware_minor = 4
        state.has_last_volume = 1
        state.last_volume = 15
        state.has_reported_volume = 1
        state.reported_volume = 16
        state.has_eq_preset = 1
        state.eq_preset = 0x91
        state.has_lighting_theme = 1
        state.lighting_theme = 26
        state.has_jellybean = 1
        state.jellybean_speed = 2
        state.jellybean_beat = 1
        state.jellybean_color = 22
        state.has_mood_supported = 1
        state.mood_supported = 0
        state.rx_count = 10
        state.tx_count = 11

        state.has_state_block = 1
        state.state_block.len = 4
        state.state_block.data[:4] = (0xFF, 0x00, 0x1E, 0x10)

        state.has_lighting_supported = 1
        state.lighting_supported.len = 3
        state.lighting_supported.data[:3] = (0x00, 0x10, 0x1A)

        state.lighting_block_count = 2
        state.lighting_blocks[0].key = 0
        state.lighting_blocks[0].len = 2
        state.lighting_blocks[0].data[:2] = (0x00, 0x10)
        state.lighting_blocks[1].key = 5
        state.lighting_blocks[1].len = 3
        state.lighting_blocks[1].data[:3] = (0x05, 0x1A, 0x06)

        state.lighting_color_count = 1
        state.lighting_colors[0].key = 26
        state.lighting_colors[0].len = 2
        state.lighting_colors[0].data[:2] = (0x14, 0x15)

        state.has_mood_list = 1
        state.mood_list.len = 2
        state.mood_list.data[:2] = (0x01, 0x02)
        return state

    def test_conversion(self):
        snapshot = from_c_state(self.make_state())
        self.assertIsInstance(snapshot, Snapshot)
        self.assertEqual(snapshot.model, 7)
        self.assertEqual(snapshot.firmware, (1, 4))
        self.assertEqual(snapshot.firmware_text, "1.4")
        self.assertEqual(snapshot.last_volume, 15)
        self.assertEqual(snapshot.reported_volume, 16)
        self.assertEqual(snapshot.volume_text, "16")
        self.assertEqual(snapshot.peer_id, 7)
        self.assertEqual(snapshot.eq_preset, 0x91)
        self.assertEqual(snapshot.lighting_theme, 26)
        self.assertEqual(snapshot.jellybean,
                         Jellybean(speed=2, beat=1, color=22))
        self.assertIs(snapshot.mood_supported, False)
        self.assertEqual(snapshot.state_block, b"\xff\x00\x1e\x10")
        self.assertEqual(snapshot.lighting_supported, (0x00, 0x10, 0x1A))
        self.assertEqual(snapshot.lighting_blocks[0], b"\x00\x10")
        self.assertEqual(snapshot.lighting_blocks[5], b"\x05\x1a\x06")
        self.assertEqual(snapshot.lighting_colors[26], b"\x14\x15")
        self.assertEqual(snapshot.mood_list, (1, 2))
        self.assertEqual(snapshot.rx_count, 10)
        self.assertEqual(snapshot.tx_count, 11)

    def test_unknown_fields_are_none(self):
        state = ffi.State()
        state.struct_size = ctypes.sizeof(ffi.State)
        state.model = 7
        state.volume_max = 30
        snapshot = from_c_state(state)
        self.assertIsNone(snapshot.firmware)
        self.assertIsNone(snapshot.last_volume)
        self.assertIsNone(snapshot.state_block)
        self.assertIsNone(snapshot.lighting_supported)

    def test_size_mismatch_is_rejected(self):
        state = ffi.State()
        state.struct_size = 1
        with self.assertRaises(ValueError):
            from_c_state(state)


if __name__ == "__main__":
    unittest.main()
