# Building

[← Back to README](../README.md)

Most people don't need to build anything: `pipx install git+https://github.com/magik6k/somfy-sonesse2-ble-calib-tool-esp`
(see the setup page for [macOS](setup-macos.md), [Linux](setup-linux.md) or
[Windows](setup-windows.md)) installs a ready-to-run `somfy-ble` command.

This page covers working from a clone, running the tests, building a standalone executable
that needs no Python, and where the ESP32 firmware build lives.

## Project layout

```
somfy_ble/              native tool (Python, uses bleak for Bluetooth)
  protocol.py           UUIDs, payload builders, address helpers (pure, unit-tested)
  cbor.py               CBOR codec + config-file pretty-printer
  ble.py                bleak wrapper: scan, MAC resolution, connect, read/write
  cli.py                the interactive CLI and command-line arguments
tests/                  unit tests (no Bluetooth hardware needed)
packaging/              standalone-executable build (PyInstaller)
somfy-ble-cli/          ESP32 firmware (Arduino sketch), same CLI on a microcontroller
flash.sh / flash.ps1    ESP32 build & flash scripts
```

The only runtime dependency is [bleak](https://github.com/hbldh/bleak). It talks to
CoreBluetooth on macOS, WinRT on Windows and BlueZ on Linux, so the same code runs on all
three.

## Run from a clone

Requires Python 3.10+.

**macOS / Linux**

```bash
git clone https://github.com/magik6k/somfy-sonesse2-ble-calib-tool-esp
cd somfy-sonesse2-ble-calib-tool-esp
python3 -m venv .venv
.venv/bin/pip install -e .          # editable: code changes apply immediately
.venv/bin/somfy-ble                 # or: .venv/bin/python -m somfy_ble
```

**Windows (PowerShell)**

```powershell
git clone https://github.com/magik6k/somfy-sonesse2-ble-calib-tool-esp
cd somfy-sonesse2-ble-calib-tool-esp
py -m venv .venv
.venv\Scripts\pip install -e .
.venv\Scripts\somfy-ble             # or: .venv\Scripts\python -m somfy_ble
```

## Tests

The tests use a fake motor, so they run anywhere without Bluetooth. They check the
payload bytes for every command against the firmware/protocol docs, the config-file
read/write sequences, the CBOR codec, and MAC extraction from real Sonesse2
advertisements:

```bash
.venv/bin/python -m unittest discover -s tests -v      # Windows: .venv\Scripts\python ...
```

## Standalone executable

[PyInstaller](https://pyinstaller.org) bundles Python, bleak and the tool into a single
file you can copy to a machine without Python. It doesn't cross-compile, so **build on
each OS you need a binary for** (an Apple Silicon Mac builds an arm64 macOS binary, and
so on).

```bash
# macOS / Linux
.venv/bin/pip install pyinstaller
.venv/bin/python packaging/build_standalone.py
./dist/somfy-ble scan
```

```powershell
# Windows
.venv\Scripts\pip install pyinstaller
.venv\Scripts\python packaging\build_standalone.py
.\dist\somfy-ble.exe scan
```

Notes per platform:

- **macOS:** the binary is ad-hoc signed by PyInstaller. Run from a terminal, it uses
  that terminal's Bluetooth permission. A binary downloaded from the internet gets
  quarantined by Gatekeeper. Either build it yourself, or right-click → Open once, or
  `xattr -d com.apple.quarantine somfy-ble`.
- **Windows:** some antivirus products flag unsigned PyInstaller executables. Building it
  yourself avoids surprises.
- **Linux:** the binary links against the build machine's glibc. Build on the oldest
  distro you want to support (or just use pipx there).

Verified: the macOS arm64 build scans and finds Sonesse2 motors.

## ESP32 firmware

The microcontroller version of the tool is built and flashed with `flash.sh` /
`flash.ps1`. See [esp32.md](esp32.md).
