# chmod +x restore_drivetrain.sh
# ./restore_drivetrain.sh
#!/bin/bash
echo "============================================="
echo ">>> Initiating Q-Guardian Drivetrain Restoration <<<"
echo "============================================="

# 1. Update the core operating system
echo "[OS] Updating system repositories..."
sudo apt update && sudo apt full-upgrade -y

# 2. Install hardware communication tools and system-level Python libraries
echo "[HARDWARE] Installing I2C, Camera, and Serial drivers..."
sudo apt install -y i2c-tools libcamera-apps python3-venv python3-serial python3-smbus

# 3. Force the I2C Bus and Camera to wake up in the boot config
echo "[FIRMWARE] Rebuilding hardware boot configuration..."
sudo raspi-config nonint do_i2c 0
sudo sh -c 'grep -q "dtoverlay=ov5647" /boot/firmware/config.txt || echo "dtoverlay=ov5647" >> /boot/firmware/config.txt'

# 4. Create an isolated Python Virtual Environment to bypass Bookworm OS locks
echo "[SOFTWARE] Building isolated Python environment..."
python3 -m venv q_env

# 5. Activate the environment and install the remaining packages
echo "[SOFTWARE] Installing Flask and Subsystems..."
source q_env/bin/activate
pip install -r requirements.txt

echo "============================================="
echo ">>> Restoration Complete. Rebooting System. <<<"
echo "============================================="
sudo reboot