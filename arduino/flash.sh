#!/bin/bash

# Configuration
FQBN="arduino:avr:uno"
PORT=$(arduino-cli board list | grep "usb" | awk '{print $1}')

if [ -z "$PORT" ]; then
    echo "❌ Error: Arduino Uno not found. Check cable."
    exit 1
fi

echo "🚀 Using Port: $PORT"

# 1. Sync Dependencies (Like 'npm install' or 'uv sync')
# This uses the sketch.yaml to install libs into a local cache
echo "📦 Installing/Updating libraries..."
arduino-cli lib install --config-file sketch.yaml

# 2. Compile
echo "🔨 Compiling..."
arduino-cli compile --fqbn $FQBN --library .

# 3. Upload
if [ $? -eq 0 ]; then
    echo "📤 Uploading to $FQBN..."
    arduino-cli upload -p $PORT --fqbn $FQBN
    echo "✅ Success!"
else
    echo "❌ Compilation failed."
fi