# Setup on macOS

[← Back to README](../README.md)

Uses the Mac's built-in Bluetooth through CoreBluetooth, on Apple Silicon or Intel.
Tested on macOS 26 (Apple Silicon) against Sonesse2 motors.

## 1. Install

You need **Python 3.10+**. The `python3` that ships with macOS is 3.9, which is too old.
Pick one:

```bash
# A. pipx (recommended): installs the `somfy-ble` command in its own environment
brew install pipx && pipx ensurepath          # then open a new terminal
pipx install git+https://github.com/magik6k/somfy-sonesse2-ble-calib-tool-esp

# B. uv
brew install uv
uv tool install git+https://github.com/magik6k/somfy-sonesse2-ble-calib-tool-esp

# C. from a clone, in a virtualenv
git clone https://github.com/magik6k/somfy-sonesse2-ble-calib-tool-esp
cd somfy-sonesse2-ble-calib-tool-esp
python3.12 -m venv .venv && .venv/bin/pip install .
.venv/bin/somfy-ble
```

No Python at all? Use a standalone binary built with
[packaging/build_standalone.py](building.md#standalone-executable).

## 2. Allow Bluetooth access

macOS asks **once per terminal app** (Terminal, iTerm2, VS Code, ...) the first time a
program started from it uses Bluetooth:

```bash
somfy-ble scan
```

Click **Allow** when the dialog appears. The scan waits until you answer the dialog, and
`somfy-ble` prints a reminder while it waits.

If you clicked "Don't Allow", or it isn't working, go to **System Settings → Privacy & Security →
Bluetooth**, switch your terminal app on, and restart the terminal. `somfy-ble` detects
the denied state and tells you so instead of failing silently.

Also make sure Bluetooth is switched on (Control Center → Bluetooth).

## 3. Find your motor

```
$ somfy-ble scan
  [..] Scanning for BLE devices (10 seconds)...
  ┌─ Scan Results ──────────────────────────────────────────────
  │   #  RSSI  MAC / Address      Name                 Info
  │   1   -65  4C:C2:06:70:2C:A3  Sonesse2             adv 01 04
  │   2   -82  4C:C2:06:70:2C:9C  Sonesse2             adv 01 00
  └──────────────────────────────────────────────────────────────
```

### About MAC addresses on macOS

CoreBluetooth never gives apps a device's MAC address, only a random per-Mac UUID. For
Somfy motors that doesn't matter, because they put their BLE MAC into the advertisement's
manufacturer data. `somfy-ble` reads it from there, so `scan` shows the MAC printed on the
motor label, and `target 4C:C2:06:AA:BB:CC` works the same as on Linux/Windows.

Other (non-Somfy) devices in `scan all` show up with their macOS UUID instead.

## Tips

- **Motors advertise slowly**, roughly every 1-9 seconds, so scans default to 10 seconds and
  `connect` waits up to 30 s for the motor to show up. If a motor is missing, scan
  again or move closer. The Mac's antenna is weaker than a phone's.
- Only one BLE client can connect to a motor at a time. Close the TaHoma / Somfy app on
  your phone, and stop any Home Assistant ESPHome BLE proxy that might hold the
  connection.
- macOS hides the Generic Access service (`1800`), so `services` won't list it. The device
  name then comes from the advertisement.

## Next

→ [Usage & calibration](usage.md)
