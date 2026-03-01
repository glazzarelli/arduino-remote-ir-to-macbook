"""Mac-Arduino Bridge: bidirectional serial link between macOS and an Elegoo Uno R3.

Features:
  - Maps Samsung TV IR remote codes to macOS actions (volume, media controls)
  - Sends Mac CPU temperature to the Arduino for LED + LCD display
  - Receives room temperature/humidity from a DHT11 sensor
  - Logs all telemetry to CSV for historical analysis
"""

from __future__ import annotations

import csv
import logging
import os
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from types import FrameType

import serial
import serial.tools.list_ports

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

BAUD_RATE: int = 9600
SEND_INTERVAL_S: float = 5.0
CSV_FILE: Path = Path(__file__).resolve().parent / "telemetry_data.csv"
CSV_COLUMNS: list[str] = [ 
    "timestamp",
    "room_temp_c",
    "room_humidity_pct",
    "mac_cpu_temp_c",
]

# Elegoo Mini IR Remote hex codes → macOS shell commands
IR_ACTIONS: dict[str, list[str]] = {
    # Media controls (implemented)
    "46": [  # VOL+
        "osascript", "-e",
        "set volume output volume (output volume of (get volume settings) + 5)",
    ],
    "15": [  # VOL-
        "osascript", "-e",
        "set volume output volume (output volume of (get volume settings) - 5)",
    ],
    "40": [  # Play / Pause (>||)
        "osascript", "-e",
        'tell application "System Events" to key code 49',
    ],
    "43": [  # Fast Forward (>>|)
        "osascript", "-e",
        'tell application "System Events" to key code 124',
    ],
    "44": [  # Rewind (|<<)
        "osascript", "-e",
        'tell application "System Events" to key code 123',
    ],

    # Unmapped buttons (available for future actions)
    "45": [    # Power: Close Firefox and Sleep Mac
        "osascript", "-e",
        'tell application "Firefox" to quit',
        "-e", 'delay 1',
        "-e", 'tell application "System Events" to sleep',
    ],
    "47": [    # FUNC/STOP: Firefox Netflix Fullscreen
        "osascript", "-e",
        'tell application "Firefox" to activate',
        "-e", 'open location "https://www.netflix.com"',
        "-e", 'delay 2',
        "-e", 'tell application "System Events" to keystroke "f" using {command down, control down}',
    ],
    "7": [     # Down Arrow: Navigate Down
        "osascript", "-e",
        'tell application "System Events" to key code 125',
    ],
    "9": [     # Up Arrow: Navigate Up
        "osascript", "-e",
        'tell application "System Events" to key code 126',
    ],
    "16": [],  # 0
    "19": [    # EQ: Fullscreen Toggle (F)
        "osascript", "-e",
        'tell application "System Events" to keystroke "f"',
    ],
    "D": [     # ST/REPT: Back/Exit (Escape)
        "osascript", "-e",
        'tell application "System Events" to key code 53',
    ],
    "C": [     # 1: Select/Enter
        "osascript", "-e",
        'tell application "System Events" to key code 36',
    ],
    "18": [],  # 2
    "5E": [],  # 3
    "8": [],   # 4
    "1C": [],  # 5
    "5A": [],  # 6
    "42": [],  # 7
    "52": [],  # 8
    "4A": [],  # 9
}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("mac-arduino-bridge")

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def detect_serial_port() -> str:
    """Auto-detect the first Arduino Uno attached via USB."""
    for port_info in serial.tools.list_ports.comports():
        desc = (port_info.description or "").lower()
        mfr = (port_info.manufacturer or "").lower()
        if "arduino" in desc or "arduino" in mfr or "usbmodem" in port_info.device:
            log.info("Detected Arduino on %s (%s)", port_info.device, port_info.description)
            return port_info.device
    log.error("No Arduino found — check the USB cable and run `arduino-cli board list`.")
    sys.exit(1)


