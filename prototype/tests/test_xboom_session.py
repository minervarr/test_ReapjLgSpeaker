#!/usr/bin/env python3
"""Tests for xboom_session.py — no sockets are opened."""
from __future__ import annotations

import io
import unittest
from unittest import mock

from xboom_proto import Frame, build
from xboom_session import Console, Session


def session(**kwargs) -> tuple[Session, io.StringIO]:
    stream = io.StringIO()
    options = dict(addr="00:00:00:00:00:00", dry=True, console=Console(stream))
    options.update(kwargs)
    return Session(**options), stream


class DryRunTests(unittest.TestCase):
    def test_open_does_not_touch_socket(self) -> None:
        sess, out = session()
        with mock.patch("xboom_link.socket.socket") as sock:
            sess.open()
        sock.assert_not_called()
        self.assertIn("no socket", out.getvalue())
        sess.close()

    def test_send_counts_and_prints(self) -> None:
        sess, out = session()
        sess.open()
        frame = build(7, 0x0A)
        self.assertTrue(sess.send(frame, "play"))
        self.assertEqual(sess.tx_count, 1)
        self.assertIn("tx 41 54 07 0a 00 00", out.getvalue())
        sess.close()

    def test_reconnect_in_dry_run(self) -> None:
        sess, _ = session()
        sess.open()
        sess.reconnect()
        self.assertFalse(sess.closed)
        sess.close()


class VolumeTests(unittest.TestCase):
    def test_volume_clamps_and_remembers(self) -> None:
        sess, _ = session(vol_max=30)
        sess.set_volume(99)
        self.assertEqual(sess.last_volume, 30)

    def test_volume_includes_learned_state(self) -> None:
        sess, out = session(state=0x1E)
        sess.set_volume(15)
        self.assertIn("41 54 07 02 02 1e 0f", out.getvalue())

    def test_step_refuses_without_baseline(self) -> None:
        sess, out = session()
        sess.step_volume(1)
        self.assertIn("no level readback", out.getvalue())
        self.assertIn("did not report a level", out.getvalue())
        self.assertIsNone(sess.last_volume)

    def test_echo_updates_the_level(self) -> None:
        sess, _ = session()
        sess._handle_rx(Frame(7, 0x02, b"\x1e\x0f", b"", True))
        self.assertEqual(sess.reported_volume, 15)
        self.assertEqual(sess.last_volume, 15)

    def test_state_block_updates_the_level(self) -> None:
        sess, _ = session()
        block = bytes.fromhex("ff001e0e" + "00" * 13)
        sess._handle_rx(Frame(7, 0x03, block, b"", True))
        self.assertEqual(sess.state, 0x1E)
        self.assertEqual(sess.reported_volume, 14)

    def test_step_uses_reported_level(self) -> None:
        sess, _ = session()
        sess._handle_rx(Frame(7, 0x02, b"\x1e\x0a", b"", True))
        sess.step_volume(1)
        self.assertEqual(sess.last_volume, 11)

    def test_step_uses_last_level(self) -> None:
        sess, _ = session()
        sess.set_volume(10)
        sess.step_volume(1)
        self.assertEqual(sess.last_volume, 11)

    def test_step_clamps(self) -> None:
        sess, _ = session(vol_max=30)
        sess.set_volume(30)
        sess.step_volume(1)
        self.assertEqual(sess.last_volume, 30)


class LearnTests(unittest.TestCase):
    def test_learns_state_byte(self) -> None:
        sess, _ = session()
        frame = Frame(7, 0x02, b"\x1e\x0f", b"", True)
        sess._learn(frame)
        self.assertEqual(sess.state, 0x1E)

    def test_learns_peer_id_only_from_query(self) -> None:
        sess, _ = session()
        sess._learn(Frame(0x0D, 0x16, b"\x00\x0a\x05", b"", True))
        self.assertEqual(sess.peer_id, 0x0D)

    def test_learns_supported_themes(self) -> None:
        sess, _ = session()
        sess._learn(Frame(7, 0x49, bytes.fromhex("021013141a00"), b"", True))
        self.assertEqual(sess.lighting_supported, (16, 19, 20, 26, 0))

    def test_learns_supported_jellybean_colours(self) -> None:
        sess, _ = session()
        sess._learn(Frame(7, 0x49,
                          bytes.fromhex("051a06141516171819"), b"", True))
        self.assertEqual(sess.lighting_colors,
                         {26: (20, 21, 22, 23, 24, 25)})

    def test_learns_jellybean_state(self) -> None:
        sess, _ = session()
        sess._learn(Frame(7, 0x49, bytes.fromhex("07020116"), b"", True))
        self.assertEqual(sess.lighting_jellybean, (2, 1, 22))

    def test_learns_mood_support_from_a_reply(self) -> None:
        sess, _ = session()
        sess._learn(Frame(7, 0x69, b"\x00\x01", b"", True))
        self.assertTrue(sess.mood_supported)
        self.assertEqual(sess.lighting_mood, 1)

    def test_mood_support_stays_unknown_without_a_reply(self) -> None:
        sess, _ = session()
        self.assertIsNone(sess.mood_supported)

    def test_does_not_change_model(self) -> None:
        sess, _ = session()
        sess._learn(Frame(0x0D, 0x16, b"\x00\x0a\x05", b"", True))
        self.assertEqual(sess.model, 7)

    def test_monitor_stays_quiet_by_default(self) -> None:
        sess, out = session()
        sess.monitor = False
        sess._handle_rx(Frame(7, 0x02, b"\x1e\x0f", b"", True))
        self.assertNotIn("rx ", out.getvalue())

    def test_monitor_prints_when_enabled(self) -> None:
        sess, out = session()
        sess.monitor = True
        sess._handle_rx(Frame(7, 0x02, b"\x1e\x0f", b"", True))
        self.assertIn("rx ", out.getvalue())

    def test_app_connect_ack_is_automatic_but_hidden(self) -> None:
        sess, out = session()
        sess.monitor = True
        payload = bytes.fromhex("2812ab34cd56")
        sess._handle_rx(Frame(0, 0x14, payload, b"", True))
        self.assertEqual(sess.tx_count, 1)
        self.assertNotIn("tx ", out.getvalue())   # ack is sent quietly
        self.assertIn("app-connect request", out.getvalue())


if __name__ == "__main__":
    unittest.main()
