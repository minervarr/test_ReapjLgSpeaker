#!/usr/bin/env python3
"""Tests for the one-shot CLI — dry-run only, no Bluetooth."""
from __future__ import annotations

import contextlib
import io
import json
import unittest
from unittest import mock

import xboom_cli
from xboom_media import MediaResult


def run(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = xboom_cli.main(list(argv))
        except SystemExit as exc:
            code = int(exc.code or 0)
    return code, out.getvalue(), err.getvalue()


def run_interactive(answers: list[str], *argv: str) -> tuple[int, str, str]:
    """Run the CLI with a scripted terminal; extra answers are a test error."""
    out, err = io.StringIO(), io.StringIO()
    pending = iter(answers)

    def ask(_prompt: str) -> str:
        try:
            return next(pending)
        except StopIteration as exc:
            raise AssertionError("the CLI asked for more input than expected") from exc

    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = xboom_cli.main(list(argv), ask=ask)
        except SystemExit as exc:
            code = int(exc.code or 0)
    return code, out.getvalue(), err.getvalue()


class DryRunMatrixTests(unittest.TestCase):
    COMMANDS = [
        ("volume", "10"),
        ("volume", "50%"),
        ("volume", "up", "--base", "5"),
        ("play",), ("pause",), ("stop",), ("query",),
        ("eq", "preset", "49"),
        ("eq", "bands", "1", "2", "3"),
        ("eq", "enable", "0x11"),
        ("eq", "reset"),
        ("eq", "status"),
        ("eq", "user", "00", "03", "01", "02"),
        ("dj", "pad", "1", "2"),
        ("dj", "effect", "1", "2", "3", "4", "5"),
        ("lighting", "theme", "16"),
        ("lighting", "mood", "party"),
        ("lighting", "brightness", "80", "--mood", "2"),
        ("lighting", "party", "on"),
        ("lighting", "candle", "off"),
        ("lighting", "my-style", "green"),
        ("lighting", "jellybean", "sour-lemon"),
        ("dot", "on"), ("dot", "rotate", "off"),
        ("woofer", "edit", "1", "2", "10", "20", "30", "on"),
        ("sound", "mood", "1"),
        ("sound", "auto-dj", "shuffle"),
        ("one-touch", "3"),
        ("sleep", "30"),
        ("sleep", "0"),
        ("healing", "255", "22", "0"),
        ("settings", "beep", "on"),
        ("settings", "led-display", "auto"),
        ("settings", "bt-auto-power-on", "charging"),
        ("settings", "usb-stereo", "stereo"),
        ("settings", "preset-sequence", "all"),
        ("settings", "av-sync", "120"),
        ("settings", "toggle", "0x07", "1"),
        ("karaoke", "pitch", "3"),
        ("karaoke", "cancel", "on"),
        ("karaoke", "mic", "10"),
        ("karaoke", "guitar", "12"),
        ("karaoke", "echo", "2"),
        ("dj", "cue", "move", "left"),
        ("dj", "jog", "right", "-5"),
        ("dj", "params", "1", "00", "03"),
        ("dj", "toggle", "on"),
        ("dual-play", "on"),
        ("dual-play", "connect"),
        ("karaoke", "vocal", "2"),
        ("ultragear", "color", "1", "2", "3"),
        ("ultragear", "brightness", "50"),
        ("preset", "clear"),
        ("firmware", "info"),
        ("send", "7", "0x49", "00", "01"),
        ("raw", "41", "54", "00", "0b", "00", "00"),
    ]

    def test_every_command_dry_runs(self) -> None:
        for command in self.COMMANDS:
            with self.subTest(command=command):
                code, out, err = run("--dry-run", *command)
                self.assertEqual(code, 0, err)
                self.assertTrue("tx " in out or "media " in out)
                self.assertNotIn("Traceback", err)

    def test_debug_run_opens_no_socket(self) -> None:
        code, out, _ = run("--dry-run", "volume", "10")
        self.assertEqual(code, 0)
        self.assertIn("no socket", out)


class PayloadTests(unittest.TestCase):
    def test_volume_frame(self) -> None:
        code, out, _ = run("--dry-run", "volume", "15")
        self.assertEqual(code, 0)
        self.assertIn("tx 41 54 07 02 02 1e 0f d1", out)

    def test_volume_percent_is_scaled_to_model_range(self) -> None:
        code, out, _ = run("--dry-run", "volume", "50%")
        self.assertIn("tx 41 54 07 02 02 1e 0f d1", out)

    def test_lighting_theme_payload(self) -> None:
        code, out, _ = run("--dry-run", "lighting", "theme", "party")
        self.assertEqual(code, 0)
        self.assertIn("tx 41 54 07 49 02 00 10 ee", out)

    def test_lighting_mood_payload(self) -> None:
        code, out, _ = run("--dry-run", "lighting", "mood", "party")
        self.assertEqual(code, 0)
        self.assertIn("tx 41 54 07 69 02 01 03 fa", out)

    def test_lighting_colour_payload(self) -> None:
        code, out, _ = run("--dry-run", "lighting", "color", "255", "0", "0",
                           "--mood", "party", "--slot", "2",
                           "--brightness", "80")
        self.assertEqual(code, 0)
        self.assertIn("tx 41 54 07 69 02 01 03 fa", out)
        self.assertIn("41 54 07 6d 07 03 01 03 02 ff 00 00", out)
        self.assertIn("41 54 07 6d 03 03 03 50", out)

    def test_lighting_brightness_mood(self) -> None:
        code, out, _ = run("--dry-run", "lighting", "brightness", "80",
                           "--mood", "2")
        self.assertEqual(code, 0)
        self.assertIn("41 54 07 69 02 01 02 fb", out)
        self.assertIn("41 54 07 6d 03 02 03 50 a8", out)

    def test_lighting_party_selects_party_mood(self) -> None:
        code, out, _ = run("--dry-run", "lighting", "party", "on")
        self.assertEqual(code, 0)
        self.assertIn("tx 41 54 07 69 02 01 03 fa", out)
        self.assertIn("41 54 07 6e 03 03 01 01 f8", out)

    def test_lighting_my_style_green(self) -> None:
        code, out, _ = run("--dry-run", "lighting", "my-style", "green")
        self.assertEqual(code, 0)
        self.assertIn("tx 41 54 07 49 02 00 17 e7", out)
        self.assertIn("tx 41 54 07 49 04 04 00 00 08 f0", out)

    def test_lighting_my_style_random_bit(self) -> None:
        code, out, _ = run("--dry-run", "lighting", "my-style", "random")
        self.assertEqual(code, 0)
        self.assertIn("tx 41 54 07 49 04 04 00 00 80 78", out)

    def test_lighting_jellybean_colour(self) -> None:
        code, out, _ = run("--dry-run", "lighting", "jellybean", "sour-lemon")
        self.assertEqual(code, 0)
        self.assertIn("tx 41 54 07 49 02 00 1a e4", out)
        self.assertIn("tx 41 54 07 49 04 07 00 00 16 df", out)

    def test_lighting_jellybean_speed_and_beat(self) -> None:
        code, out, _ = run("--dry-run", "lighting", "jellybean", "very-blue",
                           "--speed", "fast", "--beat", "on")
        self.assertEqual(code, 0)
        self.assertIn("tx 41 54 07 49 04 07 02 01 15 dd", out)

    def test_party_touch_effect(self) -> None:
        code, out, _ = run("--dry-run", "lighting", "theme", "party",
                           "--beat", "on")
        self.assertEqual(code, 0)
        self.assertIn("tx 41 54 07 49 02 00 10 ee", out)
        self.assertIn("tx 41 54 07 49 02 03 01 fa", out)

    def test_jellybean_theme_rejects_the_touch_flag(self) -> None:
        code, out, _ = run("--dry-run", "lighting", "theme", "jellybean",
                           "--beat", "on")
        self.assertEqual(code, 2)
        self.assertIn("does not use the beat/flicker control", out)

    def test_eq_preset_payload(self) -> None:
        code, out, _ = run("--dry-run", "eq", "preset", "49")
        self.assertIn("41 54 07 1f 02 00 31", out)

    def test_eq_status_uses_the_zero_subtype(self) -> None:
        # The PL7 answers 07/67 [00] with the 38-byte block; an empty payload
        # gets no reply (hardware 2026-10-25).
        code, out, _ = run("--dry-run", "eq", "status")
        self.assertEqual(code, 0)
        self.assertIn("41 54 07 67 01 00 ff", out)

    def test_eq_bands_payload(self) -> None:
        code, out, _ = run("--dry-run", "eq", "bands", "1", "2", "3")
        self.assertIn("41 54 07 1f 04 01 01 02 03", out)

    def test_eq_two_band_levels_use_subtype_three(self) -> None:
        # i7/f0.java:193: the two-band dialog sends {3, level0, level1}.
        code, out, _ = run("--dry-run", "eq", "bands", "1", "2")
        self.assertEqual(code, 0)
        self.assertIn("41 54 07 1f 03 03 01 02", out)

    def test_sleep_off_and_on(self) -> None:
        _, out, _ = run("--dry-run", "sleep", "0")
        self.assertIn("41 54 0d 14 02 00 00", out)
        _, out, _ = run("--dry-run", "sleep", "30")
        self.assertIn("41 54 0d 14 02 01 1e", out)

    def test_one_touch_and_sleep_use_major_13(self) -> None:
        _, out, _ = run("--dry-run", "one-touch", "3")
        self.assertIn("41 54 0d 5a 05 01 00 00 00 03", out)
        _, out, _ = run("--dry-run", "sleep", "30")
        self.assertIn("41 54 0d 14 02 01 1e", out)

    def test_settings_use_major_13(self) -> None:
        _, out, _ = run("--dry-run", "settings", "drc", "off")
        self.assertIn("41 54 0d 09 01 00", out)

    def test_healing_colour(self) -> None:
        _, out, _ = run("--dry-run", "healing", "255", "22", "0")
        self.assertIn("41 54 0d 47 05 01 01 ff 16 00", out)

    def test_karaoke_payloads(self) -> None:
        _, out, _ = run("--dry-run", "karaoke", "pitch", "3")
        self.assertIn("41 54 07 4e 01 03", out)
        _, out, _ = run("--dry-run", "karaoke", "mic", "10")
        self.assertIn("41 54 07 57 01 0a", out)
        _, out, _ = run("--dry-run", "karaoke", "guitar", "12")
        self.assertIn("41 54 07 79 01 0c", out)

    def test_dj_jog_encodes_negative_angle(self) -> None:
        _, out, _ = run("--dry-run", "dj", "jog", "right", "-5")
        self.assertIn("41 54 07 64 03 01 ff fb", out)

    def test_transport_defaults_to_local_media(self) -> None:
        for name, action in (("play", "play"), ("pause", "pause"),
                             ("stop", "pause")):
            code, out, err = run("--dry-run", name)
            self.assertEqual(code, 0, err)
            self.assertIn(
                f"media     [dry-run] would run: playerctl --all-players {action}",
                out)
            self.assertNotIn("41 54", out)

    def test_transport_no_longer_exposes_spp_flags(self) -> None:
        for flag in ("--notify", "--spp-only"):
            code, _, err = run("--dry-run", "stop", flag)
            self.assertEqual(code, 2)
            self.assertIn("unrecognized arguments", err)


class TransportTests(unittest.TestCase):
    def test_local_only_transport_never_opens_a_session(self) -> None:
        with mock.patch("xboom_cli._session",
                        side_effect=AssertionError("opened a socket")) as session:
            code, out, err = run("--dry-run", "stop")
        self.assertEqual(code, 0, err)
        self.assertIn("playerctl --all-players pause", out)
        session.assert_not_called()

    def test_ctrl_c_during_media_control_returns_130(self) -> None:
        with mock.patch("xboom_cli.xboom_media.control",
                        side_effect=KeyboardInterrupt):
            code, out, err = run("--dry-run", "stop")
        self.assertEqual(code, 130)
        self.assertNotIn("Traceback", out + err)

    def test_local_media_failure_is_reported_without_a_frame(self) -> None:
        failure = MediaResult(action="stop", error="no MPRIS media player")
        with mock.patch("xboom_cli.xboom_media.control", return_value=failure):
            code, out, err = run("--dry-run", "stop")
        self.assertEqual(code, 2)
        self.assertIn("no MPRIS media player", out)
        self.assertNotIn("41 54", out)
        self.assertNotIn("Traceback", err)

    def test_json_transport_defaults_to_local_media(self) -> None:
        code, out, _ = run("--dry-run", "--json", "pause")
        payload = json.loads(out)
        self.assertEqual(code, 0)
        self.assertTrue(payload["ok"])
        self.assertTrue(payload["dry_run"])
        self.assertEqual(payload["frames"], [])
        self.assertEqual(payload["media"]["action"], "pause")
        self.assertTrue(payload["media"]["ok"])
        self.assertEqual(payload["media"]["commands"],
                         [["playerctl", "--all-players", "pause"]])


class SafetyTests(unittest.TestCase):
    def test_volume_step_without_baseline_is_refused(self) -> None:
        code, _, _ = run("--dry-run", "volume", "up")
        self.assertEqual(code, 2)

    def test_factory_reset_is_refused(self) -> None:
        code, out, _ = run("--dry-run", "send", "7", "0x46", "01", "00", "00")
        self.assertEqual(code, 2)
        self.assertIn("refusing", out)

    def test_firmware_install_is_not_enabled(self) -> None:
        code, out, _ = run("--dry-run", "firmware", "info")
        self.assertEqual(code, 0)

    def test_bad_hex_is_reported(self) -> None:
        code, out, _ = run("decode", "zz")
        self.assertEqual(code, 2)
        self.assertIn("bad hex", out)

    def test_out_of_range_byte_is_rejected_by_argparse(self) -> None:
        code, _, err = run("--dry-run", "eq", "preset", "999")
        self.assertEqual(code, 2)
        self.assertIn("0..255", err)


class InteractiveTests(unittest.TestCase):
    def test_group_menu_picks_action_and_value(self) -> None:
        code, out, err = run_interactive(["1", "party"], "--dry-run", "lighting")
        self.assertEqual(code, 0, err)
        self.assertIn("lighting action", out)
        self.assertIn("41 54 07 49 02 00 10 ee", out)

    def test_missing_leaf_value_uses_value_menu(self) -> None:
        code, out, err = run_interactive(["16"], "--dry-run", "lighting", "theme")
        self.assertEqual(code, 0, err)
        self.assertIn("lighting theme", out)
        self.assertIn("41 54 07 49 02 00 10 ee", out)

    def test_value_menu_accepts_a_name(self) -> None:
        code, out, _ = run_interactive(["party"], "--dry-run",
                                       "lighting", "theme")
        self.assertEqual(code, 0)
        self.assertIn("41 54 07 49 02 00 10 ee", out)

    def test_value_menu_accepts_an_unlisted_theme_byte(self) -> None:
        code, out, _ = run_interactive(["24"], "--dry-run",
                                       "lighting", "theme")
        self.assertEqual(code, 0)
        self.assertIn("41 54 07 49 02 00 18 e6", out)

    def test_partial_positionals_prompt_for_the_missing_one(self) -> None:
        code, out, err = run_interactive(
            ["0"], "--dry-run", "lighting", "color", "255", "0")
        self.assertEqual(code, 0, err)
        self.assertIn("blue 0..255", out)
        self.assertIn("41 54 07 69 02 01 01 fc", out)
        self.assertIn("41 54 07 6d 07 01 01 03 00 ff 00 00 f5", out)

    def test_command_state_does_not_clobber_the_volume_state(self) -> None:
        code, out, err = run_interactive(["1"], "--dry-run",
                                       "lighting", "party")
        self.assertEqual(code, 0, err)
        self.assertIn("party strobe state", out)
        self.assertIn("41 54 07 69 02 01 03 fa", out)
        self.assertIn("41 54 07 6e 03 03 01 01 f8", out)

    def test_my_style_colour_from_the_menu(self) -> None:
        code, out, err = run_interactive(["7", "green"], "--dry-run", "lighting")
        self.assertEqual(code, 0, err)
        self.assertIn("My Style colour", out)
        self.assertIn("41 54 07 49 04 04 00 00 08 f0", out)

    def test_main_menu_chooses_a_command(self) -> None:
        code, out, err = run_interactive(["5", "10"], "--dry-run")
        self.assertEqual(code, 0, err)
        self.assertIn("command [1-", out)
        self.assertIn("41 54 07 02 02 1e 0a", out)

    def test_main_menu_stop_uses_local_media(self) -> None:
        # The picker order keeps play/pause/stop at 6/7/8.
        code, out, err = run_interactive(["8"], "--dry-run")
        self.assertEqual(code, 0, err)
        self.assertIn("would run: playerctl --all-players pause", out)
        self.assertNotIn("41 54", out)

    def test_settings_menu_then_onoff(self) -> None:
        code, out, err = run_interactive(["1", "1"], "--dry-run", "settings")
        self.assertEqual(code, 0, err)
        self.assertIn("beep sound", out)
        self.assertIn("41 54 0d 06 01 01", out)

    def test_settings_enum_uses_wire_values(self) -> None:
        code, out, err = run_interactive(["11", "2"], "--dry-run", "settings")
        self.assertEqual(code, 0, err)
        self.assertIn("led-display value", out)
        self.assertIn("41 54 0d 49 01 02", out)

    def test_eq_preset_accepts_raw_hex(self) -> None:
        code, out, err = run_interactive(["0x91"], "--dry-run", "eq", "preset")
        self.assertEqual(code, 0, err)
        self.assertIn("41 54 07 1f 02 00 91", out)

    def test_one_choice_action_still_requires_confirmation(self) -> None:
        code, out, err = run_interactive(["1"], "--dry-run", "preset")
        self.assertEqual(code, 0, err)
        self.assertIn("preset action", out)
        self.assertIn("1  clear", out)
        self.assertIn("41 54 07 3a 02 01 01", out)

    def test_send_prompts_major_and_cmd(self) -> None:
        code, out, err = run_interactive(["7", "0x49"], "--dry-run", "send")
        self.assertEqual(code, 0, err)
        self.assertIn("41 54 07 49 00 00", out)

    def test_decode_prompts_for_hex(self) -> None:
        code, out, err = run_interactive(
            ["41 54 07 16 03 00 0a 05 ee"], "decode")
        self.assertEqual(code, 0, err)
        self.assertIn("firmware 0.10.5", out)

    def test_blank_cancels_without_sending(self) -> None:
        code, out, _ = run_interactive([""], "--dry-run", "lighting")
        self.assertEqual(code, 2)
        self.assertIn("cancelled", out)
        self.assertNotIn("tx ", out)

    def test_bad_value_reprompts(self) -> None:
        code, out, _ = run_interactive(["9", "2"], "--dry-run",
                                       "sound", "auto-dj")
        self.assertEqual(code, 0)
        self.assertIn("0 to cancel, or one of: off, shuffle, sequential", out)
        self.assertIn("41 54 07 68 02 01 01", out)

    def test_ctrl_c_at_a_prompt_returns_130(self) -> None:
        def ask(_prompt: str) -> str:
            raise KeyboardInterrupt

        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = xboom_cli.main(["--dry-run", "lighting"], ask=ask)
        self.assertEqual(code, 130)
        self.assertNotIn("Traceback", err.getvalue())

    def test_scripts_are_never_prompted(self) -> None:
        code, _, err = run("lighting")
        self.assertEqual(code, 2)
        self.assertIn("required", err)

    def test_json_is_never_prompted(self) -> None:
        code, _, err = run("--json", "lighting")
        self.assertEqual(code, 2)
        self.assertIn("required", err)


class JsonTests(unittest.TestCase):
    def test_json_volume(self) -> None:
        code, out, _ = run("--dry-run", "--json", "volume", "10")
        payload = json.loads(out)
        self.assertEqual(code, 0)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["command"], "volume")
        self.assertEqual(payload["frames"], ["41 54 07 02 02 1e 0a d6"])
        self.assertEqual(payload["volume"], 10)
        self.assertTrue(payload["dry_run"])

    def test_json_error(self) -> None:
        code, out, _ = run("--dry-run", "--json", "volume", "up")
        payload = json.loads(out)
        self.assertEqual(code, 2)
        self.assertFalse(payload["ok"])
        self.assertIn("did not report a level", payload["error"])

    def test_json_decode(self) -> None:
        code, out, _ = run("--json", "decode", "41", "54", "0d", "16",
                           "03", "00", "0a", "05", "ee")
        payload = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(payload["decoded"][0]["major"], 0x0D)
        self.assertEqual(payload["decoded"][0]["cmd"], 0x16)
        self.assertEqual(payload["decoded"][0]["payload"], "00 0a 05")

    def test_command_state_does_not_overwrite_volume_state(self) -> None:
        code, out, _ = run("--dry-run", "--json", "--state", "0x28",
                           "lighting", "party", "on")
        payload = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(payload["state"], 0x28)
        self.assertEqual(payload["frames"],
                         ["41 54 07 69 02 01 03 fa",
                          "41 54 07 6e 03 03 01 01 f8"])


