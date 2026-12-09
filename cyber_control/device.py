"""Linux hidraw access for INPHIC mice.

Derived from open-inphic-driver (MIT), https://github.com/BruceZhang1993/open-inphic-driver
The firmware upgrade code was removed on purpose.
"""

from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
import fcntl
import os
from pathlib import Path
import re
import select
import subprocess
import time

HID_SYSFS = Path("/sys/class/hidraw")
BLUETOOTH_SYSFS = Path("/sys/class/bluetooth")
HID_ID = "HID_ID=0003:000032C2:00000027"
VENDOR_COLLECTION = bytes.fromhex(
    "06 0f ff 09 01 a1 01 85 0e 09 02 15 00 26 ff 00 "
    "75 08 95 1f 81 02 09 02 15 00 26 ff 00 75 08 95 0f 91 02 c0"
)
CONNECTION_LABELS = {"2.4g": "2.4G", "usb": "USB (wired)", "bluetooth": "Bluetooth"}
BLUETOOTH_READ_ONLY = "Bluetooth mouse connected. Switch to 2.4G or USB wired mode to change settings."
# Microsoft mouse base identifier; the low 24 bits carry the vendor's model FWID.
MOUSE_BASE_FWID = 0x00400000
EMPTY_DPI = 0xFF

# models accepted by the Windows driver, keyed by the FWID reported by 0x61/0x2d
MODELS: dict[int, str] = {
    0x00710102: "A1",
    0x00710107: "A9",
    0x00710252: "A9 Gen 2",
    0x00710469: "A11 V2",
    0x00710170: "DR01",
    0x00710116: "DR5",
    0x00710171: "DR6",
    0x00710354: "DR6 PRO",
    0x00710185: "DR8",
    0x00710223: "F8",
    0x00710101: "F9",
    0x00710343: "F9 J-20 Edition",
    0x00710305: "IN6 V3",
    0x00710407: "IN6 V4",
    0x00710289: "IN6 PRO",
    0x00710288: "IN7",
    0x00710372: "IN7 PRO",
    0x00710004: "IN10",
    0x00710100: "INX SE",
    0x00710207: "M1",
    0x00710208: "M1",
    0x00710183: "M1 Gen 2",
    0x00710184: "M1 PRO",
    0x00710433: "M1 PRO V3",
    0x00710413: "M1 PRO V4",
    0x00710414: "M1 PRO V4",
    0x00710221: "M2",
    0x00710182: "M8",
    0x00710222: "M9",
    0x00710189: "X2",
    0x00710106: "X9",
    0x00710390: "YUN Yun",
    0x00710036: "Yuanchuang Jifeng",
    0x00710068: "Yuanchuang Xingsui",
    0x00710139: "Cyber",
    0x00710150: "Yuanchuang Kelu",
    0x00710462: "Yuanchuang Kelu V3",
}
# receiver model FWIDs seen from 0x21
RECEIVERS: dict[int, str] = {
    0x01660003: "BYKC 6239 Dongle",
    0x01660004: "BYKC 6219 Dongle",
}

RATES = (125, 250, 500, 1000)
RATE_COLORS = ("green", "blue", "yellow", "red")

LED_EFFECTS: dict[int, str] = {
    0: "Idle",
    1: "Off",
    2: "Blink",
    3: "Breathing",
    4: "Neon",
    5: "Steady",
    6: "Rainbow flow",
    7: "Rainbow chase",
    8: "Starry",
}
# effects listed by the vendor's X9 profile table
X9_EFFECTS = (1, 2, 3, 4, 5)
LED_DIRECTIONS = ("reverse", "forward")
# Windows maps b[10] brightness and speed onto a four-step slider
LED_STEPS = 4

# 0x60 b[12]/b[13] low three bits for the primary sleep, bits 4-6 for the deep sleep
WIRELESS_SLEEP_SECONDS = (10, 30, 60, 120, 180, 300, 600)
WIRELESS_DEEP_SLEEP_MINUTES = (5, 10, 15, 20, 30, 40, 60)
LIFT_LABELS = ("1 MM", "2 MM", "3 MM", "4 MM")

