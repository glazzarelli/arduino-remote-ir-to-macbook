# Mac-Arduino Bridge

Bidirectional serial link between a **MacBook Air 2019** and an **Elegoo Uno R3**, turning a Samsung TV remote into a Mac controller while monitoring temperatures and room climate.

## Features

| # | Feature | Description |
|---|---------|-------------|
| 1 | **IR Remote → Mac Actions** | Samsung TV remote signals are captured by the IR receiver, sent over serial, and mapped to macOS actions (volume up/down, Spotify play/pause) via `osascript`. |
| 2 | **CPU Temp → LEDs** | Mac CPU temperature is read every 5 s and sent to the Arduino. Three LEDs indicate status: green (< 60 °C), yellow (60–80 °C), red (≥ 80 °C). |
| 3 | **CPU Temp → LCD** | The same temperature is shown on the second line of a 16×2 I2C LCD. |
| 4 | **Room Climate → LCD** | A DHT11 sensor reads room temperature and humidity every 3 s and displays them on the first line of the LCD. |
| 5 | **Telemetry Logging** | All readings are appended to `telemetry_data.csv` (timestamps in UTC ISO-8601). |

## Hardware

| Component | Arduino Pin | Notes |
|-----------|-------------|-------|
| IR Receiver (VS1838B) | D11 | Data pin |
| DHT11 Temp/Humidity | D2 | Data pin |
| LCD 1602 I2C (PCF8574) | A4 (SDA), A5 (SCL) | Address `0x27` |
| Green LED + 220 Ω resistor | D5 | CPU temp < 60 °C |
| Yellow LED + 220 Ω resistor | D6 | CPU temp 60–80 °C |
| Red LED + 220 Ω resistor | D7 | CPU temp ≥ 80 °C |

A Wokwi simulation diagram is available in `diagram.json`.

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

```bash
cd arduino
chmod +x flash.sh
./flash.sh
```

Or manually:

```bash
arduino-cli lib install "IRremote@4.4.1" "DHT sensor library@1.4.6" \
  "Adafruit Unified Sensor@1.1.14" "LiquidCrystal I2C@1.1.2"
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

## Serial Protocol

| Direction | Format | Example |
|-----------|--------|---------|
| Arduino → Mac | `IR:<hex>\n` | `IR:12` |
| Arduino → Mac | `DHT:<temp>,<hum>\n` | `DHT:23.5,48.0` |
| Mac → Arduino | `MAC:<temp>\n` | `MAC:55.2` |

## IR Remote Mapping

| IR Hex Code | Action |
|-------------|--------|
| `12` | Volume Up (+10) |
| `13` | Volume Down (−10) |
| `14` | Spotify Play/Pause |

To discover your remote's codes, open the serial monitor at 9600 baud and press buttons — the Arduino prints `IR:<hex>` for each press.

## CSV Format

`telemetry_data.csv` uses comma-separated values with a header row:

```
timestamp,room_temp_c,room_humidity_pct,mac_cpu_temp_c
2026-02-26T22:08:12.835132+00:00,23.5,48.0,55.2
```

## Project Structure

```
mac-arduino-bridge/
├── main.py              # Python bridge daemon
├── pyproject.toml       # Project metadata & dependencies
├── telemetry_data.csv   # Logged telemetry (auto-created)
├── diagram.json         # Wokwi circuit diagram
├── README.md
└── arduino/
    ├── arduino.ino      # Elegoo Uno R3 firmware
    ├── flash.sh         # One-command compile + upload
    └── sketch.yaml      # arduino-cli sketch config
```

## License

MIT