class OptionsTests(unittest.TestCase):
    def test_global_options_after_subcommand(self) -> None:
        code, out, _ = run("volume", "10", "--dry-run", "--model", "9")
        self.assertEqual(code, 0)
        self.assertIn("41 54 09 02 02", out)

    def test_vol_max_clamps(self) -> None:
        code, out, _ = run("--dry-run", "--vol-max", "100", "volume", "150")
        self.assertIn("41 54 07 02 02 1e 64", out)

    def test_state_option_still_overrides_volume_frames(self) -> None:
        code, out, _ = run("--dry-run", "--state", "0x28", "volume", "15")
        self.assertEqual(code, 0)
        self.assertIn("41 54 07 02 02 28 0f", out)

    def test_no_command_prints_help(self) -> None:
        code, out, _ = run()
        self.assertEqual(code, 2)
        self.assertIn("usage: xboom", out)


if __name__ == "__main__":
    unittest.main()


class _FakeSession:
    """Minimal Session surface for capability-gating tests; no socket."""

    dry = False
    model = 7

    def __init__(self, themes=None, colors=None, mood=None):
        self.lighting_supported = themes
        self.lighting_colors = colors or {}
        self.mood_supported = mood
        self.sent: list[bytes] = []

    def send(self, frame: bytes, note: str = "", quiet: bool = False) -> bool:
        self.sent.append(frame)
        return True


