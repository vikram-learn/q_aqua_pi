import time
import threading
from dataclasses import dataclass, field
import qwiic_as7265x

@dataclass
class SpectrometerData:
    connected: bool = False
    timestamp: float = 0.0
    # The 18 optical bands across the UV, Visible, and IR spectrum
    channels: dict = field(default_factory=lambda: {
        'A': 0.0, 'B': 0.0, 'C': 0.0, 'D': 0.0, 'E': 0.0, 'F': 0.0,  # AS72651 (NIR)
        'G': 0.0, 'H': 0.0, 'I': 0.0, 'J': 0.0, 'K': 0.0, 'L': 0.0,  # AS72652 (Visible)
        'R': 0.0, 'S': 0.0, 'T': 0.0, 'U': 0.0, 'V': 0.0, 'W': 0.0   # AS72653 (UV)
    })

class Spectrometer:
    def __init__(self):
        self.sensor = None
        self.data = SpectrometerData()
        self.lock = threading.Lock()
        self.running = False

        print("[SCIENCE] Initializing Spectrometer Payload...")
        if self._connect():
            self._start_polling_thread()

    def _connect(self) -> bool:
        try:
            self.sensor = qwiic_as7265x.QwiicAS7265x()
            if self.sensor.begin():
                # Turn off the onboard indicator LEDs to save power
                self.sensor.disable_indicator()
                
                with self.lock:
                    self.data.connected = True
                print("[SCIENCE] AS7265x Triad Array Online.")
                return True
            else:
                print("[SCIENCE WARNING] Spectrometer not found on I2C bus.")
                return False
        except Exception as e:
            print(f"[SCIENCE ERROR] Initialization failed: {e}")
            return False

    def _start_polling_thread(self):
        self.running = True
        self.thread = threading.Thread(target=self._update_loop, daemon=True)
        self.thread.start()

    def _update_loop(self):
        """Continuously pulls optical data in the background."""
        while self.running:
            try:
                # Trigger all three sensors to take a reading
                self.sensor.take_measurements()
                
                with self.lock:
                    # SparkFun Python library requires lowercase method names
                    self.data.channels['A'] = self.sensor.get_calibrated_a()
                    self.data.channels['B'] = self.sensor.get_calibrated_b()
                    self.data.channels['C'] = self.sensor.get_calibrated_c()
                    self.data.channels['D'] = self.sensor.get_calibrated_d()
                    self.data.channels['E'] = self.sensor.get_calibrated_e()
                    self.data.channels['F'] = self.sensor.get_calibrated_f()
                    
                    self.data.channels['G'] = self.sensor.get_calibrated_g()
                    self.data.channels['H'] = self.sensor.get_calibrated_h()
                    self.data.channels['I'] = self.sensor.get_calibrated_i()
                    self.data.channels['J'] = self.sensor.get_calibrated_j()
                    self.data.channels['K'] = self.sensor.get_calibrated_k()
                    self.data.channels['L'] = self.sensor.get_calibrated_l()
                    
                    self.data.channels['R'] = self.sensor.get_calibrated_r()
                    self.data.channels['S'] = self.sensor.get_calibrated_s()
                    self.data.channels['T'] = self.sensor.get_calibrated_t()
                    self.data.channels['U'] = self.sensor.get_calibrated_u()
                    self.data.channels['V'] = self.sensor.get_calibrated_v()
                    self.data.channels['W'] = self.sensor.get_calibrated_w()
                    
                    self.data.timestamp = time.time()
                    self.data.connected = True  # Ensure the flag stays true if successful
                    
            except Exception as e:
                # If a read fails, print the exact error to the terminal instead of failing silently
                print(f"[SCIENCE WARNING] Background read dropped: {e}")
                with self.lock:
                    self.data.connected = False
                time.sleep(1) # Wait before retry if sensor drops
                
            time.sleep(0.5) # Read twice per second

    def get_data(self) -> dict:
        """Thread-safe export for the Flask API."""
        with self.lock:
            if not self.data.connected:
                return {"error": "Spectrometer offline"}
            return {
                "timestamp": round(self.data.timestamp, 2),
                "frequencies": self.data.channels
            }

    def shutdown(self):
        self.running = False
        print("[SCIENCE] Spectrometer Module Offline.")