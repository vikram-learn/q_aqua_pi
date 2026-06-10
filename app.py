from flask import Flask, Response, render_template, jsonify
from flask_cors import CORS

# --- MODULAR SUBSYSTEM IMPORTS ---
from connections.drivetrain import Drivetrain
from components.camera import Camera
from components.imu import IMU
from components.spectrometer import Spectrometer

app = Flask(__name__)
CORS(app)

print("=============================================")
print(">>> Initializing Q-Guardian Subsystems <<<")
print("=============================================")

# 1. Initialize Communications (Corrected to Direct Logic Bridge)
drivetrain = Drivetrain(port='/dev/serial0', baudrate=115200)

# 2. Initialize Science & Vision Payload
camera = Camera(size=(640, 480))
imu = IMU(address=0x68)
spectrometer = Spectrometer()

# --- WEB ENDPOINTS ---

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/video_feed')
def video_feed():
    return Response(camera.generate_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/action/<cmd>')
def action(cmd):
    success = drivetrain.send_command(cmd)
    if success:
        return f"Command {cmd.upper()} sent to Drivetrain", 200
    return "Drivetrain offline", 500

@app.route('/api/imu')
def api_imu():
    data = imu.get_data()
    if data:
        return jsonify(data)
    return jsonify({"error": "IMU data not available"}), 503

@app.route('/api/spectrometer')
def api_spectrometer():
    data = spectrometer.get_data()
    if data and "error" not in data:
        return jsonify(data)
    return jsonify({"error": "Spectrometer data not available"}), 503

@app.route('/api/system')
def api_system():
    try:
        # Read the Pi's internal hardware thermal zone
        with open('/sys/class/thermal/thermal_zone0/temp', 'r') as f:
            temp_c = float(f.read()) / 1000.0
        return jsonify({
            "pi_temp": round(temp_c, 1), 
            "battery_v": "N/A (Requires INA219)"
        })
    except Exception:
        return jsonify({"error": "System data offline"}), 503
        
if __name__ == '__main__':
    print(">>> Q-Guardian Command Center Online (Port 5001) <<<")
    app.run(host='0.0.0.0', port=5001, threaded=True)