# 0x60 b[14]/b[15] flags
ADVANCE_FLAGS = (
    ("ultra_low_delay", 0x10, "Ultra low latency"),
    ("ultra_low_power", 0x20, "Ultra low power"),
    ("ripple_control", 0x40, "Ripple control"),
    ("move_wake_up", 0x80, "Wake on move"),
)

class DeviceError(Exception):
    """A user-visible device, protocol, or verification failure."""


class DeviceBusy(DeviceError):
    """Another local process owns the receiver for a transaction."""


DIRECT_MOUSE_HID_ID = "HID_ID=0003:000032C2:00000024"
DIRECT_MOUSE_REPORT_ID = bytes.fromhex("85 0e")


class DeviceNotFound(DeviceError):
    """No supported mouse is connected."""


class PermissionDenied(DeviceError):
    """The mouse is there but this user may not open it."""

    def __init__(self, node):
        super().__init__(f"Found the mouse at {node}, but this user has no access to it.")
        self.node = node


def _valid_node(node: Path) -> bool:
    return (
        node.parent == Path("/dev")
        and re.fullmatch(r"hidraw\d+", node.name) is not None
        and node.exists()
    )


def _uevent(node: Path) -> list[str]:
    try:
        return (HID_SYSFS / node.name / "device" / "uevent").read_text().splitlines()
    except OSError:
        return []


def _report_descriptor(node: Path) -> bytes:
    try:
        return (HID_SYSFS / node.name / "device" / "report_descriptor").read_bytes()
    except OSError:
        return b""


def is_direct_mouse_node(node: Path) -> bool:
    node = Path(node)
    if not _valid_node(node) or DIRECT_MOUSE_HID_ID not in _uevent(node):
        return False
    descriptor = _report_descriptor(node)
    return (
        b"\x06\x0f\xff" in descriptor
        and b"\x09\x01" in descriptor
        and DIRECT_MOUSE_REPORT_ID in descriptor
    )


def direct_mouse_nodes() -> list[Path]:
    return [
        node for entry in sorted(HID_SYSFS.glob("hidraw*"))
        if is_direct_mouse_node(node := Path("/dev") / entry.name)
    ]


def hidraw_signature() -> tuple:
    """Cheap fingerprint of the connected hidraw devices, used to notice plug and unplug."""
    try:
        return tuple(sorted(
            (e.name, "\n".join(_uevent(Path("/dev") / e.name)))
            for e in HID_SYSFS.glob("hidraw*")
            if any("32C2" in line.upper() for line in _uevent(Path("/dev") / e.name))
        ))
    except OSError:
        return ()


@contextmanager
def open_device(node: Path):
    try:
        handle = open(node, "r+b", buffering=0)
    except PermissionError as error:
        raise PermissionDenied(node) from error
    except OSError as error:
        raise DeviceError(f"Cannot open {node}: {error}") from error
    with handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise DeviceBusy("Another program is using the mouse right now.") from error
        yield handle




@dataclass(frozen=True)
class PowerStatus:
    online: bool
    battery: int
    charging: bool


@dataclass(frozen=True)
class Led:
    mode: int
    direction: int
    brightness: int
    speed: int
    color: int

    @property
    def effect(self) -> str:
        return LED_EFFECTS.get(self.mode, f"Mode {self.mode}")


@dataclass(frozen=True)
class AdvanceSetting:
    wireless_sleep: int
    wireless_deep: int
    bluetooth_sleep: int
    bluetooth_deep: int
    lift: int
    ultra_low_delay: bool = False
    ultra_low_power: bool = False
    ripple_control: bool = False
    move_wake_up: bool = False
    line_correct: bool = False


@dataclass(frozen=True)
class Settings:
    mode: int
    levels: tuple[int, ...]
    usb_rates: tuple[int, ...]
    wireless_rates: tuple[int, ...]
    led: Led = field(default_factory=lambda: Led(1, 0, 0, 0, 0))
    advance: AdvanceSetting = field(
        default_factory=lambda: AdvanceSetting(2, 1, 2, 1, 1)
    )


