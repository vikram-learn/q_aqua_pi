import time
import math
import threading
from dataclasses import dataclass
from smbus2 import SMBus

@dataclass
class OrientationData:
    """Thread-safe dataclass for exporting orientation and raw telemetry."""
    connected: bool = False
    sensor_type: str = "Unknown"
    roll: float = 0.0
    pitch: float = 0.0
    yaw: float = 0.0      # Note: Yaw drifts without a magnetometer, tracks relative rotation
    accel_x: float = 0.0
    accel_y: float = 0.0
    accel_z: float = 0.0
    gyro_x: float = 0.0
    gyro_y: float = 0.0
    gyro_z: float = 0.0
    timestamp: float = 0.0

class IMU:
    # --- Register Definitions ---
    PWR_MGMT_1   = 0x6B
    WHO_AM_I     = 0x75
    ACCEL_XOUT_H = 0x3B
    GYRO_CONFIG  = 0x1B
    ACCEL_CONFIG = 0x1C

    # --- Sensor Identifiers (WHO_AM_I values) ---
    SENSORS = {
        0x68: "MPU6050",
        0x70: "MPU6500",
        0x71: "MPU9250",
        0x73: "MPU9250"
    }

    def __init__(self, bus_num=1, address=0x68):
        self.bus_num = bus_num
        self.address = address
        self.bus = None
        
        # State and Data
        self.data = OrientationData()
        self.lock = threading.Lock()
        self.running = False
        
        # Calibration Offsets
        self.gyro_offset_x = 0.0
        self.gyro_offset_y = 0.0
        self.gyro_offset_z = 0.0
        
        # Filter Configuration (Complementary Filter)
        self.alpha = 0.96  # 96% Gyro (short-term precision), 4% Accel (long-term stability)
        self.last_update_time = 0.0

        print("[NAV] Initializing Production IMU Module...")
        if self._connect_and_detect():
            self._calibrate()
            self._start_polling_thread()

    def _connect_and_detect(self) -> bool:
        """Establishes I2C link, wakes sensor, and identifies the silicon."""
        try:
            self.bus = SMBus(self.bus_num)
            
            # Wake up the sensor (clear sleep bit)
            self.bus.write_byte_data(self.address, self.PWR_MGMT_1, 0x00)
            time.sleep(0.1)
            
            # Auto-Detect Sensor Type
            who_am_i = self.bus.read_byte_data(self.address, self.WHO_AM_I)
            sensor_name = self.SENSORS.get(who_am_i, f"Unknown (0x{who_am_i:02X})")
            
            with self.lock:
                self.data.connected = True
                self.data.sensor_type = sensor_name
                
            print(f"[NAV] Hardware Link Established. Detected: {sensor_name}")
            return True
            
        except Exception as e:
            print(f"[NAV ERROR] Hardware Link Failed: {e}")
            with self.lock:
                self.data.connected = False
            return False

    def _calibrate(self, samples=500):
        """Calculates internal gyroscope bias to prevent drift."""
        print("[NAV] Calibrating Gyroscope. Keep vessel perfectly still...")
        gx_sum = gy_sum = gz_sum = 0.0
        
        try:
            for _ in range(samples):
                _, _, _, gx, gy, gz = self._read_raw_sensors()
                gx_sum += gx
                gy_sum += gy
                gz_sum += gz
                time.sleep(0.002)
                
            self.gyro_offset_x = gx_sum / samples
            self.gyro_offset_y = gy_sum / samples
            self.gyro_offset_z = gz_sum / samples
            print("[NAV] Calibration Complete.")
            
        except Exception as e:
            print(f"[NAV WARNING] Calibration interrupted: {e}")

    def _read_raw_sensors(self):
        """Pulls 14 bytes in a single block read for speed and safety."""
        # Returns: ax, ay, az, gx, gy, gz
        try:
            # Block read starting from ACCEL_XOUT_H
            block = self.bus.read_i2c_block_data(self.address, self.ACCEL_XOUT_H, 14)
            
            # Helper to convert 2 bytes to signed 16-bit integer
            def to_signed(high, low):
                val = (high << 8) | low
                if val > 32767:
                    val -= 65536
                return val
            
            # Extract and convert raw values to physical units
            # Default Accel scale: +/- 2g (16384 LSB/g)
            ax = to_signed(block[0], block[1]) / 16384.0
            ay = to_signed(block[2], block[3]) / 16384.0
            az = to_signed(block[4], block[5]) / 16384.0
            
            # Skip block[6], block[7] (Temperature)
            
            # Default Gyro scale: +/- 250 deg/s (131 LSB/deg/s)
            gx = to_signed(block[8], block[9]) / 131.0
            gy = to_signed(block[10], block[11]) / 131.0
            gz = to_signed(block[12], block[13]) / 131.0
            
            return ax, ay, az, gx, gy, gz
            
        except Exception:
            # If I2C drops a packet, raise it to be caught by the update loop
            raise RuntimeError("I2C Bus Read Failure")

    def _start_polling_thread(self):
        """Launches the background daemon thread for sensor fusion."""
        self.running = True
        self.last_update_time = time.time()
        self.thread = threading.Thread(target=self._update_loop, daemon=True)
        self.thread.start()
        print("[NAV] Sensor Fusion Thread Online.")

    def _update_loop(self):
        """The heart of the module. Runs continuously at ~100Hz."""
        while self.running:
            try:
                current_time = time.time()
                dt = current_time - self.last_update_time
                self.last_update_time = current_time
                
                # 1. Read Raw Hardware
                ax, ay, az, raw_gx, raw_gy, raw_gz = self._read_raw_sensors()
                
                # 2. Apply Calibration Offsets
                gx = raw_gx - self.gyro_offset_x
                gy = raw_gy - self.gyro_offset_y
                gz = raw_gz - self.gyro_offset_z
                
                # 3. Calculate Accelerometer Vectors (Roll and Pitch)
                # Adding tiny offset (0.0001) to prevent division by zero
                accel_roll = math.degrees(math.atan2(ay, az + 0.0001))
                accel_pitch = math.degrees(math.atan2(-ax, math.sqrt(ay*ay + az*az) + 0.0001))
                
                # 4. Sensor Fusion: The Complementary Filter
                with self.lock:
                    # Current angle = (Gyro integration) + (Accel gravity vector)
                    self.data.roll = self.alpha * (self.data.roll + gx * dt) + (1.0 - self.alpha) * accel_roll
                    self.data.pitch = self.alpha * (self.data.pitch + gy * dt) + (1.0 - self.alpha) * accel_pitch
                    self.data.yaw = self.data.yaw + gz * dt  # Pure integration (drifts slightly over time)
                    
                    # Update raw telemetry for the API
                    self.data.accel_x = ax
                    self.data.accel_y = ay
                    self.data.accel_z = az
                    self.data.gyro_x = gx
                    self.data.gyro_y = gy
                    self.data.gyro_z = gz
                    self.data.timestamp = current_time
                    
            except Exception as e:
                # Graceful degradation: Note the error but keep the thread alive
                with self.lock:
                    self.data.connected = False
                time.sleep(0.5)  # Wait before trying to reconnect
                
            time.sleep(0.01) # Maintain approx 100Hz loop

    def get_data(self) -> dict:
        """Thread-safe export for the Flask API or Control Modules."""
        with self.lock:
            if not self.data.connected:
                return None
            # Return a dictionary representation of the dataclass
            return {
                'sensor': self.data.sensor_type,
                'orientation': {
                    'roll': round(self.data.roll, 2),
                    'pitch': round(self.data.pitch, 2),
                    'yaw': round(self.data.yaw, 2)
                },
                'raw': {
                    'accel_x': round(self.data.accel_x, 3),
                    'accel_y': round(self.data.accel_y, 3),
                    'accel_z': round(self.data.accel_z, 3),
                    'gyro_x': round(self.data.gyro_x, 2),
                    'gyro_y': round(self.data.gyro_y, 2),
                    'gyro_z': round(self.data.gyro_z, 2)
                }
            }

    def shutdown(self):
        """Safely terminates the background thread."""
        self.running = False
        if self.bus:
            self.bus.close()
        print("[NAV] IMU Module Offline.")