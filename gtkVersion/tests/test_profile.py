from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from xboom_gtk import profile  # noqa: E402


class ProfileResolutionTests(unittest.TestCase):
    def tearDown(self):
        profile.reset()

    def test_default_is_the_release_profile(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            active = profile.active()
        self.assertEqual(active.name, "release")
        self.assertFalse(active.developer_ui)
        self.assertTrue(active.is_release)

    def test_environment_selects_the_debug_profile(self):
        with mock.patch.dict(os.environ, {"XB_PROFILE": "Debug"}, clear=True):
            active = profile.active()
        self.assertEqual(active.name, "debug")
        self.assertTrue(active.developer_ui)

    def test_dev_flag_keeps_the_release_build(self):
        with mock.patch.dict(os.environ, {"XB_DEV": "on"}, clear=True):
            active = profile.active()
        self.assertEqual(active.name, "release")
        self.assertTrue(active.developer_ui)

    def test_unknown_profile_is_reported(self):
        with mock.patch.dict(os.environ, {"XB_PROFILE": "fast"}, clear=True):
            with self.assertRaises(ValueError):
                profile.active()

    def test_configure_overrides_the_environment(self):
        environment = {"XB_PROFILE": "release"}
        with mock.patch.dict(os.environ, environment, clear=True):
            profile.configure("debug")
            self.assertEqual(profile.active().name, "debug")
            self.assertTrue(profile.active().developer_ui)

    def test_configure_developer_off(self):
        profile.configure("release", developer=False)
        self.assertFalse(profile.active().developer_ui)

    def test_flags_are_consumed_and_removed(self):
        argv, name, developer = profile.consume_flags(
            ["xboom-gtk", "--debug", "--dev", "--display", ":0"])
        self.assertEqual(argv, ["xboom-gtk", "--display", ":0"])
        self.assertEqual(name, "debug")
        self.assertTrue(developer)

    def test_flags_do_not_touch_the_program_name(self):
        argv, name, developer = profile.consume_flags(["xboom-gtk"])
        self.assertEqual(argv, ["xboom-gtk"])
        self.assertIsNone(name)
        self.assertFalse(developer)

    def test_arguments_after_double_dash_are_kept(self):
        argv, name, developer = profile.consume_flags(
            ["xboom-gtk", "--", "--debug"])
        self.assertEqual(argv, ["xboom-gtk", "--", "--debug"])
        self.assertIsNone(name)
        self.assertFalse(developer)


class LibraryCandidateTests(unittest.TestCase):
    def test_release_prefers_its_own_tree(self):
        root = Path("/opt/xboom")
        candidates = profile.library_candidates("release", [root])
        self.assertEqual(candidates[0],
                         root / "build/release/lib/libxboom_ffi.so")
        self.assertEqual(candidates[1],
                         root / "build/lib/libxboom_ffi.so")
        self.assertEqual(candidates[2],
                         root / "build/debug/lib/libxboom_ffi.so")

    def test_debug_prefers_its_own_tree(self):
        root = Path("/opt/xboom")
        candidates = profile.library_candidates("debug", [root])
        self.assertEqual(candidates[0],
                         root / "build/debug/lib/libxboom_ffi.so")
        self.assertEqual(candidates[-1],
                         root / "build/release/lib/libxboom_ffi.so")

    def test_duplicate_roots_are_removed(self):
        root = Path("/opt/xboom")
        candidates = profile.library_candidates("release", [root, root])
        self.assertEqual(len(candidates), len(set(candidates)))
        self.assertEqual(len(candidates), 3)

    def test_existing_library_is_found(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "build/release/lib/libxboom_ffi.so"
            target.parent.mkdir(parents=True)
            target.write_bytes(b"")
            self.assertEqual(profile.profile_library("release", [root]),
                             target)
            self.assertIsNone(profile.profile_library("debug", [root]))


if __name__ == "__main__":
    unittest.main()
