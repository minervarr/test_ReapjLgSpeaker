#!/usr/bin/env python3
"""Tests for xboom_capture.py — synthetic btsnoop, no Bluetooth needed."""
from __future__ import annotations

import contextlib
import io
import json
import os
import struct
import tempfile
import unittest

from xboom_capture import (
    DATALINK_H4,
    EPOCH_OFFSET_US,
    analyze,
    extract_events,
    read_btsnoop,
    scan_frames,
)
from xboom_proto import build

KEEPALIVE_REPLY = bytes.fromhex("4154000b0107f8")


def l2cap(cid: int, payload: bytes) -> bytes:
    return struct.pack("<HH", len(payload), cid) + payload


def acl(chunk: bytes, handle: int = 0x0040, boundary: int = 0x00) -> bytes:
    """HCI ACL packet with the given packet-boundary flag."""
    handle_flags = handle | (boundary << 12)
    return b"\x02" + struct.pack("<HH", handle_flags, len(chunk)) + chunk


def rfcomm(payload: bytes) -> bytes:
    """RFCOMM UIH frame on DLCI 1 (header only; the scanner ignores it)."""
    assert len(payload) < 128
    return bytes([0x05, 0xEF, (len(payload) << 1) | 1]) + payload


BASE_TS = 1_790_000_000.0   # 2026-09, inside the parser's plausibility window


class BtsnoopBuilder:
    def __init__(self, datalink: int = DATALINK_H4) -> None:
        self.datalink = datalink
        self.records: list[bytes] = []
        self.ts = BASE_TS

    def record(self, payload: bytes, direction: str = "tx",
               advance: float = 0.1) -> "BtsnoopBuilder":
        self.ts += advance
        flags = 0x01 if direction == "rx" else 0x00
        ts_us = EPOCH_OFFSET_US + int(round(self.ts * 1e6))
        self.records.append(
            struct.pack(">IIQI", len(payload), len(payload), ts_us, flags) + payload)
        return self

    def bytes(self) -> bytes:
        header = b"btsnoop\x00" + struct.pack(">II", 1, self.datalink)
        return header + b"".join(self.records)


def signalling(psm: int = 3, scid: int = 0x0041, dcid: int = 0x0042) -> list[bytes]:
    request = struct.pack("<BBHHH", 0x02, 0x01, 4, psm, scid)
    response = struct.pack("<BBHHHHH", 0x03, 0x01, 8, dcid, scid, 0, 0)
    return [l2cap(0x0001, request), l2cap(0x0001, response)]


class BtsnoopReadTests(unittest.TestCase):
    def test_header_and_timestamp(self) -> None:
        builder = BtsnoopBuilder().record(b"\x02\x00\x00\x00\x00")
        with tempfile.NamedTemporaryFile(delete=False) as handle:
            handle.write(builder.bytes())
            path = handle.name
        try:
            version, datalink, records = read_btsnoop(path)
        finally:
            os.unlink(path)
        self.assertEqual(version, 1)
        self.assertEqual(datalink, DATALINK_H4)
        self.assertEqual(len(records), 1)
        self.assertAlmostEqual(records[0].ts, builder.ts, places=5)
        self.assertEqual(records[0].direction, "tx")

    def test_rejects_non_btsnoop(self) -> None:
        with tempfile.NamedTemporaryFile(delete=False) as handle:
            handle.write(b"not a log")
            path = handle.name
        try:
            with self.assertRaises(ValueError):
                read_btsnoop(path)
        finally:
            os.unlink(path)


class FrameScanTests(unittest.TestCase):
    def test_bad_checksum_resyncs_to_next_frame(self) -> None:
        good = build(7, 0x02, b"\x1e\x0f")
        corrupt = bytes.fromhex("41540702021e0f00")  # last byte should be 0x0e
        frames = scan_frames(corrupt + good)
        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].raw, good)

    def test_false_magic_in_noise(self) -> None:
        good = build(7, 0x16)
        frames = scan_frames(b"\x00AT\xff\x01" + good)
        self.assertEqual([frame.raw for frame in frames], [good])

    def test_split_magic_and_incomplete_frame(self) -> None:
        good = build(7, 0x0A)
        self.assertEqual(scan_frames(good[:-1]), [])
        self.assertEqual([frame.raw for frame in scan_frames(good[:-1] + b"")], [])


