import unittest

from somfy_ble import cbor as C
from somfy_ble import protocol as P


class PayloadTests(unittest.TestCase):
    def test_pin_is_3_byte_le(self):
        self.assertEqual(P.pin_payload("123456"), bytes([0x40, 0xE2, 0x01]))
        with self.assertRaises(ValueError):
            P.pin_payload("12a4")
        with self.assertRaises(ValueError):
            P.pin_payload(str(1 << 24))

    def test_moves(self):
        self.assertEqual(P.move_payload(100), b"\x64\x00")
        self.assertEqual(P.move_payload(0), b"\x01\x00")      # clamped to 1
        self.assertEqual(P.move_payload(9999), b"\xf4\x01")   # clamped to 500
        # tilt-up 50 = secondary dimension, app-default release 0, nominal speed
        self.assertEqual(P.move_dimension_payload(50, 1), bytes([0x32, 0x00, 0x00, 0x01, 0x02]))

    def test_goto_orient(self):
        self.assertEqual(P.goto_payload(32767), b"\xff\x7f")
        self.assertEqual(P.goto_payload(-5), b"\x00\x00")
        self.assertEqual(P.orient_payload(100), b"\xff\x7f")
        self.assertEqual(P.orient_payload(50), (16383).to_bytes(2, "little"))

    def test_range_limit_dir(self):
        self.assertEqual(P.RANGE_MODES["start"], b"\x00\x00")
        self.assertEqual(P.RANGE_MODES["full"], b"\x00\x01")
        self.assertEqual(P.RANGE_MODES["half"], b"\x00\x02")
        self.assertEqual(P.LIMITS["up"], b"\x00")
        self.assertEqual(P.DIRECTIONS["cw"], b"\x01")

    def test_config_file_commands(self):
        motor = P.CONFIG_FILES["motor"]
        self.assertEqual(P.cfg_open(motor, write=False), bytes.fromhex("00C40000"))
        self.assertEqual(P.cfg_open(motor, write=True), bytes.fromhex("00C40001"))
        self.assertEqual(P.cfg_read(motor), bytes.fromhex("03C400"))
        self.assertEqual(P.cfg_close(motor), bytes.fromhex("04C400"))
        self.assertEqual(P.cfg_close(), b"\x04")
        self.assertEqual(P.cfg_write(b"\xa0"), b"\x02\xa0")
        self.assertTrue(P.file_status_ok(b"\x05\x00"))
        self.assertTrue(P.file_status_ok(b"\x05\x64"))
        self.assertFalse(P.file_status_ok(b"\x05\x01"))
        self.assertFalse(P.file_status_ok(b"\x05"))

    def test_uuids(self):
        self.assertEqual(P.UUID_AUTH, "0000000b-cad9-46c6-a2ea-2ca16d57b4a5")
        self.assertEqual(P.resolve_uuid("0000000B"), P.UUID_AUTH)
        self.assertEqual(P.resolve_uuid("2a00"), "00002a00-0000-1000-8000-00805f9b34fb")
        self.assertEqual(P.resolve_uuid(P.UUID_AUTH.upper()), P.UUID_AUTH)
        with self.assertRaises(ValueError):
            P.resolve_uuid("xyz")
        self.assertEqual(P.char_label(P.UUID_AUTH), ("AUTH", "★★★"))
        self.assertEqual(P.service_label("00001800-0000-1000-8000-00805f9b34fb"), "Generic Access")

    def test_parse_hex(self):
        self.assertEqual(P.parse_hex("32 00 02 01 02"), bytes([0x32, 0, 2, 1, 2]))
        self.assertEqual(P.parse_hex("0x01,0x0A"), b"\x01\x0a")
        self.assertEqual(P.parse_hex("C400"), b"\xc4\x00")
        for bad in ("", "1", "zz"):
            with self.assertRaises(ValueError):
                P.parse_hex(bad)


