# Setup on Windows

[← Back to README](../README.md)

Uses the Windows Bluetooth LE API (WinRT). Needs **Windows 10 version 1709 or newer**
(any Windows 11) and a Bluetooth 4.0+ adapter. Most laptops have one; desktops may need a
USB dongle.

## 1. Install

You need **Python 3.10+**:

```powershell
winget install Python.Python.3.12
# open a NEW terminal so python/py is on PATH, then:
py -m pip install --user pipx
py -m pipx ensurepath
# open a NEW terminal again, then:
pipx install git+https://github.com/magik6k/somfy-sonesse2-ble-calib-tool-esp
```

(Installing from git needs Git: `winget install Git.Git`. Or download the repo ZIP,
extract it, and run `pipx install .` inside the folder.)

Alternatives:

- `uv tool install git+https://github.com/magik6k/somfy-sonesse2-ble-calib-tool-esp`
  (`winget install astral-sh.uv`)
- in a clone: `py -m venv .venv`, `.venv\Scripts\pip install .`, then
  `.venv\Scripts\somfy-ble`
- a standalone `somfy-ble.exe`, see
  [building a standalone executable](building.md#standalone-executable)

## 2. Turn Bluetooth on

**Settings → Bluetooth & devices → Bluetooth: On.** No pairing is needed. Don't add the
motor under "Add device": the tool connects directly, and the PIN is sent over the
motor's own protocol, not Windows pairing.

If there's no Bluetooth toggle at all, the adapter is missing or its driver isn't
installed. Check **Device Manager → Bluetooth**.

## 3. Find your motor

```
PS> somfy-ble scan
  ┌─ Scan Results ──────────────────────────────────────────────
  │   #  RSSI  MAC / Address      Name                 Info
  │   1   -65  4C:C2:06:70:2C:A3  Sonesse2             adv 01 04
  └──────────────────────────────────────────────────────────────
```

The MAC is the one printed on the motor label (EUI48).

## Tips

- Use **Windows Terminal** (the default on Windows 11). Arrow-key history works in any
  console. The box-drawing characters need a UTF-8-capable font, which is the default in
  Windows Terminal.
- **Motors advertise slowly**, roughly every 1-9 seconds, so scans default to 10 seconds and
  `connect` waits up to 30 s for the motor to show up.
- Only one BLE client can connect to a motor at a time. Close the TaHoma / Somfy app on
  your phone first.
- If Windows was previously paired with the motor through "Add device", remove it there.
  A stale pairing can make connections fail.
- **WSL** has no Bluetooth access. Run `somfy-ble` from PowerShell / Windows Terminal,
  not inside WSL.

## Next

→ [Usage & calibration](usage.md)
