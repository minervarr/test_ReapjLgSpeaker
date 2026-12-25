#!/usr/bin/env python3
"""Tests for xboom_media.py — MPRIS wrapper, no D-Bus and no player."""
from __future__ import annotations

import subprocess
import unittest

import xboom_media
from xboom_media import MediaResult, control


class FakePlayerctl:
    """Stand-in for `playerctl`; records commands and returns scripted status."""

    def __init__(self, players=("firefox.instance_1_140",),
                 status=("Playing",), stop_rc=0, stop_status=None,
                 pause_rc=0, pause_status=None):
        self.players = tuple(players)
        self.status = list(status)
        self.stop_rc = stop_rc
        self.stop_status = stop_status
        self.pause_rc = pause_rc
        self.pause_status = pause_status
        self.calls: list[tuple[str, ...]] = []

    def _completed(self, cmd, rc=0, out="", err=""):
        return subprocess.CompletedProcess(cmd, rc, out, err)

    def __call__(self, cmd, **kwargs):
        self.calls.append(tuple(cmd))
        args = tuple(cmd[1:])
        if args == ("--list-all",):
            out = "".join(f"{name}\n" for name in self.players)
            return self._completed(cmd, 0, out)
        if args == ("--all-players", "status"):
            return self._completed(cmd, 0,
                                   "".join(f"{value}\n" for value in self.status))
        if args == ("--all-players", "play"):
            self.status = ["Playing"]
            return self._completed(cmd, 0)
        if args == ("--all-players", "pause"):
            if self.pause_rc:
                return self._completed(cmd, self.pause_rc, "", "pause failed")
            self.status = list(self.pause_status or ["Paused"])
            return self._completed(cmd, 0)
        if args == ("--all-players", "stop"):
            if self.stop_rc:
                return self._completed(cmd, self.stop_rc, "",
                                       "MPRIS Stop not supported")
            if self.stop_status is not None:
                self.status = list(self.stop_status)
            else:
                self.status = ["Stopped"]
            return self._completed(cmd, 0)
        return self._completed(cmd, 2, "", f"unexpected args: {args}")


