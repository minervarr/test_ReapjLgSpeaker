from __future__ import annotations

import ctypes
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from xboom_gtk import ffi  # noqa: E402
from xboom_gtk.client import Client, ClientError  # noqa: E402


def build_frame(cmd: int, payload: bytes = b"", model: int = 7) -> bytes:
    out = (ffi.c_uint8 * ffi.XB_MAX_FRAME)()
    length = ffi.c_size_t()
    array, pointer = ffi.u8_array(payload)
    result = ffi.get_lib().xb_frame_build(model, cmd, pointer, len(payload),
                                         out, len(out), ctypes.byref(length))
    if result != ffi.XB_OK:
        raise AssertionError(f"frame build failed: {result}")
    del array
    return bytes(out[: length.value])


class AbiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib = ffi.get_lib()

    def test_version(self):
        self.assertEqual(self.lib.xb_ffi_version(), ffi.XB_FFI_VERSION)

    def test_struct_sizes(self):
        sizes = {
            "state": (ffi.State, self.lib.xb_sizeof_state),
            "event": (ffi.Event, self.lib.xb_sizeof_event),
            "device": (ffi.DeviceRecord, self.lib.xb_sizeof_device),
            "action": (ffi.Action, self.lib.xb_sizeof_action),
            "setting_def": (ffi.SettingDef, self.lib.xb_sizeof_setting_def),
            "command_info": (ffi.CommandInfo, self.lib.xb_sizeof_command_info),
            "inbound_info": (ffi.InboundInfo, self.lib.xb_sizeof_inbound_info),
            "classification": (ffi.Classification,
                              self.lib.xb_sizeof_classification),
        }
        for name, (structure, function) in sizes.items():
            self.assertEqual(ctypes.sizeof(structure), function(),
                             f"{name} struct size differs from C")

    def test_frame_round_trip(self):
        raw = build_frame(0x02, b"\x1e\x0f")
        self.assertEqual(raw, bytes.fromhex("41 54 07 02 02 1e 0f d1"))

        frames = (ffi.Event * 4)()
        count = ffi.c_size_t()
        array = (ffi.c_uint8 * len(raw)).from_buffer_copy(raw)
        result = self.lib.xb_parse_frames(
            ctypes.cast(array, ctypes.POINTER(ffi.c_uint8)), len(raw),
            ffi.XB_OUTBOUND, frames, 4, ctypes.byref(count))
        self.assertEqual(result, ffi.XB_OK)
        self.assertEqual(count.value, 1)
        event = frames[0]
        self.assertEqual(event.model, 7)
        self.assertEqual(event.cmd, 0x02)
        self.assertTrue(event.checksum_ok)
        self.assertEqual(event.label, b"volume")
        self.assertEqual(bytes(event.payload[: event.payload_len]),
                         b"\x1e\x0f")

    def test_parse_noise(self):
        raw = b"\x00\x41" + build_frame(0x03) + b"\xff"
        frames = (ffi.Event * 4)()
        count = ffi.c_size_t()
        array = (ffi.c_uint8 * len(raw)).from_buffer_copy(raw)
        result = self.lib.xb_parse_frames(
            ctypes.cast(array, ctypes.POINTER(ffi.c_uint8)), len(raw),
            ffi.XB_INBOUND, frames, 4, ctypes.byref(count))
        self.assertEqual(result, ffi.XB_OK)
        self.assertEqual(count.value, 1)
        self.assertEqual(frames[0].cmd, 0x03)

    def test_classify(self):
        raw = build_frame(0x02, b"\x1e\x0f")
        result_struct = ffi.Classification()
        array = (ffi.c_uint8 * len(raw)).from_buffer_copy(raw)
        result = self.lib.xb_classify(
            ctypes.cast(array, ctypes.POINTER(ffi.c_uint8)), len(raw),
            ffi.XB_OUTBOUND, ctypes.byref(result_struct))
        self.assertEqual(result, ffi.XB_OK)
        self.assertEqual(result_struct.label, b"volume")
        self.assertEqual(result_struct.kind, 11)  # FrameKind::Volume

    def test_atlas(self):
        self.assertEqual(self.lib.xb_atlas_outbound_count(), 99)
        row = ffi.CommandInfo()
        self.assertEqual(self.lib.xb_atlas_find_outbound(0x02, -1,
                                                         ctypes.byref(row)), 1)
        self.assertEqual(row.name, b"volume")
        self.assertEqual(row.major_policy, 0)

        sleep = ffi.CommandInfo()
        self.assertEqual(self.lib.xb_atlas_find_outbound(0x14, 0x0D,
                                                         ctypes.byref(sleep)),
                         1)
        self.assertEqual(sleep.name, b"sleep_timer")
        self.assertEqual(sleep.fixed_major, 0x0D)

        first = ffi.CommandInfo()
        self.assertEqual(self.lib.xb_atlas_outbound_row(0,
                                                        ctypes.byref(first)), 1)
        self.assertGreater(len(first.name), 0)

        inbound = ffi.InboundInfo()
        self.assertEqual(self.lib.xb_atlas_find_inbound(0x0B,
                                                        ctypes.byref(inbound)),
                         1)
        self.assertGreater(len(inbound.name), 0)

    def test_risk(self):
        reason = ctypes.create_string_buffer(ffi.XB_MAX_ERROR)
        self.assertEqual(self.lib.xb_risk(0x0E, None, 0, reason,
                                          len(reason)), 1)
        self.assertIn(b"firmware", reason.value)

        payload = bytes((1, 0, 0))
        array, pointer = ffi.u8_array(payload)
        self.assertEqual(self.lib.xb_risk(0x46, pointer, len(payload), reason,
                                          len(reason)), 1)
        del array

        safe = bytes((0x1E, 15))
        array, pointer = ffi.u8_array(safe)
        self.assertEqual(self.lib.xb_risk(0x02, pointer, len(safe), reason,
                                          len(reason)), 0)
        del array

    def test_address_parse(self):
        output = ctypes.create_string_buffer(32)
        self.assertEqual(
            self.lib.xb_address_parse(b"AA:BB:CC:DD:EE:01", output,
                                      len(output)), 1)
        self.assertEqual(output.value, b"AA:BB:CC:DD:EE:01")
        self.assertEqual(
            self.lib.xb_address_parse(b"not-an-address", output,
                                      len(output)), 0)

    def test_names(self):
        self.assertEqual(self.lib.xb_lighting_theme_name(16), b"party")
        self.assertEqual(self.lib.xb_jellybean_color_name(22),
                         b"sour lemon")


