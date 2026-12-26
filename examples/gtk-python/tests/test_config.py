from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from xboom_gtk import config, format  # noqa: E402


class ConfigTests(unittest.TestCase):
    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.ini"
            self.assertEqual(config.load_last_address(path), "")

    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nested" / "config.ini"
            config.save_last_address("AA:BB:CC:DD:EE:01", path)
            self.assertTrue(path.exists())
            self.assertEqual(config.load_last_address(path),
                             "AA:BB:CC:DD:EE:01")
            config.save_last_address("AA:BB:CC:DD:EE:FF", path)
            self.assertEqual(config.load_last_address(path),
                             "AA:BB:CC:DD:EE:FF")

    def test_corrupt_file_is_ignored(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.ini"
            path.write_text("not an ini\n", encoding="utf-8")
            self.assertEqual(config.load_last_address(path), "")


class HexTests(unittest.TestCase):
    def test_variants(self):
        expected = b"\x41\x54\x07"
        for text in ("41 54 07", "415407", "0x41, 0x54, 0x07",
                     "41:54:07"):
            self.assertEqual(format.parse_hex(text), expected)

    def test_odd_digits(self):
        with self.assertRaises(ValueError):
            format.parse_hex("415")

    def test_invalid(self):
        with self.assertRaises(ValueError):
            format.parse_hex("zz")

    def test_hex_bytes(self):
        self.assertEqual(format.hex_bytes(b"\x41\x54"), "41 54")
        self.assertEqual(format.hex_bytes(b"\x41\x54", compact=True), "4154")
        self.assertEqual(format.hex_bytes(b""), "")

    def test_frame_kind_name(self):
        self.assertEqual(format.frame_kind_name(11), "volume")
        self.assertEqual(format.frame_kind_name(99), "kind 99")


if __name__ == "__main__":
    unittest.main()
