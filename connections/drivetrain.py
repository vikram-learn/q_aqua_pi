import serial
import time

class Drivetrain:
    def __init__(self, port='/dev/serial0', baudrate=115200):
        self.esp32 = None
        try:
            self.esp32 = serial.Serial(port, baudrate, timeout=1)
            time.sleep(1) # Allow ESP32 time to initialize serial buffer
            print(f"[DRIVETRAIN] Link Established on {port}.")
        except Exception as e:
            print(f"[DRIVETRAIN WARNING] Link Failed on {port}: {e}")

    def send_command(self, cmd):
        """Sends a single character command (W, A, S, D, X) to the ESP32."""
        if self.esp32 and self.esp32.is_open:
            try:
                command_str = str(cmd).upper()
                self.esp32.write(command_str.encode())
                return True
            except Exception as e:
                print(f"[DRIVETRAIN ERROR] Failed to send {cmd}: {e}")
                return False
        return False