@dataclass(frozen=True)
class Pairing:
    device_id: int
    firmware_id: int
    version: int


@dataclass(frozen=True)
class DeviceState:
    receiver_firmware: int
    online: bool
    battery: int | None
    charging: bool | None
    firmware: int | None = None
    settings: Settings | None = None
    dpi_codes: bytes = b""
    dpi_table: dict[int, int] | None = None
    pairing: Pairing | None = None
    receiver_fwid: int = 0
    mouse_fwid: int = 0
    connection: str = "2.4g"
    node: Path | None = None
    device_name: str | None = None

    @property
    def slots(self) -> dict[int, int]:
        if self.dpi_table is None:
            return {}
        return {
            slot: self.dpi_table[code]
            for slot, code in enumerate(self.dpi_codes, 1)
            if code in self.dpi_table and code != EMPTY_DPI
        }

    @property
    def model(self) -> str | None:
        """Model name known once the mouse answered, otherwise from the receiver."""
        if self.mouse_fwid:
            return model_name(self.mouse_fwid)
        if self.pairing is not None and self.pairing.firmware_id:
            return model_name(self.pairing.firmware_id)
        return self.device_name


def model_name(fwid: int) -> str | None:
    return MODELS.get(fwid) or MODELS.get(fwid & ~MOUSE_BASE_FWID)


def firmware_version(fwid: int, version: int) -> str:
    """Vendor display form: V+FWID high/low+FirmwareVersion, all hex.

    The Windows settings drawer formats a FWID and firmware version as e.g.
    V0071.0106.EB02 for the X9 PRO.  Keeping the same form makes the values
    comparable with the vendor application.
    """
    return f"V{fwid >> 16:04X}.{fwid & 0xFFFF:04X}.{version:04X}"


def is_receiver_node(node: Path) -> bool:
    if node.parent != Path("/dev") or not re.fullmatch(r"hidraw\d+", node.name):
        return False
    device = HID_SYSFS / node.name / "device"
    try:
        return (
            HID_ID in (device / "uevent").read_text().splitlines()
            and (device.resolve(strict=True).parent / "bInterfaceNumber").read_text().strip() == "02"
            and (device / "report_descriptor").read_bytes().endswith(VENDOR_COLLECTION)
        )
    except FileNotFoundError:
        return False


def receiver_nodes() -> list[Path]:
    return [
        node for entry in sorted(HID_SYSFS.glob("hidraw*"))
        if is_receiver_node(node := Path("/dev") / entry.name)
    ]


def bluetooth_mouse_name(node: Path, *, explicit: bool = False) -> str | None:
    if node.parent != Path("/dev") or not re.fullmatch(r"hidraw\d+", node.name):
        return None
    device = HID_SYSFS / node.name / "device"
    try:
        properties = dict(line.split("=", 1) for line in (device / "uevent").read_text().splitlines()
                          if "=" in line)
        hid_id = properties.get("HID_ID", "")
        name = properties.get("HID_NAME", "").strip()
        if not hid_id.startswith("0005:"):
            return None
        recognized = hid_id.startswith("0005:000032C2:") or name.casefold() == "inphicmouse" or re.search(
            r"(?:^|[^a-z0-9])inphic(?:$|[^a-z0-9])|^x9[ -]*pro\b", name, re.IGNORECASE
        )
        if not (explicit or recognized):
            return None
        descriptor = (device / "report_descriptor").read_bytes()
    except OSError:
        return None
    if bytes.fromhex("05 01 09 02 a1 01") in descriptor or any(device.glob("input/input*/mouse*")):
        return name or "Bluetooth mouse"
    return None


