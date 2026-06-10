import cv2
from picamera2 import Picamera2

class Camera:
    def __init__(self, size=(640, 480)):
        try:
            self.picam2 = Picamera2()
            config = self.picam2.create_video_configuration(main={"size": size})
            self.picam2.configure(config)
            self.picam2.start()
            self.connected = True
            print("[OPTICS] Camera Initialized.")
        except Exception as e:
            self.connected = False
            print(f"[OPTICS WARNING] Camera offline or not found: {e}")

    def generate_frames(self):
        while self.connected:
            try:
                frame_rgb = self.picam2.capture_array()
                frame_bgr = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR)
                ret, buffer = cv2.imencode('.jpg', frame_bgr)
                frame_bytes = buffer.tobytes()
                
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
            except Exception as e:
                print(f"[OPTICS ERROR] Frame drop: {e}")
                break