from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Gtk
except Exception:  # pragma: no cover - environment without PyGObject
    Gtk = None

from xboom_gtk import profile  # noqa: E402


class UiTestBase(unittest.TestCase):
    profile_name = "debug"
    developer = None

    @classmethod
    def setUpClass(cls):
        if Gtk is None:
            raise unittest.SkipTest("PyGObject/GTK4 is not available")
        if not Gtk.init_check():
            raise unittest.SkipTest("no usable display")

    def setUp(self):
        from xboom_gtk.window import MainWindow

        profile.configure(self.profile_name, self.developer)
        self.window = MainWindow()

    def tearDown(self):
        self.window._shutdown()
        self.window.destroy()
        profile.reset()


class DebugUiTests(UiTestBase):
    profile_name = "debug"

    def test_pages_exist(self):
        names = [name for name, _title, _page in self.window._pages]
        self.assertEqual(names, [
            "connection", "overview", "monitor", "volume", "lighting",
            "equalizer", "settings", "commands", "about",
        ])
        self.assertEqual(len(self.window.commands_page._rows), 99)

    def test_monitor_selects_a_frame(self):
        from xboom_gtk import ffi
        from xboom_gtk.client import FrameEvent

        event = FrameEvent(
            kind=ffi.XB_EVENT_FRAME,
            direction=ffi.XB_INBOUND,
            model=7,
            cmd=0x49,
            checksum_ok=True,
            frame_kind=17,
            subtype=0,
            label="lighting report",
            payload=b"\x00\x1a",
            raw=bytes.fromhex("41 54 07 49 02 00 1a ed"),
            io_status=0,
            system_error=0,
        )
        self.window.monitor_page.add_event(event)
        self.window.monitor_page.selection.set_selected(0)
        self.assertIn("lighting report",
                      self.window.monitor_page.meta_label.get_text())
        self.assertIn("00 1a",
                      self.window.monitor_page.payload_label.get_text())

    def test_risky_command_is_blocked(self):
        page = self.window.commands_page
        for row, data in page._row_data.items():
            if data.cmd == 0x46:
                page.listbox.select_row(row)
                page.payload_entry.set_text("00 01 02")
                self.assertIn("Blocked", page.risk_label.get_text())
                self.assertFalse(page.send_button.get_sensitive())
                return
        self.fail("0x46 row not found in the atlas")

    def test_snapshot_reaches_pages(self):
        from xboom_gtk.state import Jellybean, Snapshot

        snapshot = Snapshot(
            model=7,
            firmware=(1, 4),
            lighting_theme=26,
            jellybean=Jellybean(2, 1, 22),
            lighting_supported=(0, 16, 26),
            lighting_colors={26: bytes(range(20, 26))},
        )
        self.window.snapshot = snapshot
        self.window._apply_snapshot()
        self.assertEqual(self.window.overview_page.theme_row.get_subtitle(),
                         "26 (jellybean)")
        self.assertEqual(self.window.lighting_page._theme_values,
                         [0, 16, 26])

    def test_connection_preselects_the_speaker(self):
        from xboom_gtk import devices

        page = self.window.connection_page
        page._config_address = "AA:BB:CC:DD:EE:01"
        page.address_row.set_text("")
        adapter = devices.Adapter("28:D0:EA:86:F3:CA", "arch", True)
        speakers = [
            devices.Device("AA:BB:CC:DD:EE:01", "LG-PL7(01)",
                           "LG-PL7(01)", paired=True, trusted=True,
                           connected=True, has_spp=True,
                           icon="audio-card"),
            devices.Device("AA:BB:CC:DD:EE:FF", "Keyboard", "Keyboard",
                           paired=True, trusted=True, icon="input-keyboard"),
        ]
        page._on_discovered(adapter, speakers, None)
        self.assertEqual(page.address_row.get_text(),
                         "AA:BB:CC:DD:EE:01")
        self.assertEqual(page.device_row.get_selected(), 0)
        self.assertEqual(page.device_row.get_model().get_n_items(), 1)
        self.assertIn("last used",
                      page.device_row.get_model().get_string(0))

        page.only_targets_row.set_active(False)
        self.assertEqual(page.device_row.get_model().get_n_items(), 2)

    def test_debug_shows_the_raw_surfaces(self):
        overview = self.window.overview_page
        self.assertIsNotNone(overview.blocks_group)
        self.assertIsNotNone(
            self.window.equalizer_page.preset_row.get_parent())
        missing = [group for group in self.window.settings_page._groups
                   if group.get_title() == "Unresolved"]
        self.assertEqual(len(missing), 1)


class ReleaseUiTests(UiTestBase):
    profile_name = "release"

    def test_simple_page_list(self):
        names = [name for name, _title, _page in self.window._pages]
        self.assertEqual(names, [
            "connection", "overview", "volume", "lighting", "equalizer",
            "settings", "about",
        ])
        self.assertFalse(self.window.dev)
        self.assertIsNone(self.window.monitor_page)
        self.assertIsNone(self.window.commands_page)

    def test_raw_surfaces_are_hidden(self):
        self.assertIsNone(self.window.overview_page.blocks_group)
        self.assertIsNone(self.window.equalizer_page.preset_row.get_parent())
        self.assertIsNone(self.window.equalizer_page.eq_block.get_parent())
        self.assertIsNone(self.window.about_page.native_group)
        titles = [group.get_title()
                  for group in self.window.settings_page._groups]
        self.assertNotIn("Unresolved", titles)

    def test_friendly_values(self):
        from xboom_gtk.state import Jellybean, Snapshot

        snapshot = Snapshot(
            model=7,
            firmware=(1, 4),
            eq_preset=0x91,
            lighting_theme=26,
            jellybean=Jellybean(2, 1, 22),
        )
        self.window.snapshot = snapshot
        self.window._apply_snapshot()
        self.assertEqual(self.window.overview_page.theme_row.get_subtitle(),
                         "Jellybean")
        self.assertEqual(self.window.overview_page.eq_row.get_subtitle(),
                         "Custom")
        self.assertEqual(
            self.window.overview_page.jellybean_row.get_subtitle(),
            "Sour Lemon · Fast, beat on")
        self.assertEqual(
            self.window.lighting_page.current_theme_row.get_subtitle(),
            "Jellybean")
        self.assertEqual(
            self.window.equalizer_page.current_row.get_subtitle(), "Custom")

    def test_developer_flag_restores_the_developer_pages(self):
        from xboom_gtk.window import MainWindow

        self.window._shutdown()
        self.window.destroy()
        profile.configure("release", developer=True)
        self.window = MainWindow()
        names = [name for name, _title, _page in self.window._pages]
        self.assertIn("monitor", names)
        self.assertIn("commands", names)
        self.assertTrue(self.window.dev)


if __name__ == "__main__":
    unittest.main()
