"""Command payloads for the controls the UI exposes.

The payload logic lives in the portable C++ core (xboom/commands.hpp) and is
reached through the C ABI (xb_cmd_*). This module only converts the fixed
records into Python values and keeps the enums the pages use for labels.

All device-major actions leave `fixed_major` as None. Settings/display/sleep
frames use the fixed 0x0D channel.
"""

from __future__ import annotations

import ctypes

from dataclasses import dataclass
from enum import IntEnum

from . import ffi

SETTINGS_MAJOR = 0x0D
LIGHTING_CMD = 0x49
EQ_BANDS_CMD = 0x1F
EQ_STATUS_CMD = 0x67
EQ_RESET_CMD = 0x6B


class LightingTheme(IntEnum):
    OFF = 0
    PARTY = 16
    FIREWORK = 17
    SPACE = 18
    WATER = 19
    FOREST = 20
    CITYGLOW = 21
    RHYTHM = 22
    MY_STYLE = 23
    JELLYBEAN = 26


class JellybeanColor(IntEnum):
    WATERMELON = 20
    VERY_BLUE = 21
    SOUR_LEMON = 22
    BUBBLEGUM = 23
    VERY_CHERRY = 24
    BLENDED = 25


class JellybeanSpeed(IntEnum):
    MODERATE = 0
    SLOW = 1
    FAST = 2


class LedDisplay(IntEnum):
    AUTO = 0
    OFF = 1
    ON = 2


class BtAutoPower(IntEnum):
    OFF = 0
    CHARGING = 1
    ALWAYS = 2


class EqPreset(IntEnum):
    STANDARD = 0x02
    SOUND_BOOST = 0x88
    CUSTOM = 0x91


@dataclass(frozen=True)
class Action:
    cmd: int
    payload: bytes
    fixed_major: int | None
    label: str


def _actions(function, *args) -> list[Action]:
    out = (ffi.Action * ffi.XB_MAX_ACTIONS)()
    count = ffi.c_size_t()
    error = ffi.Error()
    result = function(*args, out, len(out), ctypes.byref(count),
                      ctypes.byref(error))
    if result != ffi.XB_OK:
        raise ValueError(ffi.decode(error.message) or "invalid command value")
    actions = []
    for record in out[: count.value]:
        actions.append(Action(
            record.cmd,
            bytes(record.payload[: record.payload_len]),
            None if record.fixed_major < 0 else record.fixed_major,
            ffi.decode(record.label)))
    return actions


def lighting_theme(theme: int, beat: bool | None = None) -> list[Action]:
    """`0x49 [0, theme]`, optionally `0x49 [3, on]` for party/flicker."""
    flag = -1 if beat is None else (1 if beat else 0)
    return _actions(ffi.get_lib().xb_cmd_lighting_theme, theme, flag)


def lighting_refresh() -> list[Action]:
    """Read-only capability/state queries: 0x49 [2], [5], [], [7]."""
    return _actions(ffi.get_lib().xb_cmd_lighting_refresh)


def party_beat(enabled: bool) -> list[Action]:
    """`0x49 [3, on]`; the app sends this on touch-down/up."""
    return _actions(ffi.get_lib().xb_cmd_party_beat, 1 if enabled else 0)


def jellybean(color: int, speed: int = int(JellybeanSpeed.MODERATE),
              beat: bool = False) -> list[Action]:
    """Select theme 26, then `0x49 [7, speed, beat, colour]`."""
    return _actions(ffi.get_lib().xb_cmd_jellybean, color, speed,
                    1 if beat else 0)


def eq_preset(preset: int) -> list[Action]:
    """`0x1F [0, preset]`; PL7 values include 0x02, 0x88 and 0x91."""
    return _actions(ffi.get_lib().xb_cmd_eq_preset, preset)


def eq_status() -> list[Action]:
    """`0x67 [00]`; the reply is an unmapped 38-byte block."""
    return _actions(ffi.get_lib().xb_cmd_eq_status)


def eq_reset() -> list[Action]:
    """`0x6B [2]`; user-EQ reset. The UI asks for confirmation first."""
    return _actions(ffi.get_lib().xb_cmd_eq_reset)


def sleep_timer(minutes: int) -> list[Action]:
    """Fixed major 0x0D: `0x14 [1, minutes]` or `[0, 0]` to turn it off."""
    return _actions(ffi.get_lib().xb_cmd_sleep_timer, minutes)


def settings_toggle(cmd: int, enabled: bool) -> list[Action]:
    """Settings channel one-byte toggle, `[0|1]`."""
    return _actions(ffi.get_lib().xb_cmd_settings_toggle, cmd,
                    1 if enabled else 0)


def settings_enum(cmd: int, value: int) -> list[Action]:
    """Settings channel enum, `[value]`."""
    return _actions(ffi.get_lib().xb_cmd_settings_enum, cmd, value)


def settings_number(cmd: int, value: int) -> list[Action]:
    """Settings channel numeric byte, `[value]`."""
    return _actions(ffi.get_lib().xb_cmd_settings_number, cmd, value)


@dataclass(frozen=True)
class SettingDef:
    cmd: int
    name: str
    kind: str  # "toggle" | "enum" | "number"
    group: str
    description: str
    options: tuple[tuple[int, str], ...] = ()
    minimum: int = 0
    maximum: int = 1


_KINDS = ("toggle", "enum", "number")


def _load_settings() -> tuple[SettingDef, ...]:
    lib = ffi.get_lib()
    rows = []
    for index in range(lib.xb_setting_count()):
        record = ffi.SettingDef()
        if lib.xb_setting_get(index, ctypes.byref(record)) != ffi.XB_OK:
            continue
        options = tuple((record.options[i].value,
                         ffi.decode(record.options[i].label))
                        for i in range(record.option_count))
        rows.append(SettingDef(record.cmd, ffi.decode(record.name),
                               _KINDS[record.kind], ffi.decode(record.group),
                               ffi.decode(record.description), options,
                               record.minimum, record.maximum))
    return tuple(rows)


def __getattr__(name: str):
    # SETTINGS is read from the core on first use (the library may not be built
    # when the module is only imported).
    if name == "SETTINGS":
        value = _load_settings()
        globals()["SETTINGS"] = value
        return value
    raise AttributeError(name)
