import serial
import serial.tools.list_ports
import sys
import time

def detect_serial_port():
    for port_info in serial.tools.list_ports.comports():
        if "arduino" in (port_info.description or "").lower() or "usbmodem" in port_info.device:
            return port_info.device
    return None

def main():
    port = detect_serial_port()
    if not port:
        print("Error: No Arduino found.")
        sys.exit(1)

    ser = serial.Serial(port, 9600, timeout=1)
    time.sleep(2)
    print(f"Connected to {port}. Ready to record IR codes.\n")

    buttons = [
        "Power", "VOL+", "FUNC/STOP",
        "Rewind (|<<)", "Play/Pause (>||)", "Fast Forward (>>|)",
        "Down Arrow", "VOL-", "Up Arrow",
        "0", "EQ", "ST/REPT",
        "1", "2", "3",
        "4", "5", "6",
        "7", "8", "9"
    ]

    mappings = {}

    print("--- IR Code Recorder ---")
    print("For each button, press it once on the remote and wait for the code to be captured.")
    print("If you want to skip a button, press Enter without pressing a remote button.")
    print("------------------------\n")

    try:
        for btn in buttons:
            print(f"Action: Press [{btn}] now...")
            ser.reset_input_buffer()
            code = None
            
            while code is None:
                if ser.in_waiting > 0:
                    line = ser.readline().decode("utf-8", errors="replace").strip()
                    if line.startswith("IR:"):
                        code = line[3:]
                        print(f"  Captured code: {code}")
                        mappings[btn] = code
                        # Small delay to avoid double capture from the same press
                        time.sleep(0.5)
                        break
                time.sleep(0.1)
        
        print("\n--- Summary of Captured Mappings ---")
        for btn, code in mappings.items():
            print(f"\"{code}\": [ # {btn}]")
            
    except KeyboardInterrupt:
        print("\nRecording stopped.")
    finally:
        ser.close()

if __name__ == "__main__":
    main()
