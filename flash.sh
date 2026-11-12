#!/usr/bin/env bash
# ── Somfy Sonesse2 BLE Calibration Tool ── Flash Script (macOS / Linux) ──
#
# Compiles and flashes the firmware to an ESP32 board via arduino-cli.
# Works with the stock macOS bash (3.2), Linux, and Git Bash/MSYS on Windows
# (on Windows, flash.ps1 is the native alternative).
#
# Usage:
#   ./flash.sh [options] [PORT] [FQBN]
#
# Options:
#   -p, --port PORT       Serial port (auto-detected if omitted)
#   -b, --board FQBN      Board FQBN (default: esp32:esp32:m5stack_atom)
#   -m, --monitor         Open the serial CLI after flashing
#       --monitor-only    Only open the serial CLI (no compile/flash)
#       --compile-only    Only compile (no board needed)
#       --list-ports      List detected serial ports and exit
#   -h, --help            Show this help
#
# Examples:
#   ./flash.sh                              # auto-detect port, default board
#   ./flash.sh -m                           # flash, then open the CLI
#   ./flash.sh /dev/cu.usbserial-5A4B0012   # macOS
#   ./flash.sh /dev/ttyUSB0 esp32:esp32:esp32
#
# See docs/esp32.md for details.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKETCH_DIR="${SCRIPT_DIR}/somfy-ble-cli"
SKETCH="${SKETCH_DIR}/somfy-ble-cli.ino"

DEFAULT_FQBN="esp32:esp32:m5stack_atom"
BAUD=115200
ESP32_INDEX_URL="https://raw.githubusercontent.com/espressif/arduino-esp32/gh-pages/package_esp32_index.json"

# ── Output helpers ────────────────────────────────────────────────
if [ -t 1 ] && [ -z "${NO_COLOR:-}" ]; then
    RED=$'\033[0;31m'; GREEN=$'\033[0;32m'; YELLOW=$'\033[0;33m'
    CYAN=$'\033[0;36m'; BOLD=$'\033[1m'; NC=$'\033[0m'
else
    RED=''; GREEN=''; YELLOW=''; CYAN=''; BOLD=''; NC=''
fi

info()  { printf '%s[INFO]%s  %s\n' "$CYAN" "$NC" "$*"; }
ok()    { printf '%s[OK]%s    %s\n' "$GREEN" "$NC" "$*"; }
warn()  { printf '%s[WARN]%s  %s\n' "$YELLOW" "$NC" "$*"; }
err()   { printf '%s[ERR]%s   %s\n' "$RED" "$NC" "$*" >&2; }
die()   { err "$@"; exit 1; }
header(){ printf '\n%s── %s ──────────────────────────────────────%s\n' "$BOLD" "$1" "$NC"; }

usage() { sed -n '2,/^# See docs/s/^# \{0,1\}//p' "$0"; }

OS="$(uname -s 2>/dev/null || echo unknown)"
case "$OS" in
    Darwin) PLATFORM=macos ;;
    Linux)  PLATFORM=linux ;;
    MINGW*|MSYS*|CYGWIN*) PLATFORM=windows ;;
    *)      PLATFORM=other ;;
esac

# ── Parse args ────────────────────────────────────────────────────
PORT=""
FQBN=""
DO_BUILD=1
DO_UPLOAD=1
DO_MONITOR=0
LIST_PORTS=0
POSITIONAL=()

while [ $# -gt 0 ]; do
    case "$1" in
        -p|--port)      [ $# -ge 2 ] || die "$1 needs a value"; PORT="$2"; shift 2 ;;
        -b|--board|--fqbn) [ $# -ge 2 ] || die "$1 needs a value"; FQBN="$2"; shift 2 ;;
        -m|--monitor)   DO_MONITOR=1; shift ;;
        --monitor-only) DO_BUILD=0; DO_UPLOAD=0; DO_MONITOR=1; shift ;;
        --compile-only) DO_UPLOAD=0; shift ;;
        --list-ports)   LIST_PORTS=1; shift ;;
        -h|--help)      usage; exit 0 ;;
        -*)             die "Unknown option: $1 (see --help)" ;;
        *)              POSITIONAL+=("$1"); shift ;;
    esac
