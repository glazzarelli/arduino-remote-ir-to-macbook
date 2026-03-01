# Mac-Arduino Bridge

Bidirectional serial link between a **MacBook Air 2019** and an **Elegoo Uno R3**, turning an **Elegoo Mini IR Remote** into a Mac controller while monitoring temperatures and room climate.

## Features

1. **IR Remote → Mac Actions**: Elegoo Mini IR remote signals are captured by the IR receiver, sent over serial, and mapped to macOS actions (volume, media playback, navigation, window management) via `osascript`.
2. **CPU Temp → LEDs**: Mac CPU temperature is read every 5 s via `osx-cpu-temp` and sent to the Arduino. Three LEDs indicate status: green (< 50 °C), yellow (50–65 °C), red (≥ 65 °C).
3. **Room Climate Sensing**: A DHT11 sensor reads room temperature and humidity every 3 s and sends them over serial.
4. **Telemetry Logging**: All readings are appended to `telemetry_data.csv` with UTC ISO-8601 timestamps.

## Hardware

| Component                         | Arduino Pin | Notes                |
|-----------------------------------|-------------|----------------------|
| IR Receiver (VS1838B / TSOP17xx)  | D11         | Data pin             |
| DHT11 Temp/Humidity               | D2          | Data pin             |
| Green LED + 220 Ω resistor        | D5          | CPU temp < 50 °C     |
| Yellow LED + 220 Ω resistor       | D6          | CPU temp 50–65 °C    |
| Red LED + 220 Ω resistor          | D7          | CPU temp ≥ 65 °C     |

