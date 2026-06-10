import serial
import time

# Open the LoRa USB pipeline on the Pi
try:
    lora = serial.Serial('/dev/ttyUSB0', baudrate=9600, timeout=1)
    print("[RADIO] Vessel Node LoRa Transmitter Online.")
except Exception as e:
    print(f"[ERROR] Could not open radio port: {e}")
    exit()

try:
    packet_count = 1
    while True:
        payload = f"Q-GUARDIAN_TELEMETRY_PACKET_{packet_count}: [MOTORS: IDLE] [IMU: STABLE]\n"
        lora.write(payload.encode('utf-8'))
        print(f"Broadcasting: {payload.strip()}")
        
        packet_count += 1
        time.sleep(2)  
        
except KeyboardInterrupt:
    lora.close()
    print("\n[RADIO] Transmitter Offline.")