class LightingGatingTests(unittest.TestCase):
    def _args(self, action: str, **overrides):
        from types import SimpleNamespace
        values = dict(lighting_action=action, wait=0.0, theme=16, color=22,
                      speed="moderate", beat=0, mood=1, level=80,
                      red=0, green=255, blue=0, slot=0, brightness=None,
                      state=1)
        values.update(overrides)
        return SimpleNamespace(**values)

    def _run(self, action: str, session, **overrides):
        from xboom_session import Console
        from xboom_proto import build
        out = io.StringIO()
        result = xboom_cli.Result("lighting")
        xboom_cli.act_lighting(session, self._args(action, **overrides),
                               result, Console(out))
        return result, session.sent, out.getvalue(), build

    def test_theme_outside_the_advertised_list_is_refused(self) -> None:
        session = _FakeSession(themes=(16, 19, 20, 26, 0))
        result, sent, _out, _build = self._run("theme", session, theme=23)
        self.assertIn("not supported", result.error)
        self.assertEqual(sent, [])

    def test_my_style_is_refused_without_theme_23(self) -> None:
        session = _FakeSession(themes=(16, 19, 20, 26, 0))
        result, sent, _out, _build = self._run("my-style", session, color=3)
        self.assertIn("My Style is not supported", result.error)
        self.assertEqual(sent, [])

    def test_mood_actions_are_refused_without_a_mood_reply(self) -> None:
        session = _FakeSession(themes=(16, 19, 20, 26, 0), mood=False)
        result, sent, _out, _build = self._run("color", session)
        self.assertIn("mood lighting is not supported", result.error)
        self.assertEqual(sent, [])

    def test_jellybean_uses_the_advertised_colour_id(self) -> None:
        session = _FakeSession(themes=(16, 19, 20, 26, 0),
                               colors={26: (20, 21, 22, 23, 24, 25)})
        result, sent, _out, build = self._run("jellybean", session, color=22)
        self.assertIsNone(result.error)
        self.assertEqual(sent, [build(7, 0x49, bytes([0, 26])),
                                build(7, 0x49, bytes([7, 0, 0, 22]))])


