import serial
import time
import subprocess
import csv
from datetime import datetime

# Configure your specific Serial port (check Arduino IDE -> Tools -> Port)
SERIAL_PORT = '/dev/cu.usbmodem14201' 
BAUD_RATE = 9600
CSV_FILE = 'telemetry_data.csv'

# Map your Samsung TV remote IR HEX codes to Mac actions
# Use 'osascript' to trigger macOS AppleScripts
IR_ACTIONS = {
    "12": ["osascript", "-e", "set volume output volume (output volume of (get volume settings) + 10)"], # Vol Up
    "13": ["osascript", "-e", "set volume output volume (output volume of (get volume settings) - 10)"], # Vol Down
    "14": ["osascript", "-e", "tell application \"Spotify\" to playpause"] # Play/Pause
}

def get_mac_cpu_temp():
    try:
        # Calls the CLI tool and parses output (e.g., "55.2°C")
        result = subprocess.run(['osx-cpu-temp'], capture_output=True, text=True)
        temp_str = result.stdout.strip().replace('°C', '')
        return float(temp_str)
    except Exception as e:
        print(f"Error reading Mac temp: {e}")
        return 0.0

def log_to_csv(room_t, room_h, mac_t):
    with open(CSV_FILE, mode='a', newline='') as file:
        writer = csv.writer(file)
        writer.writerow([datetime.now().isoformat(), room_t, room_h, mac_t])

def main():
    ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
    time.sleep(2) # Give Arduino time to reset on connection
    
    last_temp_check = 0
    room_temp = 0.0
    room_hum = 0.0
    
    # Initialize CSV header if needed
    with open(CSV_FILE, mode='a', newline='') as file:
        csv.writer(file).writerow(["Timestamp", "Room_Temp_C", "Room_Humidity_%", "Mac_CPU_Temp_C"])

    try:
        while True:
            # 1. Read Serial from Arduino
            if ser.in_waiting > 0:
                line = ser.readline().decode('utf-8').strip()
                
                if line.startswith("IR:"):
                    code = line.split(":")[1]
                    if code in IR_ACTIONS:
                        print(f"Executing action for IR code: {code}")
                        subprocess.run(IR_ACTIONS[code])
                
                elif line.startswith("DHT:"):
                    parts = line.split(":")[1].split(",")
                    room_temp = float(parts[0])
                    room_hum = float(parts[1])

            # 2. Send Mac CPU Temp to Arduino every 5 seconds & Log to CSV
            current_time = time.time()
            if current_time - last_temp_check > 5:
                mac_temp = get_mac_cpu_temp()
                
                # Send to Arduino
                ser.write(f"MAC:{mac_temp}\n".encode('utf-8'))
                
                # Save historical data to open format
                log_to_csv(room_temp, room_hum, mac_temp)
                
                print(f"Logged -> Room: {room_temp}C, Hum: {room_hum}%, Mac: {mac_temp}C")
                last_temp_check = current_time

    except KeyboardInterrupt:
        print("Daemon stopped.")
        ser.close()

if __name__ == "__main__":
    main()