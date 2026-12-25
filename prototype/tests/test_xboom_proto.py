#!/usr/bin/env python3
"""Codec and argument tests for the XBOOM tools (stdlib unittest, no hardware)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import xboom
from xboom_proto import Frame, build, describe, fmt, hx, parse_stream


class BuildTests(unittest.TestCase):
    def test_keepalive_matches_the_app_frame(self) -> None:
        self.assertEqual(build(0x00, 0x0B), bytes.fromhex("4154000b0000"))

    def test_volume_frame(self) -> None:
        self.assertEqual(
            build(0x07, 0x02, bytes([0x1E, 0x0F])),
            bytes.fromhex("41540702021e0fd1"))

    def test_payload_with_magic_bytes_is_not_confused_with_a_header(self) -> None:
        frame = build(0x07, 0x49, b"AT")
        frames, tail = parse_stream(frame)
        self.assertEqual(tail, b"")
        self.assertEqual(frames[0].payload, b"AT")

    def test_payload_longer_than_a_byte_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            build(0x07, 0x49, b"\x00" * 256)


class ParseTests(unittest.TestCase):
    def test_byte_at_a_time_keeps_the_frame(self) -> None:
        frame = build(0x07, 0x02, bytes([0x1E, 0x0F]))
        buf = b""
        frames: list[Frame] = []
        for byte in frame:
            frames, buf = parse_stream(buf + bytes([byte]))
            self.assertEqual(len(frames), 1 if not buf else 0)
        self.assertEqual(buf, b"")
        self.assertEqual(frames[0].raw, frame)
        self.assertTrue(frames[0].ok)

    def test_garbage_before_a_frame_is_skipped(self) -> None:
        noise = bytes.fromhex("ff550200ee10")
        frames, tail = parse_stream(noise + build(0x00, 0x0B))
        self.assertEqual(len(frames), 1)
        self.assertEqual(tail, b"")

    def test_partial_frame_is_returned_as_tail(self) -> None:
        frame = build(0x07, 0x16)
        frames, tail = parse_stream(frame[:3])
        self.assertEqual(frames, [])
        self.assertEqual(tail, frame[:3])

    def test_two_frames_in_one_read(self) -> None:
        first = build(0x07, 0x0A)
        second = build(0x07, 0x0B)
        frames, tail = parse_stream(first + second)
        self.assertEqual([f.cmd for f in frames], [0x0A, 0x0B])
        self.assertEqual(tail, b"")

    def test_bad_checksum_is_reported_not_dropped(self) -> None:
        frame = bytearray(build(0x07, 0x0A))
        frame[-1] ^= 0xFF
        frames, _ = parse_stream(bytes(frame))
        self.assertFalse(frames[0].ok)
        self.assertIn("BAD-CHK", fmt(frames[0]))

    def test_observed_query_reply(self) -> None:
        frames, tail = parse_stream(bytes.fromhex("41540d1603000a05ee"))
        self.assertEqual(tail, b"")
        self.assertEqual(frames[0].model, 0x0D)
        self.assertEqual(frames[0].cmd, 0x16)
        self.assertTrue(frames[0].ok)
        self.assertIn("firmware 0.10.5", describe(frames[0]))

    def test_observed_app_connect_frame(self) -> None:
        # 41 54 00 14 06 <six MAC bytes> <chk>
        frame = build(0x00, 0x14, bytes.fromhex("28d0ea86f3ca"))
        frames, _ = parse_stream(frame)
        self.assertEqual(frames[0].payload, bytes.fromhex("28d0ea86f3ca"))
        self.assertTrue(frames[0].ok)
        self.assertEqual(hx(frames[0].raw), hx(frame))

    def test_keepalive_reply_is_not_labelled_pause(self) -> None:
        frames, _ = parse_stream(build(0x00, 0x0B, b"\x07"))
        self.assertEqual(describe(frames[0], inbound=True), "keepalive reply")
        self.assertEqual(describe(frames[0]), "pause")

    def test_inbound_app_connect_is_not_labelled_sleep_timer(self) -> None:
        frames, _ = parse_stream(build(0x00, 0x14, bytes(6)))
        self.assertEqual(describe(frames[0], inbound=True),
                         "app-connect request")

    def test_inbound_transport_bytes_are_speaker_requests(self) -> None:
        # g6.l.D handles these as button requests to the app's local player;
        # they are not acknowledgements of the app's own notifications.
        for cmd, label in ((0x0A, "play request"),
                           (0x0B, "pause request"),
                           (0x0C, "stop request")):
            frame = Frame(7, cmd, b"", b"", True)
            self.assertIn(label, describe(frame, inbound=True))

    def test_outbound_stop_is_marked_inbound_only(self) -> None:
        frame = Frame(7, 0x0C, b"", b"", True)
        self.assertEqual(describe(frame), "stop (inbound only)")

    def test_removed_unverified_command_is_not_labelled(self) -> None:
        # 0x65 had no outbound call site and was removed from the atlas.
        self.assertNotIn(0x65, xboom.COMMANDS)

    def test_compact_format_omits_the_raw_bytes(self) -> None:
        frames, _ = parse_stream(build(0x07, 0x0A))
        self.assertNotIn("raw=", fmt(frames[0], raw=False))
        self.assertIn("raw=", fmt(frames[0]))


class ArgumentTests(unittest.TestCase):
    def test_percent_levels_use_the_model_range(self) -> None:
        self.assertEqual(xboom.parse_level("50%", 30), 15)
        self.assertEqual(xboom.parse_level("100%", 30), 30)
        self.assertEqual(xboom.parse_level("100%", 100), 100)
        self.assertEqual(xboom.parse_level("0%", 30), 0)

    def test_levels_are_clamped(self) -> None:
        self.assertEqual(xboom.parse_level("99", 30), 30)
        self.assertEqual(xboom.parse_level("-5", 30), 0)
        self.assertIsNone(xboom.parse_level("loud", 30))

    def test_hex_accepts_common_separators(self) -> None:
        self.assertEqual(xboom.parse_hex("41 54:07-16"), bytes.fromhex("41540716"))
        self.assertIsNone(xboom.parse_hex("zz"))

    def test_on_off_vocabulary(self) -> None:
        for text in ("on", "1", "yes", "TRUE"):
            self.assertIs(xboom.parse_on_off(text), True)
        for text in ("off", "0", "no", "False"):
            self.assertIs(xboom.parse_on_off(text), False)
        self.assertIsNone(xboom.parse_on_off("maybe"))


class LightingDescribeTests(unittest.TestCase):
    def test_supported_theme_reply_is_decoded(self) -> None:
        frame = Frame(7, 0x49, bytes.fromhex("021013141a00"), b"", True)
        text = describe(frame, inbound=True)
        self.assertIn("supported themes: party, water, forest, jellybean, off",
                      text)

    def test_current_theme_reply_is_decoded(self) -> None:
        frame = Frame(7, 0x49, bytes.fromhex("0014"), b"", True)
        self.assertIn("theme forest (20)", describe(frame, inbound=True))

    def test_jellybean_reply_is_decoded(self) -> None:
        frame = Frame(7, 0x49, bytes.fromhex("07020116"), b"", True)
        text = describe(frame, inbound=True)
        self.assertIn("jellybean speed=fast beat=on colour=sour lemon", text)


if __name__ == "__main__":
    unittest.main()