class CaptureEndToEndTests(unittest.TestCase):
    def _capture(self, with_signalling: bool = True,
                 split: bool = True) -> bytes:
        volume = build(7, 0x02, b"\x1e\x0f")
        playback = build(7, 0x0A)
        builder = BtsnoopBuilder()
        if with_signalling:
            for pdu in signalling():
                builder.record(acl(pdu, boundary=0x00))
        if split:
            # One L2CAP PDU carrying both RFCOMM frames, split across two ACL
            # packets. The L2CAP header declares the full length, so the
            # reassembler must join the fragments before framing is parsed.
            stream = rfcomm(volume) + rfcomm(playback)
            full = l2cap(0x0042, stream)
            cut = len(full) - 2
            builder.record(acl(full[:cut], boundary=0x00))
            builder.record(acl(full[cut:], boundary=0x01))
        else:
            stream = rfcomm(volume) + rfcomm(playback)
            builder.record(acl(l2cap(0x0042, stream)))
        builder.record(acl(l2cap(0x0041, rfcomm(KEEPALIVE_REPLY))), direction="rx")
        return builder.bytes()

    def _write(self, data: bytes) -> str:
        handle = tempfile.NamedTemporaryFile(delete=False, suffix=".btsnoop")
        handle.write(data)
        handle.close()
        self.addCleanup(os.unlink, handle.name)
        return handle.name

    def test_recovers_frames_in_order_and_direction(self) -> None:
        _version, _datalink, records = read_btsnoop(self._write(self._capture()))
        events = extract_events(records)
        self.assertEqual([event.frame.raw for event in events],
                         [build(7, 0x02, b"\x1e\x0f"), build(7, 0x0A),
                          KEEPALIVE_REPLY])
        self.assertEqual([event.direction for event in events], ["tx", "tx", "rx"])

    def test_reassembly_without_signalling_falls_back_to_dynamic_cids(self) -> None:
        _version, _datalink, records = read_btsnoop(
            self._write(self._capture(with_signalling=False)))
        events = extract_events(records)
        self.assertEqual(len(events), 3)

    def test_json_output(self) -> None:
        path = self._write(self._capture())
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(analyze(path, True, None, None, True), 0)
        payload = json.loads(output.getvalue())
        self.assertEqual(payload["frames"], 3)
        self.assertEqual(payload["events"][0]["cmd"], 0x02)
        self.assertEqual(payload["events"][-1]["direction"], "rx")

    def test_text_output_and_filters(self) -> None:
        path = self._write(self._capture())
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(analyze(path, False, "tx", 0x02, True), 0)
        text = output.getvalue()
        self.assertIn("m=07 c=02", text)
        self.assertNotIn("m=07 c=0a", text.split("frames:")[0])
        self.assertIn("app -> spk", text)


class AndroidLayoutTests(unittest.TestCase):
    def test_24_byte_gd_header(self) -> None:
        payload = bytes.fromhex("040e0401030c00")
        ts_us = EPOCH_OFFSET_US + 1_790_000_000_000_000
        body = (b"btsnoop\x00" + struct.pack(">II", 1, 1002)
                + struct.pack(">IIIIQ", len(payload), len(payload), 3, 0, ts_us)
                + payload)
        with tempfile.NamedTemporaryFile(delete=False) as handle:
            handle.write(body)
            path = handle.name
        try:
            version, datalink, records = read_btsnoop(path)
        finally:
            os.unlink(path)
        self.assertEqual((version, datalink), (1, 1002))
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].direction, "rx")
        self.assertEqual(records[0].payload, payload)
        self.assertAlmostEqual(records[0].ts, 1_790_000_000.0, places=3)


class RealCaptureRegressionTests(unittest.TestCase):
    """Locks the parser against the first phone capture (24-byte GD records)."""

    PATH = "evidence/capture-ui-session-2026-10-24.btsnoop"

    def test_real_capture_decodes(self) -> None:
        import os
        if not os.path.exists(self.PATH):
            self.skipTest("real capture not present")
        _version, _datalink, records = read_btsnoop(self.PATH)
        events = extract_events(records)
        self.assertGreaterEqual(len(events), 80)
        raw = [event.frame.raw for event in events]
        self.assertIn(bytes.fromhex("4154000b0000"), raw)      # keepalive probe
        self.assertIn(bytes.fromhex("415400160000"), raw)      # query
        self.assertTrue(any(event.direction == "rx" for event in events))
        # The handshake is a burst; the capture itself spans the session.
        self.assertGreater(events[-1].ts - events[0].ts, 60.0)

    def test_ui_actions_capture(self) -> None:
        import os
        path = "evidence/capture-ui-actions-2026-10-24.btsnoop"
        if not os.path.exists(path):
            self.skipTest("action capture not present")
        _version, _datalink, records = read_btsnoop(path)
        events = extract_events(records)
        raws = {event.frame.raw for event in events}
        self.assertIn(bytes.fromhex("4154071f020002fc"), raws)   # preset 0x02
        self.assertIn(bytes.fromhex("4154071f02008876"), raws)   # preset 0x88
        self.assertIn(bytes.fromhex("4154071f0200916d"), raws)   # preset 0x91
        self.assertIn(bytes.fromhex("41540702021e0fd1"), raws)   # volume 15


if __name__ == "__main__":
    unittest.main()