done

# Backwards compatible positional form: ./flash.sh [PORT] [FQBN]
if [ ${#POSITIONAL[@]} -ge 1 ] && [ -z "$PORT" ]; then PORT="${POSITIONAL[0]}"; fi
if [ ${#POSITIONAL[@]} -ge 2 ] && [ -z "$FQBN" ]; then FQBN="${POSITIONAL[1]}"; fi
FQBN="${FQBN:-$DEFAULT_FQBN}"

# ── Preflight ─────────────────────────────────────────────────────
if ! command -v arduino-cli >/dev/null 2>&1; then
    err "arduino-cli not found."
    case "$PLATFORM" in
        macos)   err "Install it with:  brew install arduino-cli" ;;
        linux)   err "Install it with:  curl -fsSL https://raw.githubusercontent.com/arduino/arduino-cli/master/install.sh | BINDIR=~/.local/bin sh" ;;
        windows) err "Install it with:  winget install ArduinoSA.CLI   (or use flash.ps1)" ;;
    esac
    die "See https://arduino.github.io/arduino-cli/latest/installation/"
fi

[ -f "$SKETCH" ] || die "Sketch not found at $SKETCH"

# ── Serial port detection ─────────────────────────────────────────

# Prints one candidate port per line, best guesses first.
detect_ports() {
    # 1. Ask arduino-cli: it lists USB serial ports the same way on every OS.
    #    Text columns: Port Protocol Type ...; USB ports have Type "Serial Port (USB)".
    arduino-cli board list 2>/dev/null | awk '$2 == "serial" && /\(USB\)/ { print $1 }'

    # 2. Fall back to device-name globs (e.g. if discovery is slow or unavailable).
    local c
    for c in /dev/cu.usbserial* /dev/cu.wchusbserial* /dev/cu.SLAB_USBtoUART* \
             /dev/cu.usbmodem* /dev/ttyUSB* /dev/ttyACM*; do
        [ -e "$c" ] && echo "$c"
    done
    return 0
}

# Unique, order-preserving.
list_ports() { detect_ports | awk 'NF && !seen[$0]++'; }

port_hint() {
    case "$PLATFORM" in
        macos)
            err "On macOS the port looks like /dev/cu.usbserial-XXXX or /dev/cu.usbmodemXXXX."
            err "Check:  ls /dev/cu.*   (use a data USB cable; see docs/esp32.md for drivers)" ;;
        linux)
            err "On Linux the port looks like /dev/ttyUSB0 or /dev/ttyACM0."
            err "Check:  ls /dev/ttyUSB* /dev/ttyACM*   (see docs/esp32.md for permissions)" ;;
        windows)
            err "On Windows the port looks like COM3. Check Device Manager → Ports (COM & LPT)." ;;
    esac
}

if [ "$LIST_PORTS" = 1 ]; then
    PORTS="$(list_ports)"
    if [ -n "$PORTS" ]; then echo "$PORTS"; exit 0; fi
    err "No USB serial ports detected."; port_hint; exit 1
fi

