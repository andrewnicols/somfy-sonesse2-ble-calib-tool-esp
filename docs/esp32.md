# ESP32 Adapter (alternative)

[← Back to README](../README.md)

Instead of your computer's Bluetooth, you can run the tool **on an ESP32 board** and talk
to it over USB serial. The CLI commands are the same as the native tool's (see
[usage.md](usage.md#differences-between-the-native-tool-and-the-esp32-firmware) for the
few differences).

Use this when:

- your computer has no (working) Bluetooth LE, or you're on WSL / a VM without it
- the motor is out of range of your computer -- the ESP32 can sit right next to the
  motor head on a long USB cable
- you want a dedicated, always-ready recovery dongle

Otherwise, the [native tool](../README.md#documentation) is simpler: nothing to flash.

## Hardware

Any ESP32 board with BLE works. Tested on:

- **M5Stack Atom Lite** (ESP32-PICO-D4) -- the default target

Other boards need a different FQBN (board ID):

```
esp32:esp32:m5stack_atom        # M5Stack Atom Lite / Atom Matrix (default)
esp32:esp32:esp32               # Generic ESP32 DevKit / WROOM / WROVER
esp32:esp32:m5stack_core        # M5Stack Core
esp32:esp32:esp32s3             # ESP32-S3 boards
esp32:esp32:esp32c3             # ESP32-C3 boards
```

`arduino-cli board listall esp32` lists every supported board. The ESP32-S2 has no
Bluetooth and won't work.

## 1. Install arduino-cli

| OS | Command |
|----|---------|
| macOS | `brew install arduino-cli` |
| Linux | `curl -fsSL https://raw.githubusercontent.com/arduino/arduino-cli/master/install.sh \| BINDIR=~/.local/bin sh` |
| Windows | `winget install ArduinoSA.CLI` (then open a new terminal) |

Or download a release from the
[arduino-cli installation page](https://arduino.github.io/arduino-cli/latest/installation/).
The flash scripts install the ESP32 core (several hundred MB, one-time) automatically.

**Linux only:** allow your user to open serial ports, then log out and back in:

```bash
sudo usermod -aG dialout "$USER"     # Arch / Manjaro: uucp instead of dialout
```

## 2. Find the board's serial port

Plug the board in with a **data** USB cable, then run `./flash.sh --list-ports`
(`.\flash.ps1 -ListPorts` on Windows).

| OS | Typical port | Notes |
|----|--------------|-------|
| macOS | `/dev/cu.usbserial-XXXX`, `/dev/cu.wchusbserialXXXX`, `/dev/cu.usbmodemXXXX` | Use `cu.*`, not `tty.*`. Ignore `cu.Bluetooth-Incoming-Port` / `cu.debug-console`. |
| Linux | `/dev/ttyUSB0`, `/dev/ttyACM0` | Ubuntu: if a CH340 board disconnects right after plug-in, `sudo apt remove brltty`. |
| Windows | `COM3`, `COM5`, ... | Device Manager → Ports (COM & LPT). |

`usbmodem` / `ttyACM` ports are boards with native USB (ESP32-S3/C3/C6). The others go
through a USB-serial chip (CH340/CH9102, CP210x, FTDI). Drivers for those chips ship with
recent macOS, Linux and Windows 10/11 (via Windows Update). If no port appears, install the
vendor driver:
[WCH CH34x/CH9102](https://www.wch-ic.com/downloads/CH343SER_EXE.html) ·
[Silicon Labs CP210x](https://www.silabs.com/developers/usb-to-uart-bridge-vcp-drivers).
On macOS, approve the driver in **System Settings → Privacy & Security**.

## 3. Flash

### macOS / Linux (also Git Bash on Windows)

```bash
./flash.sh                                   # auto-detect port, default board
./flash.sh -m                                # flash, then open the serial CLI
./flash.sh -p /dev/cu.usbserial-5A4B0012     # explicit port
./flash.sh -p /dev/ttyUSB0 -b esp32:esp32:esp32   # explicit port and board
./flash.sh --list-ports | --compile-only | --monitor-only
```

The old positional form `./flash.sh [PORT] [FQBN]` still works.

### Windows (PowerShell)

```powershell
.\flash.ps1                                  # auto-detect port, default board
.\flash.ps1 -Monitor                         # flash, then open the serial CLI
.\flash.ps1 -Port COM5 -Board esp32:esp32:esp32
.\flash.ps1 -ListPorts | -CompileOnly | -MonitorOnly
```

If PowerShell refuses to run the script: `powershell -ExecutionPolicy Bypass -File .\flash.ps1`,
or once `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`. For a downloaded ZIP, also
`Unblock-File .\flash.ps1`.

### Manually / Arduino IDE

```bash
arduino-cli config init
arduino-cli config add board_manager.additional_urls \
  https://raw.githubusercontent.com/espressif/arduino-esp32/gh-pages/package_esp32_index.json
arduino-cli core update-index && arduino-cli core install esp32:esp32
arduino-cli compile --fqbn esp32:esp32:m5stack_atom somfy-ble-cli
arduino-cli upload  --fqbn esp32:esp32:m5stack_atom --port <PORT> somfy-ble-cli
```

In [Arduino IDE 2](https://www.arduino.cc/en/software): add the same URL under
**Settings → Additional boards manager URLs**, install **esp32 by Espressif Systems** in
the Boards Manager, open `somfy-ble-cli/somfy-ble-cli.ino`, pick board + port, Upload.

## 4. Open the serial CLI

115200 baud. Any of:

| Terminal | Command | Exit |
|----------|---------|------|
| flash script (arduino-cli monitor) | `./flash.sh --monitor-only` / `.\flash.ps1 -MonitorOnly` | `Ctrl-C` |
| [tio](https://github.com/tio/tio) (macOS/Linux) | `tio <port>` | `Ctrl-T` `Q` |
| `screen` (macOS/Linux) | `screen <port> 115200` | `Ctrl-A` `K` `Y` |
| `picocom` (macOS/Linux) | `picocom -b 115200 <port>` | `Ctrl-A` `Ctrl-X` |
| PuTTY (Windows) | Connection type Serial, line `COM5`, speed 115200 | close window |

The CLI uses `Ctrl-A` to recall the last command; `screen`/`picocom`/`minicom` take
`Ctrl-A` themselves, so press `Ctrl-A` `A` there. Box-drawing characters need a UTF-8
terminal (PuTTY: **Window → Translation → UTF-8**). Press Enter if you don't see the
`somfy>` prompt. Only one program can have the port open at a time -- close the terminal
before flashing.

Then continue with [Usage & calibration](usage.md).

## Troubleshooting flashing

| Symptom | Fix |
|---------|-----|
| `No serial data received` / "wrong boot mode" | Hold the **BOOT** (`G0`) button while the upload starts (or while plugging in USB). The Atom Lite normally doesn't need this. |
| `Resource busy` / `Access is denied` / `could not open port` | Another program (terminal, IDE serial monitor) has the port open. |
| `Permission denied` on `/dev/ttyUSB0` | Linux serial group, see step 1. |
| No port detected | Data cable, driver, port name -- see step 2. |
| Flaky upload | Different cable/port, or slower: `./flash.sh -b esp32:esp32:m5stack_atom:UploadSpeed=115200` |
| `Compilation failed` with an old arduino-cli | Upgrade arduino-cli, then `arduino-cli core upgrade`. |