class ControlTests(unittest.TestCase):
    def test_play_uses_all_players(self) -> None:
        fake = FakePlayerctl(status=("Paused",))
        result = control("play", playerctl="/usr/bin/playerctl", runner=fake,
                         settle=0)
        self.assertTrue(result.ok)
        self.assertEqual(result.players, ("firefox.instance_1_140",))
        self.assertEqual(result.commands,
                         (("playerctl", "--all-players", "play"),))
        self.assertEqual(result.after, ("Playing",))

    def test_pause_uses_all_players(self) -> None:
        fake = FakePlayerctl()
        result = control("pause", playerctl="/usr/bin/playerctl", runner=fake,
                         settle=0)
        self.assertTrue(result.ok)
        self.assertEqual(result.after, ("Paused",))
        self.assertEqual(result.commands,
                         (("playerctl", "--all-players", "pause"),))

    def test_stop_pauses_the_host_player(self) -> None:
        fake = FakePlayerctl()
        result = control("stop", playerctl="/usr/bin/playerctl", runner=fake,
                         settle=0)
        self.assertTrue(result.ok)
        self.assertFalse(result.fallback)
        self.assertEqual(result.after, ("Paused",))
        self.assertEqual(result.commands,
                         (("playerctl", "--all-players", "pause"),))

    def test_stop_escalates_when_pause_fails(self) -> None:
        fake = FakePlayerctl(pause_rc=1)
        result = control("stop", playerctl="/usr/bin/playerctl", runner=fake,
                         settle=0)
        self.assertTrue(result.ok)
        self.assertTrue(result.fallback)
        self.assertEqual(result.after, ("Stopped",))
        self.assertEqual(result.commands,
                         (("playerctl", "--all-players", "pause"),
                          ("playerctl", "--all-players", "stop")))

    def test_stop_escalates_when_pause_does_not_take(self) -> None:
        fake = FakePlayerctl(pause_status=("Playing",),
                             stop_status=("Stopped",))
        result = control("stop", playerctl="/usr/bin/playerctl", runner=fake,
                         settle=0)
        self.assertTrue(result.ok)
        self.assertTrue(result.fallback)
        self.assertEqual(result.after, ("Stopped",))

    def test_stop_reports_a_failed_stop_escalation(self) -> None:
        fake = FakePlayerctl(pause_rc=1, stop_rc=1)
        result = control("stop", playerctl="/usr/bin/playerctl", runner=fake,
                         settle=0)
        self.assertFalse(result.ok)
        self.assertTrue(result.fallback)
        self.assertIn("stop failed", result.error)

    def test_stop_reports_a_player_that_is_still_playing(self) -> None:
        fake = FakePlayerctl(pause_status=("Playing",),
                             stop_status=("Playing",))
        result = control("stop", playerctl="/usr/bin/playerctl",
                         runner=fake, settle=0)
        self.assertFalse(result.ok)
        self.assertTrue(result.fallback)
        self.assertIn("still playing", result.error)

    def test_no_players_is_an_error(self) -> None:
        fake = FakePlayerctl(players=())
        result = control("play", playerctl="/usr/bin/playerctl", runner=fake,
                         settle=0)
        self.assertFalse(result.ok)
        self.assertIn("no MPRIS media player", result.error)
        self.assertEqual(fake.calls, [("/usr/bin/playerctl", "--list-all")])

    def test_missing_playerctl_is_an_error(self) -> None:
        result = control("pause", playerctl="", settle=0)
        self.assertFalse(result.ok)
        self.assertIn("playerctl not found", result.error)

    def test_dry_run_does_not_execute(self) -> None:
        def fail(*_args, **_kwargs):
            raise AssertionError("dry-run executed playerctl")

        result = control("stop", playerctl="", runner=fail, dry_run=True)
        self.assertTrue(result.ok)
        self.assertTrue(result.dry_run)
        self.assertEqual(result.commands,
                         (("playerctl", "--all-players", "pause"),))
        self.assertIn("[dry-run] would run: playerctl --all-players pause",
                      result.summary())

    def test_timeout_is_reported(self) -> None:
        def timeout(cmd, **_kwargs):
            raise subprocess.TimeoutExpired(cmd, 5.0)

        result = control("play", playerctl="/usr/bin/playerctl",
                         runner=timeout, settle=0)
        self.assertFalse(result.ok)
        self.assertIn("timed out", result.error)

    def test_unknown_action_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            control("next", playerctl="/usr/bin/playerctl", settle=0)


class ShapeTests(unittest.TestCase):
    def test_summary_names_the_players_and_action(self) -> None:
        result = MediaResult(action="pause",
                             players=("firefox.instance_1_140",))
        self.assertEqual(result.summary(),
                         "paused firefox.instance_1_140")

    def test_summary_marks_the_fallback(self) -> None:
        result = MediaResult(action="stop", players=("firefox",),
                             fallback=True, after=("Stopped",))
        self.assertEqual(result.summary(), "stopped (hard stop) firefox")

    def test_json_shape(self) -> None:
        result = MediaResult(action="play", players=("firefox",),
                             before=("Paused",), after=("Playing",),
                             commands=(("playerctl", "--all-players", "play"),))
        payload = result.as_json()
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["action"], "play")
        self.assertEqual(payload["players"], ["firefox"])
        self.assertEqual(payload["commands"],
                         [["playerctl", "--all-players", "play"]])
        self.assertFalse(payload["fallback"])
        self.assertIsNone(payload["error"])

    def test_actions_are_the_public_surface(self) -> None:
        self.assertEqual(xboom_media.ACTIONS, ("play", "pause", "stop"))


if __name__ == "__main__":
    unittest.main()