need_port() {
    if [ -z "$PORT" ]; then
        info "Auto-detecting serial port..."
        local ports count
        ports="$(list_ports)"
        count="$(printf '%s' "$ports" | awk 'NF' | wc -l | tr -d ' ')"
        if [ "$count" = 0 ]; then
            err "No serial port detected. Plug in the ESP32 and try again, or pass the port:"
            err "  $0 -p <port>"
            port_hint
            exit 1
        elif [ "$count" -gt 1 ]; then
            err "Multiple serial ports found; pick one with -p:"
            printf '%s\n' "$ports" | sed 's/^/          /' >&2
            exit 1
        fi
        PORT="$ports"
        ok "Detected port: $PORT"
    fi

    case "$PORT" in
        COM*|com*) ;;  # Windows ports aren't files under Git Bash; let arduino-cli check
        *) [ -e "$PORT" ] || { err "Port $PORT does not exist. Is the ESP32 plugged in?"; port_hint; exit 1; } ;;
    esac

    if [ "$PLATFORM" = linux ] && [ -e "$PORT" ] && ! [ -r "$PORT" -a -w "$PORT" ]; then
        warn "No read/write access to $PORT. Add yourself to the serial group and re-login:"
        warn "  sudo usermod -aG dialout \$USER   (Arch: uucp)   — see docs/esp32.md"
    fi
}

# ── Build / flash ─────────────────────────────────────────────────
if [ "$DO_BUILD" = 1 ]; then
    [ "$DO_UPLOAD" = 1 ] && need_port

    header "ESP32 core"
    if ! arduino-cli core list 2>/dev/null | grep -q '^esp32:esp32 '; then
        warn "ESP32 core not installed. Installing (one-time, several hundred MB)..."
        arduino-cli config init >/dev/null 2>&1 || true
        arduino-cli config add board_manager.additional_urls "$ESP32_INDEX_URL" >/dev/null 2>&1 || true
        arduino-cli core update-index --additional-urls "$ESP32_INDEX_URL" || die "Failed to update board index"
        arduino-cli core install esp32:esp32 --additional-urls "$ESP32_INDEX_URL" || die "Failed to install ESP32 core"
        ok "ESP32 core installed"
    else
        ok "ESP32 core present"
    fi

    header "Compiling"
    info "Board FQBN: $FQBN"
    info "Sketch:     $SKETCH"
    arduino-cli compile --fqbn "$FQBN" "$SKETCH" || die "Compilation failed"
    ok "Compilation successful"

    if [ "$DO_UPLOAD" = 1 ]; then
        header "Flashing"
        info "Port: $PORT"
        if ! arduino-cli upload --fqbn "$FQBN" --port "$PORT" "$SKETCH"; then
            err "Upload failed."
            err "If it says the chip isn't in download mode: hold the BOOT / G0 button while"
            err "flashing starts (or press it while plugging in USB). See docs/esp32.md."
            exit 1
        fi
        ok "Flash complete!"
    fi
fi

# ── Monitor ───────────────────────────────────────────────────────
if [ "$DO_MONITOR" = 1 ]; then
    need_port
    header "Serial CLI"
    info "Opening $PORT at $BAUD baud (exit: Ctrl-C). Type 'help' for commands."
    # --raw passes keystrokes straight through, so arrow-key history and
    # Ctrl-U / Ctrl-A line editing in the CLI work.
    MON_ARGS=(-p "$PORT" --config "baudrate=$BAUD" --quiet)
    if arduino-cli monitor --help 2>/dev/null | grep -q -- '--raw'; then
        MON_ARGS+=(--raw)
    else
        warn "This arduino-cli has no 'monitor --raw' (line-buffered input; arrow keys won't work)."
        warn "Upgrade arduino-cli or use tio/screen for full line editing."
    fi
    exec arduino-cli monitor "${MON_ARGS[@]}"
fi

if [ "$DO_UPLOAD" = 1 ]; then
    header "Ready"
    cat <<EOF

  Open the CLI with:

    ${CYAN}./flash.sh --monitor-only -p ${PORT}${NC}

  Or any serial terminal at ${BAUD} baud, e.g.:

    ${CYAN}tio ${PORT}${NC}
    ${CYAN}screen ${PORT} ${BAUD}${NC}            (exit: Ctrl-A then K)
    ${CYAN}picocom -b ${BAUD} ${PORT}${NC}        (exit: Ctrl-A then Ctrl-X)

  Type ${BOLD}help${NC} in the CLI for commands. See docs/usage.md.

EOF
fi
