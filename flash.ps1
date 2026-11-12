<#
.SYNOPSIS
  Somfy Sonesse2 BLE Calibration Tool - Flash Script (Windows / PowerShell)

.DESCRIPTION
  Compiles and flashes the firmware to an ESP32 board via arduino-cli, and can
  open the serial CLI afterwards. Works in Windows PowerShell 5.1 and
  PowerShell 7+ (also on macOS/Linux, though flash.sh is the usual choice there).

  If scripts are blocked, run it once with:
    powershell -ExecutionPolicy Bypass -File .\flash.ps1

  See docs/esp32.md for details.

.EXAMPLE
  .\flash.ps1                         # auto-detect port, default board
.EXAMPLE
  .\flash.ps1 -Monitor                # flash, then open the CLI
.EXAMPLE
  .\flash.ps1 COM5 esp32:esp32:esp32  # explicit port and board
.EXAMPLE
  .\flash.ps1 -MonitorOnly -Port COM5 # just open the CLI
#>
[CmdletBinding()]
param(
    [Parameter(Position = 0)][string]$Port = "",
    [Parameter(Position = 1)][Alias("Board")][string]$Fqbn = "esp32:esp32:m5stack_atom",
    [switch]$Monitor,
    [switch]$MonitorOnly,
    [switch]$CompileOnly,
    [switch]$ListPorts
)

# Not "Stop": in Windows PowerShell 5.1 that turns any stderr output of a native
# command (arduino-cli progress/warnings) into a terminating error. Exit codes
# are checked explicitly instead.
$ErrorActionPreference = "Continue"

$Baud = 115200
$Esp32IndexUrl = "https://raw.githubusercontent.com/espressif/arduino-esp32/gh-pages/package_esp32_index.json"
$Sketch = Join-Path (Join-Path $PSScriptRoot "somfy-ble-cli") "somfy-ble-cli.ino"

function Info($m)   { Write-Host "[INFO]  " -ForegroundColor Cyan -NoNewline; Write-Host $m }
function Ok($m)     { Write-Host "[OK]    " -ForegroundColor Green -NoNewline; Write-Host $m }
function Warn($m)   { Write-Host "[WARN]  " -ForegroundColor Yellow -NoNewline; Write-Host $m }
function Err($m)    { Write-Host "[ERR]   " -ForegroundColor Red -NoNewline; Write-Host $m }
function Die($m)    { Err $m; exit 1 }
function Header($t) { Write-Host ""; Write-Host "-- $t --------------------------------------" -ForegroundColor White }

function Invoke-Cli {
    # Runs arduino-cli and fails loudly on a non-zero exit code.
    & arduino-cli @args
    if ($LASTEXITCODE -ne 0) { throw "arduino-cli $($args[0]) failed (exit $LASTEXITCODE)" }
}

# -- Preflight ---------------------------------------------------------
if (-not (Get-Command arduino-cli -ErrorAction SilentlyContinue)) {
    Err "arduino-cli not found."
    Err "Install it with:  winget install ArduinoSA.CLI"
    Err "Then open a NEW terminal so PATH is refreshed."
    Die "See https://arduino.github.io/arduino-cli/latest/installation/"
}
if (-not (Test-Path $Sketch)) { Die "Sketch not found at $Sketch" }

# -- Serial port detection ---------------------------------------------
function Get-CandidatePorts {
    $found = New-Object System.Collections.Generic.List[string]
    # 1. arduino-cli lists USB serial ports with Type "Serial Port (USB)".
    $lines = & arduino-cli board list 2>$null
    foreach ($line in $lines) {
        $cols = ($line -split '\s+') | Where-Object { $_ }
        if ($cols.Count -ge 2 -and $cols[1] -eq "serial" -and $line -match '\(USB\)') {
            if (-not $found.Contains($cols[0])) { $found.Add($cols[0]) }
        }
    }
    # 2. Fall back to the OS list of COM ports (includes non-USB ones, so only if nothing else).
    if ($found.Count -eq 0) {
        try {
            foreach ($p in [System.IO.Ports.SerialPort]::GetPortNames()) {
                if ($p -ne "COM1" -and -not $found.Contains($p)) { $found.Add($p) }
            }
        } catch { }
    }
    return ,$found
}

