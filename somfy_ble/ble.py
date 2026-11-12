"""BLE transport on top of bleak (CoreBluetooth / WinRT / BlueZ)."""

from __future__ import annotations

import asyncio
import sys
from dataclasses import dataclass
from typing import Callable, Optional

from bleak import BleakClient, BleakScanner
from bleak.backends.device import BLEDevice
from bleak.backends.scanner import AdvertisementData
from bleak.exc import BleakError

from . import protocol as P

IS_MACOS = sys.platform == "darwin"


class NotConnected(RuntimeError):
    pass


class CharNotFound(KeyError):
    pass


@dataclass
class ScanEntry:
    device: BLEDevice
    adv: AdvertisementData
    somfy: Optional[P.SomfyAdvert] = None
    is_somfy: bool = False

    @property
    def mac(self) -> Optional[str]:
        """Real BLE MAC: from Somfy manufacturer data, or the platform address
        when it is a MAC (Linux/Windows; macOS only exposes per-host UUIDs)."""
        if self.somfy:
            return self.somfy.mac
        return P.normalize_mac(self.device.address)

    @property
    def name(self) -> str:
        return self.adv.local_name or self.device.name or ""


class BluetoothUnavailable(RuntimeError):
    """Bluetooth is off, missing, or this app isn't allowed to use it."""


_macos_checked = False


def check_bluetooth_permission() -> None:
    """macOS: CoreBluetooth blocks silently until the user answers the
    permission prompt, and fails opaquely if it was denied. Explain first."""
    global _macos_checked
    if not IS_MACOS or _macos_checked:
        return
    try:
        import CoreBluetooth  # provided by pyobjc, a bleak dependency on macOS
        state = CoreBluetooth.CBManager.authorization()
    except Exception:
        return
    # 0 notDetermined, 1 restricted, 2 denied, 3 allowedAlways
    if state == 0:
        print("  [!] macOS will ask to allow Bluetooth for your terminal app -- click Allow.")
        print("      (Nothing happens until you answer the prompt.)")
    elif state in (1, 2):
        raise BluetoothUnavailable(
            "macOS denied Bluetooth access to this terminal app. Enable it in System Settings -> "
            "Privacy & Security -> Bluetooth (for Terminal / iTerm / VS Code ...), then restart the terminal.")
    else:
        _macos_checked = True


def _scanner_kwargs(adapter: Optional[str]) -> dict:
    if adapter and sys.platform.startswith("linux"):
        return {"bluez": {"adapter": adapter}}
    return {}


async def scan(timeout: float = 10.0, adapter: Optional[str] = None) -> list[ScanEntry]:
    check_bluetooth_permission()
    found = await BleakScanner.discover(timeout=timeout, return_adv=True, **_scanner_kwargs(adapter))
    out = []
    for dev, adv in found.values():
        mfr = adv.manufacturer_data or {}
        e = ScanEntry(
            device=dev,
            adv=adv,
            somfy=P.parse_somfy_manufacturer_data(mfr),
            is_somfy=P.looks_like_somfy(adv.local_name or dev.name, dev.address, mfr, adv.service_uuids or []),
        )
        out.append(e)
    out.sort(key=lambda e: (not e.is_somfy, -(e.adv.rssi or -999)))
    return out


def entry_matches(e: ScanEntry, target: str) -> bool:
    """Does a scan entry match a user-supplied target (MAC or platform address)?"""
    t = target.strip()
    mac = P.normalize_mac(t)
    if mac and e.mac == mac:
        return True
    return e.device.address.lower() == t.lower()


async def find_device(target: str, timeout: float = 30.0, adapter: Optional[str] = None) -> Optional[ScanEntry]:
    """Scan until a device matching `target` (MAC or platform address) shows up."""
    check_bluetooth_permission()
    hit: dict = {}

    def match(dev: BLEDevice, adv: AdvertisementData) -> bool:
        e = ScanEntry(dev, adv, P.parse_somfy_manufacturer_data(adv.manufacturer_data or {}))
        if entry_matches(e, target):
            hit["e"] = e
            return True
        return False

    dev = await BleakScanner.find_device_by_filter(match, timeout=timeout, **_scanner_kwargs(adapter))
    if dev is None:
        return None
    return hit.get("e")


class Motor:
    """One BLE connection to a Sonesse2 motor."""

    def __init__(self, on_disconnect: Optional[Callable[[], None]] = None):
        self.client: Optional[BleakClient] = None
        self.entry: Optional[ScanEntry] = None
        self._on_disconnect = on_disconnect
        self._closing = False

    @property
    def connected(self) -> bool:
        return self.client is not None and self.client.is_connected

    async def connect(self, entry: ScanEntry, timeout: float = 30.0) -> None:
        await self.disconnect()
        self._closing = False

        def _lost(_client: BleakClient) -> None:
            if not self._closing and self._on_disconnect:
                self._on_disconnect()

        client = BleakClient(entry.device, disconnected_callback=_lost, timeout=timeout)
        await client.connect()
        self.client = client
        self.entry = entry

    async def disconnect(self) -> None:
        if self.client is not None:
            self._closing = True
            try:
                await self.client.disconnect()
            except (BleakError, OSError, asyncio.TimeoutError):
                pass
            self.client = None

    def _require(self) -> BleakClient:
        if not self.connected:
            raise NotConnected("Not connected")
        assert self.client is not None
        return self.client

    def services(self):
        return self._require().services

    def char(self, uuid: str):
        c = self._require().services.get_characteristic(uuid)
        if c is None:
            raise CharNotFound(uuid)
        return c

    def has_char(self, uuid: str) -> bool:
        try:
            self.char(uuid)
            return True
        except CharNotFound:
            return False

    async def read(self, uuid: str) -> bytes:
        client = self._require()
        return bytes(await client.read_gatt_char(self.char(uuid)))

    async def try_read(self, uuid: str) -> Optional[bytes]:
        """Read, returning None if missing/unreadable (used by `info`)."""
        try:
            return await self.read(uuid)
        except (CharNotFound, BleakError, OSError, asyncio.TimeoutError):
            return None

    async def write(self, uuid: str, data: bytes) -> None:
        """Write the way the characteristic advertises, falling back to the
        other write type if that fails (the ESP32 firmware's behaviour)."""
        client = self._require()
        ch = self.char(uuid)
        props = set(ch.properties)
        if "write" in props:
            order = [True, False] if "write-without-response" in props else [True]
        elif "write-without-response" in props:
            order = [False]
        else:
            order = [True, False]  # properties unknown/odd; just try
        last: Optional[Exception] = None
        for response in order:
            try:
                await client.write_gatt_char(ch, data, response=response)
                return
            except (BleakError, OSError) as e:
                last = e
        assert last is not None
        raise last
