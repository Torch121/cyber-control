"""A fake mouse for screenshots and tests. Never touches real hardware."""

from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

from .device import (
    ADVANCE_FLAGS, EMPTY_DPI, AdvanceSetting, DeviceNotFound, DeviceState, Led,
    PermissionDenied, PowerStatus, Settings,
)

VALUES = [400, 800, 1200, 1600, 2000, 2400, 3200, 4000, 4800, 6400, 8000, 9600, 12800]
TABLE = {i + 1: v for i, v in enumerate(VALUES)}
CODE = {v: c for c, v in TABLE.items()}


def initial_state(connection="usb", online=True):
    codes = bytes([CODE[v] for v in (800, 1600, 2400, 3200, 4800, 12800)] + [EMPTY_DPI, EMPTY_DPI])
    settings = Settings(
        0, (2, 2, 0, 0), (3, 3, 3, 3), (3, 3, 3, 3),
        Led(5, 1, 3, 1, 0), AdvanceSetting(2, 1, 2, 1, 1),
    )
    return DeviceState(
        0, online, 87 if connection != "usb" else None, False if connection != "usb" else None,
        firmware=0xEC02 if online else None, settings=settings if online else None,
        dpi_codes=codes if online else b"", dpi_table=dict(TABLE) if online else None,
        mouse_fwid=0x00710139 if online else 0, connection=connection, node=Path("/dev/hidraw2"),
    )


class MockMouse:
    def __init__(self, store):
        self.store = store
        self.connection = store["state"].connection
        self.node = store["state"].node

    def state(self, power=None):
        return self.store["state"]

    def power_status(self):
        s = self.store["state"]
        return PowerStatus(s.online, s.battery or 0, bool(s.charging))

    def _set(self, **kw):
        self.store["state"] = replace(self.store["state"], **kw)

    def _settings(self, **kw):
        s = self.store["state"]
        self._set(settings=replace(s.settings, **kw))

    def set_mode(self, mode):
        self._settings(mode=mode)

    def set_slot(self, slot, mode=None):
        s = self.store["state"].settings
        if slot not in self.store["state"].slots:
            raise ValueError("slot disabled")
        levels = list(s.levels)
        levels[s.mode] = slot - 1
        self._settings(levels=tuple(levels))

    def set_dpi(self, dpi, slot=None):
        s = self.store["state"]
        codes = bytearray(s.dpi_codes)
        codes[slot - 1] = CODE[dpi]
        self._set(dpi_codes=bytes(codes))

    def disable_slot(self, slot):
        s = self.store["state"]
        codes = bytearray(s.dpi_codes)
        codes[slot - 1] = EMPTY_DPI
        self._set(dpi_codes=bytes(codes))

    def set_rate(self, hz, mode=None):
        s = self.store["state"].settings
        r = list(s.wireless_rates)
        r[s.mode] = (125, 250, 500, 1000).index(hz)
        self._settings(wireless_rates=tuple(r))

    def set_usb_rate(self, hz, mode=None):
        s = self.store["state"].settings
        r = list(s.usb_rates)
        r[s.mode] = (125, 250, 500, 1000).index(hz)
        self._settings(usb_rates=tuple(r))

    def set_led(self, mode=None, brightness=None, speed=None, direction=None):
        s = self.store["state"].settings
        ch = {k: v for k, v in dict(mode=mode, brightness=brightness, speed=speed, direction=direction).items()
              if v is not None}
        self._settings(led=replace(s.led, **ch))

    def set_advance(self, **changes):
        s = self.store["state"].settings
        self._settings(advance=replace(s.advance, **changes))


def make_opener(scenario: str):
    """Return an open_mouse replacement for a scenario name."""
    store = {"state": initial_state("2.4g" if scenario == "wireless" else "usb")}
    if scenario == "offline":
        store["state"] = initial_state("2.4g", online=False)
    if scenario == "bluetooth":
        store["state"] = replace(initial_state("bluetooth"), settings=None, dpi_codes=b"", dpi_table=None,
                                 mouse_fwid=0, firmware=None, device_name="INPHIC Mouse")

    @contextmanager
    def opener(node=None, connection="auto"):
        if scenario == "notfound":
            raise DeviceNotFound("No device found.")
        if scenario == "denied":
            raise PermissionDenied(Path("/dev/hidraw2"))
        if scenario == "bluetooth":
            class BT:
                connection = "bluetooth"
                def state(self_inner, power=None):
                    return store["state"]
            yield BT()
            return
        yield MockMouse(store)

    opener.store = store
    return opener