function Show-PortHint {
    Err "On Windows the port looks like COM3. Check Device Manager -> Ports (COM & LPT)."
    Err "No port at all? Install the USB-serial driver for your board (see docs/esp32.md)."
}

if ($ListPorts) {
    $ports = Get-CandidatePorts
    if ($ports.Count -eq 0) { Err "No serial ports detected."; Show-PortHint; exit 1 }
    $ports | ForEach-Object { Write-Host $_ }
    exit 0
}

function Resolve-Port {
    if ($script:Port) { return }
    Info "Auto-detecting serial port..."
    $ports = Get-CandidatePorts
    if ($ports.Count -eq 0) {
        Err "No serial port detected. Plug in the ESP32 and try again, or pass the port:"
        Err "  .\flash.ps1 -Port COM5"
        Show-PortHint
        exit 1
    }
    if ($ports.Count -gt 1) {
        Err "Multiple serial ports found; pick one with -Port:"
        $ports | ForEach-Object { Write-Host "          $_" }
        exit 1
    }
    $script:Port = $ports[0]
    Ok "Detected port: $script:Port"
}

$doBuild  = -not $MonitorOnly
$doUpload = -not $MonitorOnly -and -not $CompileOnly
$doMonitor = $Monitor -or $MonitorOnly

try {
    if ($doBuild) {
        if ($doUpload) { Resolve-Port }

        Header "ESP32 core"
        $cores = & arduino-cli core list 2>$null
        if (-not ($cores | Select-String -Pattern '^esp32:esp32 ' -Quiet)) {
            Warn "ESP32 core not installed. Installing (one-time, several hundred MB)..."
            & arduino-cli config init 2>$null | Out-Null
            & arduino-cli config add board_manager.additional_urls $Esp32IndexUrl 2>$null | Out-Null
            Invoke-Cli core update-index --additional-urls $Esp32IndexUrl
            Invoke-Cli core install esp32:esp32 --additional-urls $Esp32IndexUrl
            Ok "ESP32 core installed"
        } else {
            Ok "ESP32 core present"
        }

        Header "Compiling"
        Info "Board FQBN: $Fqbn"
        Info "Sketch:     $Sketch"
        Invoke-Cli compile --fqbn $Fqbn $Sketch
        Ok "Compilation successful"

        if ($doUpload) {
            Header "Flashing"
            Info "Port: $Port"
            & arduino-cli upload --fqbn $Fqbn --port $Port $Sketch
            if ($LASTEXITCODE -ne 0) {
                Err "Upload failed."
                Err "Close any program that has $Port open (PuTTY, Arduino IDE serial monitor)."
                Err "If the chip isn't in download mode: hold the BOOT / G0 button while flashing starts."
                exit 1
            }
            Ok "Flash complete!"
        }
    }

    if ($doMonitor) {
        Resolve-Port
        Header "Serial CLI"
        Info "Opening $Port at $Baud baud (exit: Ctrl-C). Type 'help' for commands."
        # --raw passes keystrokes straight through (arrow-key history, Ctrl-U, Ctrl-A).
        $monArgs = @("monitor", "-p", $Port, "--config", "baudrate=$Baud", "--quiet")
        if ((& arduino-cli monitor --help 2>$null) -match '--raw') {
            $monArgs += "--raw"
        } else {
            Warn "This arduino-cli has no 'monitor --raw' (line-buffered input; arrow keys won't work)."
            Warn "Upgrade arduino-cli (winget upgrade ArduinoSA.CLI) or use PuTTY."
        }
        & arduino-cli @monArgs
        exit $LASTEXITCODE
    }
} catch {
    Die $_.Exception.Message
}

if ($doUpload) {
    Header "Ready"
    Write-Host ""
    Write-Host "  Open the CLI with:"
    Write-Host ""
    Write-Host "    .\flash.ps1 -MonitorOnly -Port $Port" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "  Or PuTTY: Connection type 'Serial', line '$Port', speed $Baud."
    Write-Host ""
    Write-Host "  Type 'help' in the CLI for commands. See docs/usage.md."
    Write-Host ""
}
