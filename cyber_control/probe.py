"""Read-only lighting probe. Sends only read requests, never writes to the mouse.

Why: custom RGB is not part of the live lighting command (that only has an effect
number, direction, brightness, speed and a 3 bit colour index). According to the
upstream protocol notes, the RGB values live in the mouse's Flash config area
(0x1000, 256 bytes): DPI level colours at 0x14 + 8*i and the steady-on colour at
0x54 + 8*i, 3 bytes each. Writing that area is not verified on real hardware, so this
probe only READS it, to confirm the layout before any write feature is built.
"""

from .device import DeviceError, open_mouse

CONFIG_ADDR = 0x1000
CONFIG_SIZE = 256
CHUNK = 27


def read_flash(mouse, addr: int, length: int) -> bytes:
    """Flash read request `0e 52 lo hi len`. Reply echoes the first 5 bytes, data follows."""
    out = bytearray()
    while len(out) < length:
        a = addr + len(out)
        n = min(CHUNK, length - len(out))
        request = bytes((a & 0xFF, (a >> 8) & 0xFF, n))
        reply = mouse._query(0x52, request)
        if reply[2:5] != request:
            raise DeviceError(f"Flash read at 0x{a:04x} was not echoed correctly: {reply[:8].hex(' ')}")
        out += reply[5:5 + n]
    return bytes(out)


def config_checksum_ok(data: bytes) -> bool:
    x = 0x5A
    for b in data[:254]:
        x ^= b
    return data[254] == x and data[255] == 1


def parse_colors(data: bytes):
    dpi = [tuple(data[0x14 + 8 * i: 0x14 + 8 * i + 3]) for i in range(8)]
    steady = [tuple(data[0x54 + 8 * i: 0x54 + 8 * i + 3]) for i in range(8)]
    return dpi, steady


def run_probe(mouse, flash: bool) -> str:
    lines = []
    st = mouse.state()
    led = st.settings.led
    lines.append(f"Live lighting state: effect {led.mode} ({led.effect}), direction {led.direction}, "
                 f"brightness {led.brightness}, speed {led.speed}, colour index {led.color} (0-7 presets, not RGB)")
    raw = mouse._query(0x60)
    lines.append("Raw settings report: " + raw.hex(" "))
    if not flash:
        lines.append("Flash config not read. Run again with --flash to read it (read only).")
        return "\n".join(lines)
    data = read_flash(mouse, CONFIG_ADDR, CONFIG_SIZE)
    lines.append(f"Flash config area 0x{CONFIG_ADDR:04x}, {len(data)} bytes:")
    for off in range(0, len(data), 16):
        lines.append(f"  {off:02x}: " + data[off:off + 16].hex(" "))
    lines.append("Checksum layout (XOR 0x5a over first 254 bytes, last byte 1): "
                 + ("matches" if config_checksum_ok(data) else "DOES NOT match, do not trust the layout"))
    dpi, steady = parse_colors(data)
    lines.append("DPI level colours (RGB): " + ", ".join("#%02x%02x%02x" % c for c in dpi))
    lines.append("Steady-on colours (RGB): " + ", ".join("#%02x%02x%02x" % c for c in steady))
    return "\n".join(lines)


def probe_main(flash: bool) -> int:
    try:
        with open_mouse() as mouse:
            if getattr(mouse, "connection", "") == "bluetooth":
                print("Bluetooth mode cannot be read. Plug in the USB cable.")
                return 1
            print(run_probe(mouse, flash))
    except DeviceError as error:
        print(f"Probe failed: {error}")
        return 1
    return 0