class AddressTests(unittest.TestCase):
    def test_normalize_mac(self):
        self.assertEqual(P.normalize_mac("4cc206aabbcc"), "4C:C2:06:AA:BB:CC")
        self.assertEqual(P.normalize_mac("4c-c2-06-aa-bb-cc"), "4C:C2:06:AA:BB:CC")
        self.assertIsNone(P.normalize_mac("C7A829A1-1EED-D3E3-A05A-0E24C282C538"))

    def test_eui64(self):
        eui_le = bytes.fromhex("4CC206FFFEAABBCC")[::-1]
        self.assertEqual(P.mac_from_eui64(eui_le), "4C:C2:06:AA:BB:CC")
        self.assertEqual(P.eui64_str(eui_le), "4CC206FF:FEAABBCC")
        self.assertEqual(P.mac_from_eui64_text("4CC206FFFEAABBCC"), "4C:C2:06:AA:BB:CC")
        self.assertIsNone(P.mac_from_eui64_text("4CC206"))

    def test_manufacturer_data_from_real_motors(self):
        # Captured from two Sonesse2 motors with macOS (CoreBluetooth hides the MAC).
        a = P.parse_somfy_manufacturer_data({1480: bytes.fromhex("009c2c7006c24c0100")})
        self.assertEqual(a.mac, "4C:C2:06:70:2C:9C")
        self.assertEqual(a.flags, b"\x01\x00")
        b = P.parse_somfy_manufacturer_data({0x05C8: bytes.fromhex("00a32c7006c24c0104")})
        self.assertEqual(b.mac, "4C:C2:06:70:2C:A3")
        self.assertIsNone(P.parse_somfy_manufacturer_data({76: b"\x10\x05"}))
        self.assertIsNone(P.parse_somfy_manufacturer_data({1480: b"\x00\x01"}))

    def test_looks_like_somfy(self):
        self.assertTrue(P.looks_like_somfy("Sonesse2", "x", {}, []))
        self.assertTrue(P.looks_like_somfy(None, "4C:C2:06:00:00:01", {}, []))
        self.assertTrue(P.looks_like_somfy(None, "x", {1480: b""}, []))
        self.assertFalse(P.looks_like_somfy("Desk 4296", "AA:BB:CC:DD:EE:FF", {76: b""}, []))


class CBORTests(unittest.TestCase):
    def test_config_set_payload_matches_firmware(self):
        # Firmware: A1 6B "Application" 81 68 "Venetian"
        p = C.config_set_payload("Application", "Venetian")
        self.assertEqual(p, bytes([0xA1, 0x6B]) + b"Application" + bytes([0x81, 0x68]) + b"Venetian")
        self.assertEqual(C.config_set_payload("ReversedDirection", True)[-2:], b"\x81\xf5")
        self.assertEqual(C.config_set_payload("LiftRange", 4635)[-4:], b"\x81\x19\x12\x1b")
        self.assertEqual(C.config_set_payload("X", 23)[-2:], b"\x81\x17")
        self.assertEqual(C.config_set_payload("X", 24)[-3:], b"\x81\x18\x18")

    def test_parse_cli_value(self):
        self.assertIs(C.parse_cli_value("true"), True)
        self.assertIs(C.parse_cli_value("false"), False)
        self.assertIsNone(C.parse_cli_value("null"))
        self.assertEqual(C.parse_cli_value("480"), 480)
        self.assertEqual(C.parse_cli_value("Venetian"), "Venetian")
        self.assertEqual(C.parse_cli_value("-5"), "-5")  # firmware treats as string too

    def test_roundtrip(self):
        v = {"a": [1, -2, "x", None, True, b"\x01"], "b": {"c": 3.5}, "big": 70000, "huge": 1 << 40}
        self.assertEqual(C.loads(C.dumps(v)), v)

    def test_indefinite_and_floats(self):
        # {_ "a": [_ 1, 2]}, half-float 1.5
        self.assertEqual(C.loads(bytes.fromhex("bf61619f0102ffff")), {"a": [1, 2]})
        self.assertEqual(C.loads(bytes.fromhex("f93e00")), 1.5)

    def sample_motor_file(self):
        return C.dumps({
            "Application": ["Roller", {"w": True, "e": ["Roller", "Venetian", "Zebra", "Sheer"]}],
            "LiftRange": [4635, {"w": True, "l": 480, "h": 48000, "u": "pulse"}],
            "TiltRange": [None, {"w": True, "l": 120, "h": 480, "u": "pulse"}],
            "ReversedDirection": [False, {"w": True}],
            "IntermediatePositionsLift": [[[0, {}]] * 16, {"w": True}],
            "Motor": ["LT50", {"w": False}],
        })

    def test_format_config(self):
        lines, left = C.format_config(self.sample_motor_file())
        self.assertEqual(left, 0)
        self.assertEqual(lines, [
            'Application: "Roller" (writable)',
            "       enum: Roller, Venetian, Zebra, Sheer",
            "LiftRange: 4635 (writable, 480-48000 pulse)",
            "TiltRange: null (writable, 120-480 pulse)",
            "ReversedDirection: false (writable)",
            "IntermediatePositionsLift: [16 items] (writable)",
            'Motor: "LT50" (read-only)',
        ])

    def test_format_truncated(self):
        data = self.sample_motor_file()
        cut = data[:60]
        lines, left = C.format_config(cut)
        self.assertEqual(lines[0], 'Application: "Roller" (writable)')
        self.assertEqual(lines[-1], "(truncated)")
        self.assertGreater(left, 0)


if __name__ == "__main__":
    unittest.main()
