# somfy-sonesse2-ble-calib-tool-esp

BLE tool for configuring and recovering **Somfy Sonesse2 Zigbee** motors (Roller,
Venetian, and other variants) without the official Somfy remote or TaHoma Pro app.

An interactive CLI that lets you authenticate, calibrate limits, control movement,
read/write internal config files, and factory-reset the motor -- all through the motor's
Bluetooth Low Energy (BLE) GATT interface. Two ways to run it:

- **Native** (`somfy-ble`): runs on **macOS, Linux or Windows** using the computer's own
  Bluetooth. Nothing to flash.
- **ESP32 adapter**: the same CLI as firmware for an ESP32 board, used over USB serial.
  For computers without Bluetooth, or to get the radio right next to the motor.

## Documentation

| | |
|---|---|
| **1. Setup** | [macOS](docs/setup-macos.md) · [Linux](docs/setup-linux.md) · [Windows](docs/setup-windows.md): install `somfy-ble`, Bluetooth permissions, find your motor |
| **2. Building** | [docs/building.md](docs/building.md): run from source, tests, standalone executables per OS |
| **3. Usage & calibration** | [docs/usage.md](docs/usage.md): motor label, CLI reference, recovery & calibration workflows, troubleshooting |
| **Protocol** | [docs/protocol.md](docs/protocol.md): advertising, BLE GATT characteristics, the CBOR config-file protocol |
| **ESP32 adapter** | [docs/esp32.md](docs/esp32.md): hardware, flashing (`flash.sh` / `flash.ps1`), serial terminals |

## Quick start

```bash
pipx install git+https://github.com/magik6k/somfy-sonesse2-ble-calib-tool-esp

somfy-ble scan                                          # find motors + their MACs
somfy-ble -t 4C:C2:06:AA:BB:CC -p 123456                # connect, auth, interactive prompt
```

(Python 3.10+ needed; see the setup page for your OS. On macOS, allow Bluetooth for your
terminal when asked.)

At the `somfy>` prompt:

```
identify                     # motor jogs -> you're in
config read motor            # check Application type, ranges
```

then follow the [calibration workflows](docs/usage.md#typical-workflows).

## Why does this exist?

Somfy Sonesse2 Zigbee motors use the standard Zigbee Window Covering cluster, but they
have a catch: **the motor will not respond to Zigbee movement commands unless it has valid
end limits configured**. If the motor loses its calibration (e.g. after a power outage,
firmware glitch, or accidental reset), it enters a state where:

- It stays on the Zigbee network (LED blinks on commands)
- It responds to Zigbee attribute reads (partially)
- `configStatus` reports bit 0 = 0 (**not operational**)
- Position/limit attributes return `UNSUPPORTED_ATTRIBUTE` or `CALIBRATION_ERROR`
- **All movement commands are silently ignored**

Additionally, **Venetian blind motors may ship with Application type set to "Roller"**
in their internal config, which disables tilt functionality entirely. This can only be
changed through the BLE config file interface.

The official recovery paths all require hardware or accounts most users don't have:

| Method | Requirement |
|--------|-------------|
| TaHoma Pro app | Somfy installer customer number (gated) |
| Ysia Zigbee remote | Purchased separately, ~$80+ |
| Physical PROG button | Often buried inside the blind tube, inaccessible |

However, the motors also expose a **BLE GATT interface** alongside Zigbee. This interface
accepts configuration commands after authentication with a PIN code printed on the motor
label. This tool uses that interface -- see [docs/protocol.md](docs/protocol.md).

## Credits

- BLE protocol reverse engineering: [mrmelair](https://mrmelair.com/2024/07/10/hacking-the-somfy-sonesse2-zigbee-motors/) and [follow-up post](https://mrmelair.com/2024/08/22/more-ble-for-the-somfy-sonesse2-zigbee-motors/)
- Zigbee calibration insight: [LogicMachine forum thread](https://forum.logicmachine.net/showthread.php?tid=5807)
- zigbee2mqtt Somfy device support: [zigbee2mqtt #24607](https://github.com/Koenkk/zigbee2mqtt/issues/24607), [zigbee-herdsman-converters #10565](https://github.com/Koenkk/zigbee-herdsman-converters/issues/10565)

## License

MIT
