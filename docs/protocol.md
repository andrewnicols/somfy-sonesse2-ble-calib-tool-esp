# BLE Protocol

[← Back to README](../README.md)

Everything the tool knows about the Sonesse2 BLE GATT interface. You do not need this
to use the tool -- see [usage.md](usage.md) for that -- but it helps when exploring
with the raw `read` / `write` commands.

The BLE protocol was reverse-engineered by
[mrmelair](https://mrmelair.com/2024/07/10/hacking-the-somfy-sonesse2-zigbee-motors/)
by decompiling the TaHoma Pro Android APK. All characteristics share the base UUID
`xxxxxxxx-cad9-46c6-a2ea-2ca16d57b4a5`.

## Advertising

Sonesse2 motors advertise as `Sonesse2` roughly every 1-9 seconds (irregular), with
manufacturer-specific data under company ID **`0x05C8`**. That's Somfy's Bluetooth SIG ID;
the motor's PnP ID characteristic (`2A50`) reports the same vendor, `01 C8 05 ...`.

```
00  A3 2C 70 06 C2 4C  01 04
│   └── BLE MAC, LE ─┘  └─┴── unknown (seen 01 00 and 01 04 on two motors)
└── version / type?
```

Bytes 1-6 reversed are the BLE MAC from the label (`4C:C2:06:70:2C:A3` above; `4C:C2:06`
is Somfy's OUI). This is how the native tool shows real MACs on macOS, where CoreBluetooth
hides device addresses.

## Connection and authentication

- No BLE pairing or bonding: connect as a plain GATT client.
- Authentication is application-level: write the label PIN as a 3-byte little-endian int
  to `0000000b`. The write itself doesn't report whether the PIN was right, so use
  `identify` (the motor jogs) as the practical check.
- Before `auth`, Device Information (`180A`) and Battery (`180F`) are readable, but Somfy
  characteristics such as `00010002` (firmware version) and the Zigbee details return
  **Read Not Permitted**.
- No notifications are needed; everything is plain read/write, and config-file status is
  polled.

## Known Characteristics

Confidence: `***` = tested, `**` = confirmed by reverse engineering, `*` = guessed from
context, `?` = unknown.

### Service 00000000 -- Operational

| UUID Prefix | Function | Confidence | Parameters |
|-------------|----------|:----------:|------------|
| `0000000b` | **Authentication** | *** | PIN as 3-byte little-endian int |
| `00000001` | Identify (jog) | *** | `0x01` |
| `00000005` | Go to position (lift) | *** | 16-bit LE, 0=open, 32767=closed |
| `00000006` | Stop | *** | `0x01` |
| `00000007` | Tilt position/state? | * | Reads 1 byte on venetian motors |
| `00000008` | Go to slat orientation | ** | 16-bit LE, 0-100 % scaled to 0-32767 (`orient`) |
| `00000009` | Slat orientation (read) | ** | Read / notify (`tilt-read`) |
| `0000000a` | Delivery mode | ** | `0x01` (motor off until button press) |
| `0000000d` | Open (venetian) | ** | `0x01` -- not present on all motors |
| `0000000e` | Close (venetian) | ** | `0x01` -- not present on all motors |

### Service 00010000 -- Configuration

| UUID Prefix | Function | Confidence | Parameters |
|-------------|----------|:----------:|------------|
| `00010001` | **Factory reset** | ** | `0x01` |
| `00010002` | Firmware version | ** | Reads ASCII string |
| `00010005` | Set direction | ** | `0x00`=CCW, `0x01`=CW |
| `00010007` | Set limit (lift) | ** | `0x00`=upper, `0x01`=lower |
| `00010008` | Move down (lift) | *** | 16-bit LE step (1-500) |
| `00010009` | Move up (lift) | *** | 16-bit LE step (1-500) |
| `0001000a` | Tilt limit? | * | Reads `0x01` on venetian motors |
| `0001000b` | Configure range | ** | `00 00`=Start, `00 01`=Full, `00 02`=Half |

TaHoma Pro also uses a longer up/down payload for dimension-aware movement:

```
duration_le_u16 + release + dimension + speed_mode
```

Known values from the APK:

- `dimension`: `0` = main/lift, `1` = secondary/tilt, `2` = main+secondary
- `speed_mode`: `2` = nominal, `4` = quiet, `5` = high speed
- `release`: app default is `0`; explicit dimension+mode release appears to be `2`

The CLI's `tilt-up` / `tilt-down` commands use secondary dimension (`dimension=1`).

### Service 00020000 -- Network / Zigbee

| UUID Prefix | Function | Confidence | Notes |
|-------------|----------|:----------:|-------|
| `00020001` | **Leave Zigbee network** | *** | `0x01` -- triggers rejoin |
| `00020002` | Zigbee channel | ** | Reads 1 byte |
| `00020003` | PAN ID / network addr | * | Reads 2 bytes LE |
| `00020005` | Zigbee EUI64 | ** | Reads 8 bytes, little-endian |
| `00020006` | Install code | * | Reads 18 bytes |

### Service 00040000 -- Config Files (WriteData/CBOR)

| UUID Prefix | Function | Confidence | Notes |
|-------------|----------|:----------:|-------|
| `00040001` | Config file R/W | ** | CBOR protocol for motor config |

### Other services

| Service UUID | What | Notes |
|--------------|------|-------|
| `1d14d6ee-fd63-4fa1-bfa4-8f47b42119f0` | Silicon Labs OTA | Firmware update (the motor runs on a Silabs SoC). Characteristics `984227f3-…` (OTA control) and `f7bf3564-…` (OTA data). **Don't write to these.** |

### Characteristic properties seen on a Sonesse2 (SW revision 5174935A007.0000000B)

```
00000003 write,notify,read     00000004 indicate,notify,read
00000007 notify,read           00000009 notify,read
00010005 write,read            0001000a read
00040001 write,read            00040002 write
00040003 notify,read           all other Somfy characteristics: write only
```

`0000000d` / `0000000e` (open/close) were not present on this motor.

## Config Files (CBOR Protocol)

The motor stores configuration in files accessible through a binary protocol on
characteristic `00040001`. Files are encoded in CBOR (Concise Binary Object
Representation). Each value is stored as `[current_value, metadata]` where metadata
includes writability, valid ranges, units, and enum options.

The file protocol was checked against the TaHoma Pro APK and against observed motor
behavior. The important practical details are:

- File IDs are little-endian on the wire: `0x00C4` is sent as `C4 00`.
- `OPEN_FILE` includes file ID and mode: `00 C4 00 00` for read, `00 C4 00 01` for write.
- Reads from this motor currently work reliably with `READ + file ID`: `03 C4 00`.
- Writes follow TaHoma Pro behavior: `WRITE` is `02` followed by CBOR only, no file ID.
- Close works with file ID in the CLI flow: `04 C4 00`.
- Written values must be wrapped in a one-element array, e.g. `{"Application": ["Venetian"]}`.
- The tool runs config reads as delayed queued BLE operations because the motor needs human-scale spacing between file commands.

| File ID | Name | Contents |
|---------|------|----------|
| `0x00C4` | **motor** | Application type, LiftRange, ReversedDirection, NominalSpeed, ramps, intermediate positions |
| `0x00C3` | **radio** | DeviceName, EndProduct, ZigbeeTxPower, BleTxPower, StepLiftConversion, StepTiltConversion |
| `0x00D2` | **type** | Firmware versions, hardware info, motor model (read-only) |
| `0x00C2` | **hmi** | HMI config (often empty) |

The `Application` field in the motor config is particularly important: it controls
whether the motor operates as `"Roller"`, `"Venetian"`, `"Sheer"`, or `"Zebra"`.
A venetian motor with Application set to "Roller" will have tilt disabled.

Changing `Application` can reset range fields. After switching to `"Venetian"`, expect
`LiftRange` and `TiltRange` to become `null` until the motor is recalibrated.
