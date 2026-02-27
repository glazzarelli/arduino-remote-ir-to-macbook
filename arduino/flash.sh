#!/bin/bash
#
# flash.sh — Compile and upload the Arduino sketch to an Elegoo Uno R3.
#
# Prerequisites:
#   brew install arduino-cli
#   arduino-cli core install arduino:avr
#
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
FQBN="arduino:avr:uno"

# Auto-detect port (look for typical Arduino/CH340 USB names)
PORT=$(arduino-cli board list --format json 2>/dev/null \
  | python3 -c "
import sys, json
boards = json.load(sys.stdin).get('detected_ports', [])
for b in boards:
    port = b.get('port', {})
    addr = port.get('address', '')
    for m in b.get('matching_boards', []):
        if 'uno' in m.get('name', '').lower() or 'arduino' in m.get('name', '').lower():
            print(addr)
            sys.exit(0)
    if 'usbmodem' in addr or 'usbserial' in addr or 'cu.wch' in addr:
        print(addr)
        sys.exit(0)
" 2>/dev/null || true)

if [ -z "$PORT" ]; then
    echo "❌ Error: Arduino Uno not found. Check the USB cable."
    echo "   Run 'arduino-cli board list' to troubleshoot."
    exit 1
fi

echo "🔌 Port: $PORT"

# 1. Install required libraries
echo "📦 Installing libraries..."
arduino-cli lib install "IRremote@4.4.1"
arduino-cli lib install "DHT sensor library@1.4.6"
arduino-cli lib install "Adafruit Unified Sensor@1.1.14"
arduino-cli lib install "LiquidCrystal I2C@1.1.2"

# 2. Compile
echo "🔨 Compiling..."
arduino-cli compile --fqbn "$FQBN" "$SCRIPT_DIR"

# 3. Upload
echo "📤 Uploading to ${PORT}..."
arduino-cli upload --fqbn "$FQBN" -p "$PORT" "$SCRIPT_DIR"

echo "✅ Done! Sketch flashed successfully."