@contextmanager
def open_mouse(node: Path | None = None, connection: str = "auto"):
    bluetooth_name = None
    if node is None:
        usb_nodes = direct_mouse_nodes() if connection in ("auto", "usb") else []
        bluetooth_nodes = {}
        if not usb_nodes and connection in ("auto", "bluetooth"):
            for entry in sorted(HID_SYSFS.glob("hidraw*")):
                candidate = Path("/dev") / entry.name
                if name := bluetooth_mouse_name(candidate):
                    bluetooth_nodes[candidate] = name
        if usb_nodes:
            nodes, connection = usb_nodes, "usb"
        elif bluetooth_nodes:
            nodes, connection = list(bluetooth_nodes), "bluetooth"
        elif connection in ("auto", "2.4g"):
            nodes, connection = receiver_nodes(), "2.4g"
        else:
            nodes = []
        if not nodes:
            label = CONNECTION_LABELS[connection]
            raise DeviceNotFound(f"No {label} device found.")
        if len(nodes) != 1:
            raise DeviceError(f"Found several {CONNECTION_LABELS[connection]} devices.")
        node = nodes[0]
        bluetooth_name = bluetooth_nodes.get(node)
    elif connection == "auto":
        if is_receiver_node(node):
            connection = "2.4g"
        elif is_direct_mouse_node(node):
            connection = "usb"
        else:
            connection = "bluetooth"

    if connection == "bluetooth":
        name = bluetooth_name or bluetooth_mouse_name(node, explicit=True)
        if not name:
            raise DeviceError(f"{node} is not a Bluetooth mouse interface.")
        yield BluetoothMouse(node, name)
        return
    validate, mouse_class = (
        (is_direct_mouse_node, DirectMouse) if connection == "usb" else (is_receiver_node, Mouse)
    )
    if not validate(node):
        raise DeviceError(f"{node} is not a {CONNECTION_LABELS[connection]} configuration interface.")
    with open_device(node) as handle:
        yield mouse_class(handle, node)


def decode_dpi_table(kind: int, report: bytes) -> dict[int, int]:
    if kind == 1:
        values = {}
        for start in range(2, 32, 3):
            value = int.from_bytes(report[start:start + 2], "little")
            if value == 0:
                break
            values[report[start + 2]] = value
        return values
    if kind == 2:
        step = int.from_bytes(report[2:4], "little")
        count = int.from_bytes(report[4:6], "little")
        start = int.from_bytes(report[6:8], "little")
        code, code_step = report[8:10]
        if not 0 < count <= 256 or not step or not code_step:
            raise DeviceError("DPI table parameters are out of range.")
        table = {(code + code_step * i) & 0xFF: start + step * i for i in range(count)}
        if len(table) != count:
            raise DeviceError("DPI table has duplicate codes.")
        return table
    raise DeviceError(f"Unsupported DPI table type {kind}.")


def settings_from_report(report: bytes) -> Settings:
    modes = report[4:8]
    return Settings(
        report[2] & 3,
        tuple(value & 7 for value in modes),
        tuple(value >> 6 for value in modes),
        tuple((value >> 4) & 3 for value in modes),
        led_from_report(report),
        advance_from_report(report),
    )


def led_from_report(report: bytes) -> Led:
    return Led(
        report[8] & 0x1F,
        (report[8] >> 5) & 1,
        report[10] & 7,
        (report[10] >> 4) & 7,
        report[11] & 7,
    )


def advance_from_report(report: bytes) -> AdvanceSetting:
    flags = report[14]
    return AdvanceSetting(
        report[12] & 7,
        (report[12] >> 4) & 7,
        report[13] & 7,
        (report[13] >> 4) & 7,
        flags & 3,
        *(bool(flags & mask) for _, mask, _ in ADVANCE_FLAGS),
        bool(report[15] & 1),
    )


def pairing_from_report(report: bytes) -> Pairing:
    high = int.from_bytes(report[8:10], "little")
    low = int.from_bytes(report[10:12], "little")
    return Pairing(
        int.from_bytes(report[2:6], "little"),
        (high << 16) | low,
        int.from_bytes(report[12:14], "big"),
    )


def led_request(led: Led) -> bytes:
    report = bytearray(16)
    report[0] = 0x0E
    report[1] = 0x60
    # The receiver always reports 0x40 back for this nibble, so set it unconditionally.
    report[8] = (led.mode & 0x1F) | ((led.direction & 1) << 5) | 0xC0
    report[10] = 0x88 | (led.brightness & 7) | ((led.speed & 7) << 4)
    report[11] = 0x08 | (led.color & 7)
    return bytes(report)