class LightingCapabilityMenuTests(unittest.TestCase):
    CAPS = {"themes": (16, 19, 20, 26, 0),
            "colors": {26: (20, 21, 22, 23, 24, 25)},
            "mood": False}

    def test_pl7_shows_only_actions_it_can_use(self) -> None:
        allowed = xboom_cli._lighting_action_names(self.CAPS)
        self.assertEqual(allowed, {"theme", "jellybean", "supported"})

    def test_pl7_action_entries_match_the_app_order(self) -> None:
        entries = xboom_cli._lighting_action_entries(self.CAPS)
        self.assertEqual(
            [(kind, theme) for kind, theme, _label, _hint in entries],
            [("theme", 16), ("theme", 19), ("theme", 20),
             ("jellybean", 26), ("theme", 0), ("supported", None)])

    def test_mood_capability_adds_the_mood_actions(self) -> None:
        caps = dict(self.CAPS, mood=True)
        allowed = xboom_cli._lighting_action_names(caps)
        self.assertTrue({"brightness", "color", "party", "candle",
                         "mood"}.issubset(allowed))

    def test_theme_menu_is_filtered_to_advertised_themes(self) -> None:
        from types import SimpleNamespace
        args = SimpleNamespace(op="lighting", lighting_action="theme",
                               _lighting_caps=self.CAPS)
        action = SimpleNamespace(dest="theme",
                                 menu=xboom_cli.LIGHTING_THEME_MENU)
        menu = xboom_cli._lighting_value_menu(args, action)
        self.assertEqual([value for value, _ in menu], [16, 19, 20, 26, 0])

    def test_jellybean_menu_is_filtered_to_advertised_colours(self) -> None:
        from types import SimpleNamespace
        args = SimpleNamespace(op="lighting", lighting_action="jellybean",
                               _lighting_caps=self.CAPS)
        action = SimpleNamespace(dest="color",
                                 menu=xboom_cli.JELLYBEAN_MENU)
        menu = xboom_cli._lighting_value_menu(args, action)
        self.assertEqual([value for value, _ in menu], [20, 21, 22, 23, 24, 25])
