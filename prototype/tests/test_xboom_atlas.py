#!/usr/bin/env python3
"""Tests for xboom_atlas.py — data integrity, no hardware."""
from __future__ import annotations

import unittest

from xboom_atlas import (
    ATLAS,
    MAJOR_DEVICE,
    AutoDj,
    Candle,
    Color,
    ColorSet,
    Dot,
    DotList,
    Eq,
    JellybeanColor,
    LightingMood,
    LightingSpeed,
    LightingTheme,
    MyStyleColor,
    Mood,
    Party,
    PlayMode,
    StageLighting,
    Woofer,
    entries,
    features,
    label,
)


class AtlasIntegrityTests(unittest.TestCase):
    def test_command_bytes_are_bytes(self) -> None:
        for entry in ATLAS:
            self.assertGreaterEqual(entry.cmd, 0, entry.name)
            self.assertLessEqual(entry.cmd, 0xFF, entry.name)

    def test_major_is_device_or_a_byte(self) -> None:
        for entry in ATLAS:
            if entry.major == MAJOR_DEVICE:
                continue
            self.assertGreaterEqual(int(entry.major, 0), 0, entry.name)
            self.assertLessEqual(int(entry.major, 0), 0xFF, entry.name)

    def test_every_entry_has_provenance(self) -> None:
        for entry in ATLAS:
            self.assertTrue(entry.name, entry.name)
            self.assertTrue(entry.feature, entry.name)
            self.assertTrue(entry.source, entry.name)
            self.assertIn(entry.evidence, ("static", "observed"), entry.name)

    def test_no_duplicate_variant(self) -> None:
        seen = set()
        for entry in ATLAS:
            key = (entry.major, entry.cmd, entry.name)
            self.assertNotIn(key, seen, entry.name)
            seen.add(key)

    def test_known_commands_are_present(self) -> None:
        names = {entry.name for entry in ATLAS}
        for name in ("play", "pause", "volume", "sleep_timer",
                     "party_strobe", "candle_effect", "dual_play",
                     "karaoke_vocal", "factory_reset", "firmware_data",
                     "app_connect_ack", "keepalive"):
            self.assertIn(name, names)

    def test_stop_is_not_an_outbound_device_command(self) -> None:
        # 0x0C is the speaker's stop request to the app (g6.l.D); the app
        # never sends it. It must not be exposed as an outbound atlas row.
        self.assertEqual(entries(cmd=0x0C, major=MAJOR_DEVICE), [])
        self.assertEqual(label(0x0C), "unknown 0x0c")


class LookupTests(unittest.TestCase):
    def test_label_device_major(self) -> None:
        self.assertEqual(label(0x02), "volume")
        self.assertEqual(label(0x49), "lighting_theme")

    def test_label_literal_major_prefers_exact(self) -> None:
        self.assertEqual(label(0x14, "0x00"), "app_connect_ack")
        self.assertEqual(label(0x0A, "0x41"), "usb_play_track")
        self.assertEqual(label(0x0A), "play")

    def test_label_unknown(self) -> None:
        self.assertEqual(label(0xFE), "unknown 0xfe")

    def test_overloaded_command_returns_variants(self) -> None:
        names = {entry.name for entry in entries(cmd=0x46)}
        self.assertEqual(names, {"folder_select", "factory_reset"})
        self.assertEqual({entry.name for entry in entries(cmd=0x48)},
                         {"dual_play", "audio_guidance"})

    def test_features_are_listed(self) -> None:
        found = features()
        for name in ("lighting", "equalizer", "dj mode", "firmware", "settings"):
            self.assertIn(name, found)


class EnumTests(unittest.TestCase):
    def test_values_match_the_decompiled_enums(self) -> None:
        self.assertEqual((Mood.CHANGE_MOOD, Mood.TOGGLE_MOOD), (1, 3))
        self.assertEqual((Color.CHANGE_BRIGHTNESS, Color.CHANGE_COLOR_SET), (3, 4))
        self.assertEqual(Party.CHANGE_PARTY_STROBE_FEATURE_STATE, 1)
        self.assertEqual(Candle.CHANGE_CANDLE_EFFECT_FEATURE_STATE, 1)
        self.assertEqual((Eq.RESET, Eq.USER_EQ_PRESET), (2, 4))
        self.assertEqual((AutoDj.CHANGE_AUTO_DJ_STATE, PlayMode.SEQUENTIAL), (1, 2))
        self.assertEqual((Dot.CHANGE_DOT_ANIMATION_STATUS, Dot.CHANGE_PLAYBACK_STATUS), (0, 4))
        self.assertEqual(DotList.ADD_STRING, 3)
        self.assertEqual(Woofer.EDIT_WOOFER_LIGHTING_MY_PICK_INFO, 1)
        self.assertEqual(StageLighting.CHANGE_STAGE_LIGHTING_BRIGHTNESS, 4)
        self.assertEqual((LightingMood.PARTY, LightingMood.NATURE), (3, 2))
        self.assertEqual((LightingTheme.PARTY, LightingTheme.JELLYBEAN,
                          LightingTheme.OFF), (16, 26, 0))
        self.assertEqual((MyStyleColor.GREEN, MyStyleColor.RANDOM), (3, 7))
        self.assertEqual((JellybeanColor.SOUR_LEMON,
                          JellybeanColor.BLENDED), (22, 25))
        self.assertEqual((LightingSpeed.SLOW, LightingSpeed.MODERATE,
                          LightingSpeed.FAST), (1, 0, 2))
        self.assertEqual(ColorSet.MY_PICK, 3)
        self.assertEqual(Mood.ERROR, 255)


if __name__ == "__main__":
    unittest.main()
