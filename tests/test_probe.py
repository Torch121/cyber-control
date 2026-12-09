import unittest
from cyber_control import probe
from cyber_control.mock import initial_state

CFG = bytearray(256)
for i in range(8):
    CFG[0x14 + 8 * i:0x14 + 8 * i + 3] = bytes((i, 255 - i, 7))
    CFG[0x54 + 8 * i:0x54 + 8 * i + 3] = bytes((10 * i, 20, 30))
x = 0x5A
for b in CFG[:254]:
    x ^= b
CFG[254], CFG[255] = x, 1


class Fake:
    connection = "usb"
    sent = []

    def state(self):
        return initial_state()

    def _query(self, opcode, payload=b"", attempts=3):
        self.sent.append(opcode)
        if opcode == 0x60:
            return bytes(32)
        assert opcode == 0x52
        a = payload[0] | payload[1] << 8
        n = payload[2]
        return (bytes((0x0E, 0x52)) + payload + CFG[a - 0x1000:a - 0x1000 + n]).ljust(32, b"\0")


class Probe(unittest.TestCase):
    def test_read_only_and_parse(self):
        f = Fake()
        text = probe.run_probe(f, True)
        self.assertIn("matches", text)
        self.assertIn("#00ff07", text)
        self.assertEqual(set(f.sent), {0x60, 0x52})  # only read requests

    def test_no_flash_by_default(self):
        f = Fake(); f.sent = []
        probe.run_probe(f, False)
        self.assertNotIn(0x52, f.sent)


if __name__ == "__main__":
    unittest.main()