def advance_request(advance: AdvanceSetting) -> bytes:
    report = bytearray(16)
    report[0] = 0x0E
    report[1] = 0x60
    report[2] = 0x40
    report[12] = (advance.wireless_sleep & 7) | ((advance.wireless_deep & 7) << 4)
    report[13] = (advance.bluetooth_sleep & 7) | ((advance.bluetooth_deep & 7) << 4)
    report[14] = advance.lift & 3
    for name, mask, _ in ADVANCE_FLAGS:
        if getattr(advance, name):
            report[14] |= mask
    if advance.line_correct:
        report[15] |= 1
    return bytes(report)


def levels_request(levels: tuple[int, ...]) -> bytes:
    return (bytes((0x0E, 0x60, 0x00, 0x0F)) + bytes(level & 7 for level in levels)).ljust(16, b"\0")


def rates_request(settings: Settings) -> bytes:
    packed = bytes(
        ((usb & 3) << 6) | ((wireless & 3) << 4)
        for usb, wireless in zip(settings.usb_rates, settings.wireless_rates)
    )
    return (bytes((0x0E, 0x60, 0x00, 0xF0)) + packed).ljust(16, b"\0")


def codes_request(codes: bytes) -> bytes:
    return (bytes((0x0E, 0x62, 0x80)) + bytes(codes)).ljust(16, b"\0")


def mode_request(mode: int) -> bytes:
    return bytes((0x0E, 0x60, 0x20 | (mode & 3), 0x00)).ljust(16, b"\0")


