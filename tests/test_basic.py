import unittest

from cyber_control import device, i18n, permissions
from cyber_control.mock import initial_state


class Basic(unittest.TestCase):
    def test_translations_complete(self):
        self.assertEqual(set(i18n.STRINGS["en"]), set(i18n.STRINGS["ar"]))

    def test_no_chinese_in_core(self):
        import re, pathlib
        for f in pathlib.Path("cyber_control").glob("*.py"):
            text = f.read_text(encoding="utf8")
            if f.name == "device.py":
                text = text.replace("英菲克", "")
            self.assertIsNone(re.search(r"[\u4e00-\u9fff]", text), f.name)

    def test_cyber_model_name(self):
        self.assertEqual(device.model_name(0x00710139), "Cyber")

    def test_report_round_trip(self):
        led = device.Led(5, 1, 3, 2, 0)
        report = bytes(2) + bytes(6) + bytes(24)
        req = bytearray(device.led_request(led)).ljust(32, b"\0")
        self.assertEqual(device.led_from_report(bytes(req)).mode, 5)
        adv = device.AdvanceSetting(2, 1, 2, 1, 1, move_wake_up=True)
        self.assertEqual(device.advance_from_report(bytes(bytearray(device.advance_request(adv)).ljust(32, b"\0"))), adv)

    def test_dpi_table_type1(self):
        report = bytes([0, 0]) + (800).to_bytes(2, "little") + b"\x05" + bytes(27)
        self.assertEqual(device.decode_dpi_table(1, report), {5: 800})

    def test_state_slots(self):
        self.assertEqual(list(initial_state().slots.values()), [800, 1600, 2400, 3200, 4800, 12800])

    def test_rules(self):
        self.assertIn('ATTRS{idVendor}=="32c2"', permissions.RULE_SAFE)
        self.assertIn('MODE="0660"', permissions.RULE_SAFE)

    def test_no_firmware_module(self):
        import importlib.util
        self.assertIsNone(importlib.util.find_spec("cyber_control.firmware"))


if __name__ == "__main__":
    unittest.main()