A KiCad schematic is available in the `kicad/` directory (see [KiCad Schematic](#kicad-schematic) below).

## Prerequisites

- **macOS** (tested on MacBook Air 2019)
- **Python ≥ 3.11**
- [uv](https://github.com/astral-sh/uv) (Python package manager)
- [arduino-cli](https://arduino.github.io/arduino-cli/)
- [osx-cpu-temp](https://github.com/lavoiesl/osx-cpu-temp)

```bash
brew install arduino-cli osx-cpu-temp
arduino-cli core install arduino:avr
```

## Setup

### 1. Flash the Arduino

The `flash.sh` script auto-detects the port, installs the required libraries, compiles, and uploads in one step:

```bash
cd arduino
chmod +x flash.sh
./flash.sh
```

Or manually:

```bash
arduino-cli lib install "IRremote@4.4.1" "DHT sensor library@1.4.6" \
  "Adafruit Unified Sensor@1.1.14"
arduino-cli compile --fqbn arduino:avr:uno arduino/
arduino-cli upload  --fqbn arduino:avr:uno -p /dev/cu.usbmodem14201 arduino/
```

### 2. Run the Python bridge

```bash
uv sync
uv run python main.py
```

The serial port is auto-detected. To override:

```bash
ARDUINO_PORT=/dev/cu.usbmodem14201 uv run python main.py
```

Alternatively, use the installed script entry-point:

```bash
uv run mac-arduino-bridge
```

## Serial Protocol

| Direction        | Format                 | Example         | Description                                 |
|------------------|------------------------|-----------------|---------------------------------------------|
| Arduino → Mac    | `IR:<HEX>\n`           | `IR:46`         | IR remote button code (hexadecimal)         |
| Arduino → Mac    | `DHT:<temp>,<hum>\n`   | `DHT:23.5,48.0` | Room temperature (°C) and humidity (%)      |
| Mac → Arduino    | `MAC:<temp>\n`         | `MAC:55.2`      | Mac CPU temperature (°C)                    |

IR command values are printed as uppercase hexadecimal by the Arduino firmware (`Serial.println(..., HEX)`).

## IR Remote Mapping

The remote is the **Elegoo Mini IR Remote** included with Elegoo starter kits. All 21 buttons are mapped:

| IR Hex | Button Label        | macOS Action                        |
|--------|---------------------|-------------------------------------|
| `46`   | VOL+                | Volume +5                           |
| `15`   | VOL-                | Volume −5                           |
| `40`   | Play/Pause (`>||`)  | Space key (play/pause)              |
| `43`   | Fast Forward (`>>|`)| Right Arrow key                     |
| `44`   | Rewind (`|<<`)      | Left Arrow key                      |
| `45`   | Power               | Quit Firefox, then sleep Mac        |
| `47`   | FUNC/STOP           | Open Netflix in Firefox fullscreen  |
| `9`    | Up Arrow            | Up Arrow key                        |
| `7`    | Down Arrow          | Down Arrow key                      |
| `19`   | EQ                  | Toggle fullscreen (`f`)             |
| `D`    | ST/REPT             | Escape key                          |
| `C`    | 1                   | Return/Enter key                    |
| `16`   | 0                   | *(unmapped)*                        |
| `18`   | 2                   | *(unmapped)*                        |
| `5E`   | 3                   | *(unmapped)*                        |
| `8`    | 4                   | *(unmapped)*                        |
| `1C`   | 5                   | *(unmapped)*                        |
| `5A`   | 6                   | *(unmapped)*                        |
| `42`   | 7                   | *(unmapped)*                        |
| `52`   | 8                   | *(unmapped)*                        |
| `4A`   | 9                   | *(unmapped)*                        |

### Discovering Your Remote's Codes

If your remote produces different codes, use the bundled recorder utility:

```bash
uv run python recorder.py
```

Follow the on-screen prompts — press each button once and the script captures the hex code from the Arduino's serial output and prints a ready-to-paste mapping dict at the end.

## CSV Format

`telemetry_data.csv` is auto-created on first run and appended on every telemetry cycle (every 5 s):

```
timestamp,room_temp_c,room_humidity_pct,mac_cpu_temp_c
2026-02-26T22:08:12.835132+00:00,23.5,48.0,55.2
```

## KiCad Schematic

The `kicad/` directory contains a programmatically generated schematic of the full circuit.

| File                         | Purpose                                                               |
|------------------------------|-----------------------------------------------------------------------|
| `circuit.kicad_sch`          | KiCad 6+ schematic source                                             |
| `generate-kicad-schematic.py`| Python script that generates `circuit.kicad_sch` via `kicad-sch-api`  |
| `export-kicad-to-svg.sh`     | Exports the schematic to SVG using `kicad-cli`                        |

Re-generate the schematic:

```bash
uv run python kicad/generate-kicad-schematic.py
```

Export to SVG (requires KiCad CLI installed):

```bash
cd kicad
./export-kicad-to-svg.sh
```

## Project Structure

```
mac-arduino-bridge/
├── main.py                    # Python bridge daemon
├── recorder.py                # Interactive IR code recorder utility
├── pyproject.toml             # Project metadata & dependencies (uv / PEP 517)
├── telemetry_data.csv         # Logged telemetry (auto-created on first run)
├── README.md
├── arduino/
│   ├── arduino.ino            # Elegoo Uno R3 firmware
│   ├── flash.sh               # One-command install + compile + upload
│   └── sketch.yaml            # arduino-cli sketch config (FQBN: arduino:avr:uno)
└── kicad/
    ├── circuit.kicad_sch      # KiCad schematic source
    ├── generate-kicad-schematic.py  # Schematic generator (kicad-sch-api)
    └── export-kicad-to-svg.sh # SVG export via kicad-cli
```

## Dependencies

Python packages (managed by `uv`, declared in `pyproject.toml`):

| Package         | Version  | Purpose                                   |
|-----------------|----------|-------------------------------------------|
| `pyserial`      | ≥ 3.5    | Serial communication with Arduino         |
| `kicad-sch-api` | ≥ 0.5.6  | Programmatic KiCad schematic generation   |

Arduino libraries (installed by `flash.sh`):

| Library                  | Version |
|--------------------------|---------|
| IRremote                 | 4.4.1   |
| DHT sensor library       | 1.4.6   |
| Adafruit Unified Sensor  | 1.1.14  |

## License

MIT
