from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from xboom_gtk import ffi, protocol  # noqa: E402


class ProtocolTests(unittest.TestCase):
    def test_atlas(self):
        rows = protocol.read_atlas()
        self.assertEqual(len(rows), 99)
        volume = next(row for row in rows if row.cmd == 0x02)
        self.assertEqual(volume.name, "volume")
        self.assertEqual(volume.channel_text, "device")
        self.assertIn("volume", volume.search_text)
        sleep = next(row for row in rows
                     if row.cmd == 0x14 and row.fixed_major == 0x0D)
        self.assertEqual(sleep.channel_text, "0x0d")

    def test_build(self):
        self.assertEqual(protocol.build_frame(7, 0x02, b"\x1e\x0f"),
                         bytes.fromhex("41 54 07 02 02 1e 0f d1"))

    def test_classify(self):
        raw = protocol.build_frame(7, 0x02, b"\x1e\x0f")
        label, kind = protocol.classify_frame(raw, ffi.XB_OUTBOUND)
        self.assertEqual(label, "volume")
        self.assertEqual(kind, 11)

    def test_risk(self):
        risky, reason = protocol.risk(0x0E, b"")
        self.assertTrue(risky)
        self.assertIn("firmware", reason)
        risky, reason = protocol.risk(0x02, b"\x1e\x0f")
        self.assertFalse(risky)
        self.assertEqual(reason, "")

    def test_bad_frame(self):
        with self.assertRaises(ValueError):
            protocol.classify_frame(b"")


if __name__ == "__main__":
    unittest.main()