class ClientTests(unittest.TestCase):
    def test_defaults_without_connection(self):
        client = Client()
        try:
            self.assertFalse(client.connected())
            self.assertEqual(client.channel, 0)
            self.assertEqual(client.poll_events(), [])
            self.assertEqual(client.dropped_events(), 0)
            snapshot = client.snapshot()
            self.assertEqual(snapshot.model, 7)
            self.assertEqual(snapshot.volume_max, 30)
            self.assertIsNone(snapshot.firmware)
            self.assertIsNone(snapshot.state_block)
            with self.assertRaises(ClientError) as caught:
                client.send_volume(10)
            self.assertEqual(caught.exception.code, ffi.XB_ERR_NOT_CONNECTED)
        finally:
            client.close()

    def test_risky_command_is_refused_before_connection(self):
        client = Client()
        try:
            with self.assertRaises(ClientError) as caught:
                client.send_command(0x0E, b"\x00")
            self.assertEqual(caught.exception.code,
                             ffi.XB_ERR_RISKY_COMMAND)
        finally:
            client.close()

    def test_invalid_address_is_rejected_without_connecting(self):
        client = Client()
        try:
            with self.assertRaises(ClientError) as caught:
                client.connect("not-an-address")
            self.assertEqual(caught.exception.code,
                             ffi.XB_ERR_INVALID_ADDRESS)
        finally:
            client.close()

    def test_sends_require_a_connection(self):
        client = Client()
        try:
            for operation in (
                lambda: client.send_command(0x03),
                client.send_full_query,
            ):
                with self.assertRaises(ClientError) as caught:
                    operation()
                self.assertEqual(caught.exception.code,
                                 ffi.XB_ERR_NOT_CONNECTED)
        finally:
            client.close()

    def test_close_is_idempotent(self):
        client = Client()
        client.close()
        client.close()
        self.assertFalse(client.connected())


if __name__ == "__main__":
    unittest.main()
