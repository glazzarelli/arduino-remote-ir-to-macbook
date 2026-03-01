"""Mac-Arduino Bridge: bidirectional serial link between macOS and an Elegoo Uno R3.

Features:
  - Maps Elegoo Mini IR remote codes to macOS actions (volume, media controls)
  - Sends Mac CPU temperature to the Arduino for LED display
  - Receives room temperature/humidity from a DHT11 sensor
  - Logs all telemetry to CSV for historical analysis

This version uses asyncio for non-blocking IR command execution,
ensuring fast response times even with rapid button presses.
"""

from __future__ import annotations

import asyncio
import csv
import logging
import os
import signal
import sys
from datetime import datetime, timezone
from pathlib import Path

import serial
import serial.tools.list_ports
import serial_asyncio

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


async def get_mac_cpu_temp() -> float:
    """Return the Mac CPU temperature in °C via ``osx-cpu-temp``."""
    try:
        proc = await asyncio.create_subprocess_exec(
            "osx-cpu-temp",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=5.0)
        return float(stdout.decode().strip().replace("°C", ""))
    except FileNotFoundError:
        log.error("osx-cpu-temp not found — install with: brew install osx-cpu-temp")
        return 0.0
    except (ValueError, asyncio.TimeoutError) as exc:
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


async def handle_ir_action(code: str, action: list[str]) -> None:
    """Execute a macOS action asynchronously without blocking."""
    if not action:  # Empty action list means unmapped button
        return
    
    log.info("IR %s → %s", code, " ".join(action[:3]))
    try:
        proc = await asyncio.create_subprocess_exec(
            *action,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        await asyncio.wait_for(proc.wait(), timeout=5.0)
    except asyncio.TimeoutError:
        log.warning("Action for IR code %s timed out", code)
    except Exception as exc:
        log.warning("Action for IR code %s failed: %s", code, exc)


def handle_dht_line(payload: str) -> tuple[float, float]:
    """Parse ``temp,humidity`` from a DHT serial line and return the values."""
    try:
        temp_s, hum_s = payload.split(",", maxsplit=1)
        return float(temp_s), float(hum_s)
    except (ValueError, IndexError) as exc:
        log.warning("Malformed DHT payload %r: %s", payload, exc)
        return 0.0, 0.0


# ---------------------------------------------------------------------------
# Asyncio Coroutines
# ---------------------------------------------------------------------------


async def serial_reader(reader: asyncio.StreamReader, room_state: dict) -> None:
    """Read lines from Arduino and dispatch IR actions or update room state."""
    while True:
        try:
            line_bytes = await reader.readline()
            if not line_bytes:
                break
            
            line = line_bytes.decode("utf-8", errors="replace").strip()
            
            if line.startswith("IR:"):
                code = line[3:].strip()
                action = IR_ACTIONS.get(code)
                if action is None:
                    log.debug("Unknown IR code: %s", code)
                else:
                    # Fire and forget - don't await, run concurrently
                    asyncio.create_task(handle_ir_action(code, action))
            
            elif line.startswith("DHT:"):
                room_temp, room_hum = handle_dht_line(line[4:])
                room_state["temp"] = room_temp
                room_state["hum"] = room_hum
        
        except Exception as exc:
            log.error("Serial reader error: %s", exc)
            break


async def telemetry_sender(writer: asyncio.StreamWriter, room_state: dict) -> None:
    """Periodically send Mac CPU temp to Arduino and log telemetry."""
    while True:
        try:
            mac_temp = await get_mac_cpu_temp()
            
            # Send to Arduino
            writer.write(f"MAC:{mac_temp}\n".encode("utf-8"))
            await writer.drain()
            
            # Log to CSV
            room_temp = room_state.get("temp", 0.0)
            room_hum = room_state.get("hum", 0.0)
            log_to_csv(room_temp, room_hum, mac_temp)
            log.info(
                "Room %.1f °C  Hum %.0f %%  Mac %.1f °C",
                room_temp, room_hum, mac_temp,
            )
            
            await asyncio.sleep(SEND_INTERVAL_S)
        
        except Exception as exc:
            log.error("Telemetry sender error: %s", exc)
            break


async def async_main() -> None:
    """Main async entry point: open serial and run concurrent tasks."""
    port = os.environ.get("ARDUINO_PORT") or detect_serial_port()
    init_csv(CSV_FILE)
    
    # Open serial connection
    reader, writer = await serial_asyncio.open_serial_connection(url=port, baudrate=BAUD_RATE)
    log.info("Serial open on %s @ %d baud", port, BAUD_RATE)
    
    # Wait for Arduino reset
    await asyncio.sleep(2.0)
    
    # Shared state for room temp/humidity
    room_state: dict[str, float] = {"temp": 0.0, "hum": 0.0}
    
    # Run both coroutines concurrently
    try:
        await asyncio.gather(
            serial_reader(reader, room_state),
            telemetry_sender(writer, room_state),
        )
    except KeyboardInterrupt:
        log.info("Received interrupt — shutting down …")
    finally:
        writer.close()
        await writer.wait_closed()
        log.info("Serial closed. Goodbye.")


def main() -> None:
    """Entry-point: run the async event loop."""
    try:
        asyncio.run(async_main())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()