def get_mac_cpu_temp() -> float:
    """Return the Mac CPU temperature in °C via ``osx-cpu-temp``."""
    try:
        result = subprocess.run(
            ["osx-cpu-temp"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        return float(result.stdout.strip().replace("°C", ""))
    except FileNotFoundError:
        log.error("osx-cpu-temp not found — install with: brew install osx-cpu-temp")
        return 0.0
    except (ValueError, subprocess.TimeoutExpired) as exc:
        log.warning("Failed to read Mac CPU temp: %s", exc)
        return 0.0


def init_csv(path: Path) -> None:
    """Write the CSV header only when the file does not yet exist or is empty."""
    if not path.exists() or path.stat().st_size == 0:
        with path.open("w", newline="") as fh:
            csv.writer(fh).writerow(CSV_COLUMNS)
        log.info("Initialised CSV at %s", path)


def log_to_csv(room_temp: float, room_hum: float, mac_temp: float) -> None:
    """Append a single telemetry row to the CSV file."""
    with CSV_FILE.open("a", newline="") as fh:
        csv.writer(fh).writerow([
            datetime.now(tz=timezone.utc).isoformat(),
            round(room_temp, 1),
            round(room_hum, 1),
            round(mac_temp, 1),
        ])


def handle_ir_line(payload: str) -> None:
    """Dispatch a macOS action if *payload* matches a known IR hex code."""
    code = payload.strip()
    action = IR_ACTIONS.get(code)
    if action is None:
        log.debug("Unknown IR code: %s", code)
        return
    log.info("IR %s → %s", code, " ".join(action[:3]))
    try:
        subprocess.run(action, timeout=5, check=False)
    except subprocess.TimeoutExpired:
        log.warning("Action for IR code %s timed out", code)


def handle_dht_line(payload: str) -> tuple[float, float]:
    """Parse ``temp,humidity`` from a DHT serial line and return the values."""
    try:
        temp_s, hum_s = payload.split(",", maxsplit=1)
        return float(temp_s), float(hum_s)
    except (ValueError, IndexError) as exc:
        log.warning("Malformed DHT payload %r: %s", payload, exc)
        return 0.0, 0.0


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------

_running = True


def _shutdown(signum: int, _frame: FrameType | None) -> None:
    global _running
    log.info("Received signal %s — shutting down …", signal.Signals(signum).name)
    _running = False


def main() -> None:
    """Entry-point: open serial, run the read/send loop, log telemetry."""
    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    port = os.environ.get("ARDUINO_PORT") or detect_serial_port()
    init_csv(CSV_FILE)

    ser = serial.Serial(port, BAUD_RATE, timeout=1)
    log.info("Serial open on %s @ %d baud", port, BAUD_RATE)
    time.sleep(2)  # Wait for Arduino to reset after connection

    last_send: float = 0.0
    room_temp: float = 0.0
    room_hum: float = 0.0

    try:
        while _running:
            # --- Read from Arduino ---
            if ser.in_waiting > 0:
                try:
                    line = ser.readline().decode("utf-8", errors="replace").strip()
                except serial.SerialException as exc:
                    log.error("Serial read error: %s", exc)
                    break

                if line.startswith("IR:"):
                    handle_ir_line(line[3:])
                elif line.startswith("DHT:"):
                    room_temp, room_hum = handle_dht_line(line[4:])

            # --- Send Mac CPU temp & log telemetry ---
            now = time.monotonic()
            if now - last_send >= SEND_INTERVAL_S:
                mac_temp = get_mac_cpu_temp()
                try:
                    ser.write(f"MAC:{mac_temp}\n".encode("utf-8"))
                except serial.SerialException as exc:
                    log.error("Serial write error: %s", exc)
                    break

                log_to_csv(room_temp, room_hum, mac_temp)
                log.info(
                    "Room %.1f °C  Hum %.0f %%  Mac %.1f °C",
                    room_temp, room_hum, mac_temp,
                )
                last_send = now

            time.sleep(0.05)  # Avoid busy-waiting
    finally:
        ser.close()
        log.info("Serial closed. Goodbye.")


if __name__ == "__main__":
    main()