class Mouse:
    connection = "2.4g"
    write_size = 16
    opcodes: dict[int, int] = {}

    def __init__(self, handle, node: Path | None = None):
        self.handle = handle
        self.node = node

    def _drain(self) -> None:
        """Discard reports left over by an earlier transaction.

        A write acknowledgement and a state read both start with 0e 60 and carry no
        sequence number, so a stale acknowledgement would otherwise be mistaken for
        the response to the next request.
        """
        while select.select([self.handle], [], [], 0)[0]:
            if not os.read(self.handle.fileno(), 64):
                return

    def _query(self, opcode: int, payload: bytes = b"", attempts: int = 3) -> bytes:
        report = (bytes((0x0E, self.opcodes.get(opcode, opcode))) + payload).ljust(self.write_size, b"\0")
        timeout = 0.1 if opcode < 0x60 else 0.3
        for _ in range(attempts):
            self._drain()
            if self.handle.write(report) != self.write_size:
                raise DeviceError("HID report write was incomplete.")
            deadline = time.monotonic() + timeout
            while (remaining := deadline - time.monotonic()) > 0:
                if not select.select([self.handle], [], [], remaining)[0]:
                    break
                response = os.read(self.handle.fileno(), 32)
                if not response:
                    raise DeviceError("Device disconnected.")
                if len(response) == 32 and response[:2] == report[:2]:
                    return response
        raise DeviceError(f"Command 0x{opcode:02x} timed out. Make sure the mouse is awake.")

    def _send(self, report: bytes) -> None:
        """Write a request and consume its acknowledgement."""
        self._query(report[1], report[2:], attempts=1)

    def _settings(self) -> Settings:
        return settings_from_report(self._query(0x60))

    def _field(self, name: str):
        """Read one settings field for verification.

        Fields the request did not touch are left out of the comparison: the
        receiver applies a burst of writes with visible lag, so unrelated fields
        can still read back the previous value right after a write.
        """
        return getattr(self._settings(), name)

    def power_status(self) -> PowerStatus:
        status = self._query(0x20)
        return PowerStatus(bool(status[9] & 0x80), status[8] & 0x7F, bool(status[8] & 0x80))

    def pairing(self) -> Pairing:
        return pairing_from_report(self._query(0x2D))

    def keyboard_pairing(self) -> Pairing:
        return pairing_from_report(self._query(0x2E))

    def firmware_state(self, power: PowerStatus | None = None) -> DeviceState:
        receiver = self._query(0x21)
        power = power if power is not None else self.power_status()
        state = DeviceState(
            int.from_bytes(receiver[18:20], "big"),
            power.online,
            power.battery,
            power.charging,
            pairing=self.pairing(),
            receiver_fwid=int.from_bytes(receiver[14:18], "big"),
            node=self.node,
        )
        if not power.online:
            return state

        identity = self._query(0x61)
        return replace(state, firmware=int.from_bytes(identity[18:20], "big"),
                       mouse_fwid=int.from_bytes(identity[14:18], "big"))

    def state(self, power: PowerStatus | None = None) -> DeviceState:
        state = self.firmware_state(power)
        if not state.online:
            return state
        if model_name(state.mouse_fwid) is None:
            raise DeviceError(f"Mouse FWID 0x{state.mouse_fwid:08x} is not in the supported model list.")
        settings = self._settings()
        dpi = self._query(0x62)
        kind = dpi[11]
        if kind not in (1, 2):
            raise DeviceError(f"Unsupported DPI table type {kind}.")
        table = decode_dpi_table(kind, self._query(0x63))
        return replace(
            state,
            settings=settings,
            dpi_codes=dpi[3:11],
            dpi_table=table,
        )

    @staticmethod
    def _online_settings(state: DeviceState) -> Settings:
        if state.settings is None:
            raise DeviceError("Mouse is offline. Move or click it to wake it.")
        return state.settings

    def _verify(self, matches: Callable[[], bool]) -> None:
        for _ in range(3):
            if matches():
                return
        raise DeviceError("The value read back does not match the requested setting.")

    def _change(self, apply, restore, matches, original_matches, attempts: int = 3) -> None:
        """Apply a write, confirm it by read back, and roll back if it never lands.

        The receiver occasionally drops a write frame without acknowledging it and
        without changing state, so a single attempt is not enough. Windows retries
        each command up to three times for the same reason. A retry re-sends the
        whole write, which is safe because every write here is idempotent.
        """
        error: Exception | None = None
        for _ in range(attempts):
            try:
                apply()
                self._verify(matches)
                return
            except (DeviceError, OSError, KeyboardInterrupt) as failure:
                error = failure
                if isinstance(failure, KeyboardInterrupt):
                    break
        assert error is not None
        try:
            # An acknowledgement can be lost after the device applied a write.
            # Restore once, and confirm the original state even if that acknowledgement is lost.
            try:
                restore()
            except (DeviceError, OSError):
                pass
            self._verify(original_matches)
        except (DeviceError, OSError) as recovery_error:
            raise DeviceError(
                f"Write failed ({error}) and the old value could not be confirmed ({recovery_error})."
            ) from error
        if isinstance(error, KeyboardInterrupt):
            raise error
        raise DeviceError(f"Write failed, the old value was confirmed ({error}).") from error

    def _write_levels(self, levels: tuple[int, ...]) -> None:
        self._send(levels_request(levels))

    def _write_rates(self, settings: Settings) -> None:
        self._send(rates_request(settings))

    def _write_codes(self, codes: bytes) -> None:
        self._send(codes_request(codes))

    def _write_led(self, led: Led) -> None:
        self._send(led_request(led))

    def _write_advance(self, advance: AdvanceSetting) -> None:
        self._send(advance_request(advance))

    def _write_dpi_codes(self, codes: bytes, levels: tuple[int, ...]) -> None:
        self._write_codes(codes)
        self._write_levels(levels)

    def set_mode(self, mode: int) -> None:
        if not 0 <= mode <= 3:
            raise DeviceError("Profile must be 1 to 4.")
        current = self._online_settings(self.state())
        if current.mode == mode:
            return
        target = replace(current, mode=mode)
        self._change(
            lambda: self._send(mode_request(mode)),
            lambda: self._send(mode_request(current.mode)),
            lambda: self._field("mode") == target.mode,
            lambda: self._field("mode") == current.mode,
        )

    def set_slot(self, slot: int, mode: int | None = None) -> None:
        state = self.state()
        original = self._online_settings(state)
        mode = original.mode if mode is None else mode
        if slot not in state.slots:
            raise DeviceError(f"DPI step {slot} is not enabled.")
        if original.levels[mode] == slot - 1:
            return
        levels = list(original.levels)
        levels[mode] = slot - 1
        target = replace(original, levels=tuple(levels))
        self._change(
            lambda: self._write_levels(target.levels),
            lambda: self._write_levels(original.levels),
            lambda: self._field("levels") == target.levels,
            lambda: self._field("levels") == original.levels,
        )

    def set_dpi(self, dpi: int, slot: int | None = None) -> None:
        state = self.state()
        original = self._online_settings(state)
        slot = original.levels[original.mode] + 1 if slot is None else slot
        if not 1 <= slot <= len(state.dpi_codes):
            raise DeviceError(f"DPI step must be 1 to {len(state.dpi_codes)}.")
        table = state.dpi_table or {}
        code = next((code for code, value in table.items() if value == dpi and code != EMPTY_DPI), None)
        if code is None:
            raise DeviceError(f"This mouse does not support {dpi} DPI.")
        if state.dpi_codes[slot - 1] == code:
            return
        codes = bytearray(state.dpi_codes)
        codes[slot - 1] = code
        target = bytes(codes)

        def matches(expected_codes: bytes) -> bool:
            return self._query(0x62)[3:11] == expected_codes

        self._change(
            lambda: self._write_dpi_codes(target, original.levels),
            lambda: self._write_dpi_codes(state.dpi_codes, original.levels),
            lambda: matches(target),
            lambda: matches(state.dpi_codes),
        )

    def disable_slot(self, slot: int) -> None:
        state = self.state()
        original = self._online_settings(state)
        if not 1 <= slot <= len(state.dpi_codes):
            raise DeviceError(f"DPI step must be 1 to {len(state.dpi_codes)}.")
        if state.dpi_codes[slot - 1] == EMPTY_DPI:
            return
        codes = bytearray(state.dpi_codes)
        codes[slot - 1] = EMPTY_DPI
        target = bytes(codes)

        def matches(expected_codes: bytes) -> bool:
            return self._query(0x62)[3:11] == expected_codes

        self._change(
            lambda: self._write_codes(target),
            lambda: self._write_codes(state.dpi_codes),
            lambda: matches(target),
            lambda: matches(state.dpi_codes),
        )

    def _set_rate(self, hz: int, wireless: bool, mode: int | None) -> None:
        if hz not in RATES:
            raise DeviceError("Polling rate must be 125, 250, 500 or 1000 Hz.")
        original = self._online_settings(self.state())
        mode = original.mode if mode is None else mode
        rates = list(original.wireless_rates if wireless else original.usb_rates)
        if rates[mode] == RATES.index(hz):
            return
        rates[mode] = RATES.index(hz)
        target = (
            replace(original, wireless_rates=tuple(rates))
            if wireless
            else replace(original, usb_rates=tuple(rates))
        )
        field = "wireless_rates" if wireless else "usb_rates"
        self._change(
            lambda: self._write_rates(target),
            lambda: self._write_rates(original),
            lambda: self._field(field) == getattr(target, field),
            lambda: self._field(field) == getattr(original, field),
        )

    def set_rate(self, hz: int, mode: int | None = None) -> None:
        self._set_rate(hz, True, mode)

    def set_usb_rate(self, hz: int, mode: int | None = None) -> None:
        self._set_rate(hz, False, mode)

    def set_led(self, mode: int | None = None, brightness: int | None = None,
                speed: int | None = None, direction: int | None = None) -> None:
        original = self._online_settings(self.state())
        changes = {
            name: value
            for name, value in (
                ("mode", mode), ("brightness", brightness),
                ("speed", speed), ("direction", direction),
            )
            if value is not None
        }
        if "mode" in changes and not 0 <= changes["mode"] <= 31:
            raise DeviceError("Effect number must be 0 to 31.")
        if "brightness" in changes and not 0 <= changes["brightness"] <= 7:
            raise DeviceError("Brightness must be 0 to 7.")
        if "speed" in changes and not 0 <= changes["speed"] <= 7:
            raise DeviceError("Speed must be 0 to 7.")
        if "direction" in changes and changes["direction"] not in (0, 1):
            raise DeviceError("Direction must be 0 or 1.")
        target = replace(original.led, **changes)
        if target == original.led:
            return
        self._change(
            lambda: self._write_led(target),
            lambda: self._write_led(original.led),
            lambda: self._field("led") == target,
            lambda: self._field("led") == original.led,
        )

    def set_advance(self, **changes) -> None:
        original = self._online_settings(self.state())
        known = {
            "wireless_sleep", "wireless_deep", "bluetooth_sleep", "bluetooth_deep",
            "lift", "line_correct",
            *(name for name, _, _ in ADVANCE_FLAGS),
        }
        unknown = set(changes) - known
        if unknown:
            raise DeviceError(f"Unknown advanced setting: {', '.join(sorted(unknown))}.")
        for key in ("wireless_sleep", "wireless_deep", "bluetooth_sleep", "bluetooth_deep"):
            if key in changes and not 0 <= changes[key] <= 7:
                raise DeviceError("Sleep code must be 0 to 7.")
        if "lift" in changes and not 0 <= changes["lift"] <= 3:
            raise DeviceError("Lift-off height must be 0 to 3.")
        target = replace(original.advance, **changes)
        if target == original.advance:
            return
        self._change(
            lambda: self._write_advance(target),
            lambda: self._write_advance(original.advance),
            lambda: self._field("advance") == target,
            lambda: self._field("advance") == original.advance,
        )


