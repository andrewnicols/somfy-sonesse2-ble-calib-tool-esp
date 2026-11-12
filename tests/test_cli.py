"""CLI command tests against a fake motor (no Bluetooth needed)."""

import asyncio
import contextlib
import io
import unittest

from somfy_ble import cli
from somfy_ble import protocol as P
from somfy_ble.ble import CharNotFound, NotConnected


class FakeMotor:
    def __init__(self, reads=None):
        self.connected = True
        self.entry = None
        self.writes = []
        self.reads = dict(reads or {})

    def has_char(self, uuid):
        return True

    async def write(self, uuid, data):
        if not self.connected:
            raise NotConnected()
        self.writes.append((uuid[:8], bytes(data).hex()))

    async def read(self, uuid):
        if uuid not in self.reads:
            raise CharNotFound(uuid)
        v = self.reads[uuid]
        return v() if callable(v) else v

    async def try_read(self, uuid):
        try:
            return await self.read(uuid)
        except CharNotFound:
            return None

    async def disconnect(self):
        self.connected = False


class CLITests(unittest.TestCase):
    def setUp(self):
        cli.CFG_READ_STEP_DELAY = 0
        cli.CFG_WRITE_STEP_DELAY = 0
        self.app = cli.App()
        self.motor = FakeMotor()
        self.app.motor = self.motor

    def run_cmd(self, line):
        """-> (ok, output)"""
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            try:
                asyncio.run(self.app.execute(line))
                ok = True
            except cli.CommandError as e:
                print(f"ERR {e}")
                ok = False
        return ok, buf.getvalue()

    def test_auth_and_moves(self):
        self.run_cmd("pin 123456")
        self.run_cmd("auth")
        self.run_cmd("identify")
        self.run_cmd("down 10")
        self.run_cmd("tilt-up")
        self.run_cmd("range full")
        self.run_cmd("limit down")
        self.run_cmd("dir ccw")
        self.run_cmd("write 00010008 32 00 02 01 02")
        self.assertEqual(self.motor.writes, [
            ("0000000b", "40e201"),
            ("00000001", "01"),
            ("00010008", "0a00"),
            ("00010009", "3200000102"),
            ("0001000b", "0001"),
            ("00010007", "01"),
            ("00010005", "00"),
            ("00010008", "3200020102"),
        ])

    def test_bad_args(self):
        for line in ("up abc", "range sideways", "limit left", "orient", "goto", "nonsense",
                     "config read nope", "write 0001", "pin 12x"):
            ok, out = self.run_cmd(line)
            self.assertFalse(ok, line)
        self.assertEqual(self.motor.writes, [])

    def test_danger_needs_immediate_confirmation(self):
        ok, _ = self.run_cmd("yes-reset")
        self.assertFalse(ok)
        self.run_cmd("factory-reset")
        self.run_cmd("status")           # anything in between cancels it
        ok, _ = self.run_cmd("yes-reset")
        self.assertFalse(ok)
        self.assertEqual(self.motor.writes, [])
        self.run_cmd("leave-network")
        ok, _ = self.run_cmd("yes-reset")  # wrong token
        self.assertFalse(ok)
        self.run_cmd("factory-reset")
        ok, _ = self.run_cmd("yes-reset")
        self.assertTrue(ok)
        self.run_cmd("delivery-mode")
        ok, _ = self.run_cmd("yes-delivery")
        self.assertTrue(ok)
        self.assertEqual(self.motor.writes, [("00010001", "01"), ("0000000a", "01")])

    def test_config_read_sequence(self):
        from somfy_ble import cbor as C
        data = C.dumps({"Application": ["Venetian", {"w": True}]})
        self.motor.reads[P.UUID_WRITEDATA] = data
        ok, out = self.run_cmd("config read motor")
        self.assertTrue(ok, out)
        self.assertEqual(self.motor.writes, [
            ("00040001", "00c40000"),
            ("00040001", "03c400"),
            ("00040001", "04c400"),
        ])
        self.assertIn('Application: "Venetian" (writable)', out)

    def test_config_read_empty_still_closes(self):
        self.motor.reads[P.UUID_WRITEDATA] = b""
        ok, out = self.run_cmd("config read radio")
        self.assertFalse(ok)
        self.assertEqual(self.motor.writes[-1], ("00040001", "04c300"))

    def test_config_write_sequence(self):
        self.motor.reads[P.UUID_FILESTATUS] = b"\x05\x00"
        ok, out = self.run_cmd("config set motor Application Venetian")
        self.assertTrue(ok)
        self.assertEqual(self.motor.writes, [])   # nothing until confirmed
        ok, out = self.run_cmd("yes-config-write")
        self.assertTrue(ok, out)
        payload = "a16b4170706c69636174696f6e8168" + b"Venetian".hex()
        self.assertEqual(self.motor.writes, [
            ("00040001", "00c40001"),
            ("00040001", "02" + payload),
            ("00040001", "04"),
        ])
        self.assertIn("Config written", out)

    def test_config_write_requires_immediate_confirm(self):
        self.run_cmd("config set motor Application Venetian")
        self.run_cmd("status")
        ok, _ = self.run_cmd("yes-config-write")
        self.assertFalse(ok)
        self.assertEqual(self.motor.writes, [])

    def test_target_forms(self):
        self.run_cmd("target 4cc206aabbcc")
        self.assertEqual(self.app.target, "4C:C2:06:AA:BB:CC")
        self.run_cmd("target 4CC206FFFEAABBCC")   # Zigbee EUI64 from zigbee2mqtt
        self.assertEqual(self.app.target, "4C:C2:06:AA:BB:CC")
        self.run_cmd("target C7A829A1-1EED-D3E3-A05A-0E24C282C538")
        self.assertEqual(self.app.target, "C7A829A1-1EED-D3E3-A05A-0E24C282C538")

    def test_info_derives_mac(self):
        self.motor.reads[P.UUID_ZB_EUI64] = bytes.fromhex("4CC206FFFEAABBCC")[::-1]
        self.motor.reads[P.UUID_ZB_CHANNEL] = b"\x0b"
        ok, out = self.run_cmd("info")
        self.assertTrue(ok, out)
        self.assertIn("4CC206FF:FEAABBCC", out)
        self.assertIn("4C:C2:06:AA:BB:CC (derived", out)
        self.assertIn("Channel:     11", out)


class ArgTests(unittest.TestCase):
    def test_split_commands(self):
        self.assertEqual(cli.split_commands(["config", "read", "motor"]), ["config read motor"])
        self.assertEqual(cli.split_commands(["info; config read motor"]), ["info", "config read motor"])
        self.assertEqual(cli.split_commands(["info", ";", "stop;"]), ["info", "stop"])
        self.assertEqual(cli.split_commands([]), [])

    def test_parse_args(self):
        a = cli.parse_args(["-t", "4cc206aabbcc", "-p", "1", "scan", "12"])
        self.assertEqual(a.commands, ["scan 12"])
        self.assertEqual(a.target, "4cc206aabbcc")


class AutoConnectTests(unittest.TestCase):
    def test_should_auto_connect(self):
        f = cli.should_auto_connect
        self.assertTrue(f([], interactive=True))
        self.assertTrue(f(["info"], interactive=False))
        self.assertTrue(f(["config read motor"], interactive=False))
        self.assertFalse(f(["scan"], interactive=False))
        self.assertFalse(f(["config list"], interactive=False))
        self.assertFalse(f(["connect", "info"], interactive=False))


if __name__ == "__main__":
    unittest.main()
