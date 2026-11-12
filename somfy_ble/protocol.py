"""Somfy Sonesse2 BLE protocol: UUIDs, labels and payload builders.

Pure functions only (no BLE I/O) so everything here is unit-testable.
See docs/protocol.md for what is known about each characteristic.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

SOMFY_UUID_SUFFIX = "-cad9-46c6-a2ea-2ca16d57b4a5"
STD_UUID_SUFFIX = "-0000-1000-8000-00805f9b34fb"

# Bluetooth SIG company ID seen in Sonesse2 advertisements. The payload
# carries the motor's BLE MAC (little-endian) in bytes 1..6.
SOMFY_COMPANY_ID = 0x05C8
SOMFY_OUI = "4C:C2:06"


def somfy_uuid(prefix: str) -> str:
    """'0000000b' -> full 128-bit Somfy characteristic UUID."""
    prefix = prefix.strip().lower()
    if not re.fullmatch(r"[0-9a-f]{8}", prefix):
        raise ValueError(f"expected an 8-hex-digit UUID prefix, got {prefix!r}")
    return prefix + SOMFY_UUID_SUFFIX


def std_uuid(short: int) -> str:
    """0x2A00 -> '00002a00-0000-1000-8000-00805f9b34fb'."""
    return f"{short:08x}{STD_UUID_SUFFIX}"


def resolve_uuid(spec: str) -> str:
    """Accept an 8-hex-digit Somfy prefix, a 4-hex-digit SIG short UUID, or a full UUID."""
    s = spec.strip().lower()
    if re.fullmatch(r"[0-9a-f]{8}", s):
        return somfy_uuid(s)
    if re.fullmatch(r"(0x)?[0-9a-f]{4}", s):
        return std_uuid(int(s[-4:], 16))
    if re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", s):
        return s
    raise ValueError(f"not a UUID or UUID prefix: {spec!r}")


# ─── Characteristics ───────────────────────────────────────────────

# Service 00000000 - Operational
UUID_IDENTIFY = somfy_uuid("00000001")
UUID_GOTO_POS = somfy_uuid("00000005")
UUID_STOP = somfy_uuid("00000006")
UUID_ORIENTATION = somfy_uuid("00000008")
UUID_TILT_POS = somfy_uuid("00000009")
UUID_DELIVERY = somfy_uuid("0000000a")
UUID_AUTH = somfy_uuid("0000000b")
UUID_OPEN = somfy_uuid("0000000d")
UUID_CLOSE = somfy_uuid("0000000e")

# Service 00010000 - Configuration
UUID_FACTORY_RST = somfy_uuid("00010001")
UUID_FW_VERSION = somfy_uuid("00010002")
UUID_SET_DIR = somfy_uuid("00010005")
UUID_SET_LIMIT = somfy_uuid("00010007")
UUID_MOVE_DOWN = somfy_uuid("00010008")
UUID_MOVE_UP = somfy_uuid("00010009")
UUID_CFG_RANGE = somfy_uuid("0001000b")

# Service 00020000 - Network / Zigbee
UUID_LEAVE_NET = somfy_uuid("00020001")
UUID_ZB_CHANNEL = somfy_uuid("00020002")
UUID_ZB_PAN = somfy_uuid("00020003")
UUID_ZB_EUI64 = somfy_uuid("00020005")
UUID_ZB_INSTALL_CODE = somfy_uuid("00020006")

# Service 00040000 - Config files (WriteData)
UUID_WRITEDATA = somfy_uuid("00040001")
UUID_FILESTATUS = somfy_uuid("00040003")

# Standard characteristics read by `info`
UUID_DEVICE_NAME = std_uuid(0x2A00)
UUID_HW_REV = std_uuid(0x2A27)
UUID_SW_REV = std_uuid(0x2A28)
UUID_MANUFACTURER = std_uuid(0x2A29)
UUID_PNP_ID = std_uuid(0x2A50)
UUID_BATTERY = std_uuid(0x2A19)
UUID_BATTERY_STATE = std_uuid(0x2A1A)

# prefix -> (label, confidence)   ★★★ tested, ★★ from RE, ★ guessed, ? unknown
SOMFY_CHAR_LABELS = {
    "00000001": ("IDENTIFY", "★★★"),
    "00000002": ("?unknown", "?"),
    "00000003": ("?status_flag", "★"),
    "00000004": ("?position_counter", "★"),
    "00000005": ("GOTO_POS (lift)", "★★★"),
    "00000006": ("STOP", "★★★"),
    "00000007": ("?tilt_position", "★"),
    "00000008": ("ORIENTATION (tilt goto)", "★★"),
    "00000009": ("TILT_POS (read)", "★★"),
    "0000000a": ("DELIVERY_MODE", "★★"),
    "0000000b": ("AUTH", "★★★"),
    "0000000d": ("OPEN (venetian)", "★★"),
    "0000000e": ("CLOSE (venetian)", "★★"),
    "00010001": ("FACTORY_RESET", "★★"),
    "00010002": ("FW_VERSION", "★★"),
    "00010005": ("SET_DIRECTION", "★★"),
    "00010007": ("SET_LIMIT (lift)", "★★"),
    "00010008": ("MOVE_DOWN", "★★★"),
    "00010009": ("MOVE_UP", "★★★"),
    "0001000a": ("?tilt_limit", "★"),
    "0001000b": ("CONFIG_RANGE", "★★"),
    "00020001": ("LEAVE_NETWORK", "★★★"),
    "00020002": ("ZB_CHANNEL", "★★"),
    "00020003": ("ZB_PAN_ID", "★"),
    "00020004": ("ZB_ROLE", "★"),
    "00020005": ("ZB_EUI64", "★★"),
    "00020006": ("ZB_INSTALL_CODE", "★"),
    "00020007": ("?unknown", "?"),
    "00020008": ("?unknown", "?"),
    "00040001": ("CONFIG_RW", "★★"),
    "00040002": ("?config_data", "★"),
    "00040003": ("?config_status", "★"),
}

SOMFY_SERVICE_NAMES = {
    "00000000": "Somfy Operational",
    "00010000": "Somfy Configuration",
    "00020000": "Somfy Network/Zigbee",
    "00040000": "Somfy Config Files (WriteData)",
}

STD_SERVICE_NAMES = {
    0x1800: "Generic Access",
    0x1801: "Generic Attribute",
    0x180A: "Device Information",
    0x180F: "Battery Service",
}

STD_CHAR_NAMES = {
    0x2A00: "Device Name",
    0x2A01: "Appearance",
    0x2A05: "Service Changed",
    0x2A19: "Battery Level",
    0x2A1A: "Battery Power State",
    0x2A27: "HW Revision",
    0x2A28: "SW Revision",
    0x2A29: "Manufacturer Name",
    0x2A50: "PnP ID",
    0x2B29: "Client Supported Features",
    0x2B2A: "Database Hash",
}


def _std_short(uuid: str) -> Optional[int]:
    u = uuid.lower()
    if u.endswith(STD_UUID_SUFFIX):
        return int(u[:8], 16)
    return None


OTHER_SERVICE_NAMES = {
    "1d14d6ee-fd63-4fa1-bfa4-8f47b42119f0": "Silicon Labs OTA (firmware update -- don't touch)",
}


def service_label(uuid: str) -> Optional[str]:
    u = uuid.lower()
    if u in OTHER_SERVICE_NAMES:
        return OTHER_SERVICE_NAMES[u]
    if u.endswith(SOMFY_UUID_SUFFIX):
        return SOMFY_SERVICE_NAMES.get(u[:8])
    short = _std_short(u)
    return STD_SERVICE_NAMES.get(short) if short is not None else None


def char_label(uuid: str) -> Optional[tuple[str, str]]:
    """(label, confidence) for a characteristic UUID, or None if unknown."""
    u = uuid.lower()
    if u.endswith(SOMFY_UUID_SUFFIX):
        return SOMFY_CHAR_LABELS.get(u[:8])
    short = _std_short(u)
    if short is not None and short in STD_CHAR_NAMES:
        return (STD_CHAR_NAMES[short], "")
    return None


# ─── Config files ─────────────────────────────────────────────────

CONFIG_FILES = {
    "hmi": 0x00C2,
    "radio": 0x00C3,
    "motor": 0x00C4,
    "type": 0x00D2,
}

WDATA_OPEN = 0x00
WDATA_SIZE = 0x01
WDATA_WRITE = 0x02
WDATA_READ = 0x03
WDATA_CLOSE = 0x04

FMODE_READ = 0x00
FMODE_WRITE = 0x01


def file_id_bytes(file_id: int) -> bytes:
    """File IDs are little-endian on the wire: 0x00C4 -> C4 00."""
    return file_id.to_bytes(2, "little")


def cfg_open(file_id: int, write: bool) -> bytes:
    return bytes([WDATA_OPEN]) + file_id_bytes(file_id) + bytes([FMODE_WRITE if write else FMODE_READ])


def cfg_read(file_id: int) -> bytes:
    return bytes([WDATA_READ]) + file_id_bytes(file_id)


def cfg_close(file_id: Optional[int] = None) -> bytes:
    """Read flow closes with the file ID; write flow (TaHoma style) without."""
    return bytes([WDATA_CLOSE]) + (file_id_bytes(file_id) if file_id is not None else b"")


def cfg_write(cbor_payload: bytes) -> bytes:
    """WRITE is 02 + CBOR, no file ID (as TaHoma Pro does it)."""
    return bytes([WDATA_WRITE]) + cbor_payload


def file_status_ok(status: bytes) -> bool:
    """FileStatus success codes from TaHoma Pro: 05 00 or 05 64."""
    return len(status) >= 2 and status[0] == 0x05 and status[1] in (0x00, 0x64)


# ─── Command payloads ─────────────────────────────────────────────

def clamp(v: int, lo: int, hi: int) -> int:
    return max(lo, min(hi, v))


def u16le(v: int) -> bytes:
    return int(v).to_bytes(2, "little")


def pin_payload(pin: str) -> bytes:
    """PIN as 3-byte little-endian int."""
    if not pin.isdigit():
        raise ValueError("PIN must be numeric")
    n = int(pin)
    if n >= 1 << 24:
        raise ValueError("PIN too large (must fit in 3 bytes)")
    return n.to_bytes(3, "little")


def move_payload(step: int) -> bytes:
    return u16le(clamp(step, 1, 500))


def move_dimension_payload(step: int, dimension: int, release: int = 0x00, speed_mode: int = 0x02) -> bytes:
    """TaHoma dimensioned move: duration_le_u16 + release + dimension + speed_mode.

    dimension: 0=main/lift, 1=secondary/tilt, 2=both
    speed_mode: 2=nominal, 4=quiet, 5=high speed
    """
    return move_payload(step) + bytes([release, dimension, speed_mode])


def goto_payload(pos: int) -> bytes:
    return u16le(clamp(pos, 0, 32767))


def orient_payload(pct: int) -> bytes:
    return u16le(clamp(pct, 0, 100) * 32767 // 100)


RANGE_MODES = {"start": b"\x00\x00", "full": b"\x00\x01", "half": b"\x00\x02"}
LIMITS = {"up": b"\x00", "down": b"\x01"}
DIRECTIONS = {"ccw": b"\x00", "cw": b"\x01"}


def parse_hex(text: str) -> bytes:
    """'01 02 0a' / '01020a' / '0x01,0x02' -> bytes."""
    t = re.sub(r"0x", "", text, flags=re.I)
    t = re.sub(r"[\s,:]", "", t)
    if not t or not re.fullmatch(r"[0-9a-fA-F]+", t) or len(t) % 2:
        raise ValueError(f"invalid hex bytes: {text!r}")
    return bytes.fromhex(t)


def hexstr(data: bytes) -> str:
    return " ".join(f"{b:02X}" for b in data)


# ─── Addresses ────────────────────────────────────────────────────

MAC_RE = re.compile(r"^[0-9a-f]{2}([:-]?[0-9a-f]{2}){5}$", re.I)


def normalize_mac(text: str) -> Optional[str]:
    """'4cc206aabbcc' / '4c-c2-06-aa-bb-cc' -> '4C:C2:06:AA:BB:CC'; None if not a MAC."""
    t = text.strip()
    if not MAC_RE.match(t):
        return None
    h = re.sub(r"[:-]", "", t).upper()
    return ":".join(h[i:i + 2] for i in range(0, 12, 2))


def mac_from_eui64(eui64_le: bytes) -> str:
    """Zigbee EUI64 (as read from 00020005, little-endian) -> BLE MAC (drop FFFE)."""
    b = eui64_le[::-1]  # big-endian
    return ":".join(f"{x:02X}" for x in (b[0], b[1], b[2], b[5], b[6], b[7]))


def eui64_str(eui64_le: bytes) -> str:
    b = eui64_le[::-1]
    return b[:4].hex().upper() + ":" + b[4:].hex().upper()


def mac_from_eui64_text(text: str) -> Optional[str]:
    """'4CC206FFFEAABBCC' -> '4C:C2:06:AA:BB:CC'."""
    h = re.sub(r"[:\s-]", "", text.strip())
    if not re.fullmatch(r"[0-9a-fA-F]{16}", h):
        return None
    b = bytes.fromhex(h)
    return ":".join(f"{x:02X}" for x in (b[0], b[1], b[2], b[5], b[6], b[7]))


@dataclass
class SomfyAdvert:
    mac: str          # BLE MAC recovered from manufacturer data
    raw: bytes        # full manufacturer payload
    flags: bytes      # trailing bytes after the MAC (meaning unknown)


def parse_somfy_manufacturer_data(manufacturer_data: dict) -> Optional[SomfyAdvert]:
    """Sonesse2 adverts: company 0x05C8, payload [ver?] [MAC x6, little-endian] [flags...].

    Observed: 00 9C 2C 70 06 C2 4C 01 00 -> MAC 4C:C2:06:70:2C:9C
    """
    payload = manufacturer_data.get(SOMFY_COMPANY_ID)
    if payload is None or len(payload) < 7:
        return None
    payload = bytes(payload)
    mac = ":".join(f"{x:02X}" for x in payload[1:7][::-1])
    return SomfyAdvert(mac=mac, raw=payload, flags=payload[7:])


def looks_like_somfy(name: Optional[str], address: str, manufacturer_data: dict, service_uuids: list) -> bool:
    n = (name or "").lower()
    if "sonesse" in n or "somfy" in n:
        return True
    if SOMFY_COMPANY_ID in manufacturer_data:
        return True
    if address.upper().startswith(SOMFY_OUI):
        return True
    return any(u.lower().endswith(SOMFY_UUID_SUFFIX) for u in service_uuids)