class DirectMouse(Mouse):
    connection = "usb"
    write_size = 32
    opcodes = {0x60: 0x20, 0x61: 0x21, 0x62: 0x22, 0x63: 0x23}

    def firmware_state(self, power: PowerStatus | None = None) -> DeviceState:
        identity = self._query(0x61)
        return DeviceState(
            0, True, None, None,
            firmware=int.from_bytes(identity[18:20], "big"),
            mouse_fwid=int.from_bytes(identity[14:18], "big"),
            connection=self.connection,
            node=self.node,
        )


class BluetoothMouse:
    connection = "bluetooth"

    def __init__(self, node: Path, name: str):
        self.node = node
        self.name = name

    def firmware_state(self) -> DeviceState:
        return self.state()

    def state(self, power: PowerStatus | None = None) -> DeviceState:
        battery = None
        device = HID_SYSFS / self.node.name / "device"
        for capacity in sorted(device.glob("power_supply/*/capacity")):
            try:
                value = int(capacity.read_text().strip())
            except (OSError, ValueError):
                continue
            if 0 <= value <= 100:
                battery = value
                break
        if battery is None:
            battery = bluez_battery(device)
        return DeviceState(0, True, battery, None, connection=self.connection,
                           node=self.node, device_name=self.name)


def bluez_battery(device: Path) -> int | None:
    try:
        properties = (device / "uevent").read_text()
    except OSError:
        return None
    address = re.search(r"^HID_UNIQ=((?:[0-9a-f]{2}:){5}[0-9a-f]{2})$",
                        properties, re.IGNORECASE | re.MULTILINE)
    if address is None:
        return None
    device_name = "dev_" + address[1].upper().replace(":", "_")
    for adapter in sorted(BLUETOOTH_SYSFS.glob("hci*")):
        if not re.fullmatch(r"hci\d+", adapter.name):
            continue
        try:
            result = subprocess.run(
                ["busctl", "--system", "get-property", "org.bluez",
                 f"/org/bluez/{adapter.name}/{device_name}", "org.bluez.Battery1", "Percentage"],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=1,
            )
        except (OSError, subprocess.TimeoutExpired):
            return None
        match = re.fullmatch(r"y (\d{1,3})", result.stdout.strip())
        if result.returncode == 0 and match and (value := int(match[1])) <= 100:
            return value
    return None
