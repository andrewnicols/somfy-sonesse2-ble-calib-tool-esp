# Setup on Linux

[← Back to README](../README.md)

Uses BlueZ over D-Bus, so any distro with BlueZ 5.55+ and a Bluetooth LE adapter works.
That includes laptops, desktops with a USB dongle, and a **Raspberry Pi 3/4/5 / Zero W**,
which you can run headless next to the blinds.

## 1. Install

You need **Python 3.10+** and a running BlueZ daemon:

```bash
# Debian / Ubuntu / Raspberry Pi OS
sudo apt install bluez pipx
# Fedora
sudo dnf install bluez pipx
# Arch
sudo pacman -S bluez bluez-utils python-pipx

sudo systemctl enable --now bluetooth
pipx ensurepath          # then open a new terminal
pipx install git+https://github.com/magik6k/somfy-sonesse2-ble-calib-tool-esp
```

Alternatives: `uv tool install git+https://github.com/magik6k/somfy-sonesse2-ble-calib-tool-esp`,
or clone the repo and `python3 -m venv .venv && .venv/bin/pip install .`.

## 2. Make sure the adapter is up

```bash
bluetoothctl show            # should list a controller with "Powered: yes"
bluetoothctl power on        # if it says "Powered: no"
rfkill list                  # "Soft blocked: yes"? -> rfkill unblock bluetooth
```

No root is needed: BlueZ lets regular users scan and connect. If you get D-Bus
`AccessDenied` errors on a locked-down system, add yourself to the `bluetooth` group
(`sudo usermod -aG bluetooth "$USER"`, then log out and in).

Several adapters (e.g. a built-in one plus a USB dongle with better range)? Pick one with
`somfy-ble --adapter hci1`.

## 3. Find your motor

```
$ somfy-ble scan
  ┌─ Scan Results ──────────────────────────────────────────────
  │   #  RSSI  MAC / Address      Name                 Info
  │   1   -65  4C:C2:06:70:2C:A3  Sonesse2             adv 01 04
  └──────────────────────────────────────────────────────────────
```

The MAC is the one printed on the motor label (EUI48).

## Tips

- **Motors advertise slowly**, roughly every 1-9 seconds, so scans default to 10 seconds and
  `connect` waits up to 30 s for the motor to appear.
- Only one BLE client can connect to a motor at a time. Close the TaHoma / Somfy app on
  your phone, and stop any Home Assistant Bluetooth integration / ESPHome proxy that's
  holding it.
- If BlueZ keeps stale data after the motor changes (e.g. after a factory reset), clear its
  cache: `bluetoothctl remove 4C:C2:06:AA:BB:CC`.
- **WSL2** has no Bluetooth. Run the tool on Windows itself instead (see
  [Windows setup](setup-windows.md)).
- **Docker:** run with `--net=host` and mount `/run/dbus/system_bus_socket`, or just run
  on the host.

## Next

→ [Usage & calibration](usage.md)
