#!/bin/bash

# NFC Music Player - Setup Script
# This script sets up the NFC Music Player on a Raspberry Pi

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Check if running as root
if [ "$EUID" -ne 0 ]; then
    echo -e "${RED}Please run this script as root (sudo)${NC}"
    echo "Try: sudo ./setup.sh"
    exit 1
fi

# Check if running on Raspberry Pi
if ! grep -q "Raspberry Pi" /proc/device-tree/model; then
    echo -e "${YELLOW}Warning: This script is designed for Raspberry Pi${NC}"
    read -p "Continue anyway? [y/N] " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Function to print section headers
print_section() {
    echo -e "\n${BLUE}========================================${NC}"
    echo -e "${BLUE}  $1${NC}"
    echo -e "${BLUE}========================================${NC}\n"
}

# Function to check if a command exists
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# Update system
echo -e "${GREEN}Updating system packages...${NC}"
apt-get update -qq
apt-get upgrade -y -qq
apt-get dist-upgrade -y -qq

# Install required dependencies
print_section "Installing Dependencies"

PACKAGES=(
    python3
    python3-pip
    python3-venv
    python3-dev
    git
    mpg123
    alsa-utils
    libasound2-dev
    i2c-tools
    raspberrypi-bootloader
)

echo "Installing system packages..."
apt-get install -y -qq "${PACKAGES[@]}"

echo -e "${GREEN}System packages installed successfully!${NC}"

# Enable I2C interface
print_section "Enabling I2C Interface"

if ! grep -q "i2c-dev" /etc/modules; then
    echo "Enabling I2C in /etc/modules..."
    echo "i2c-dev" >> /etc/modules
    echo "i2c-bcm2708" >> /etc/modules
fi

if ! grep -q "i2c_arm" /boot/config.txt; then
    echo "Enabling I2C in /boot/config.txt..."
    echo "dtparam=i2c_arm=on" >> /boot/config.txt
fi

if ! grep -q "i2c_arm_baudrate" /boot/config.txt; then
    echo "Setting I2C baudrate..."
    echo "i2c_arm_baudrate=100000" >> /boot/config.txt
fi

# Enable SPI interface (for alternative NFC connection)
if ! grep -q "spidev" /boot/config.txt; then
    echo "Enabling SPI in /boot/config.txt..."
    echo "dtparam=spi=on" >> /boot/config.txt
fi

# Enable audio output
if ! grep -q "audio" /boot/config.txt; then
    echo "Configuring audio output..."
    echo "dtparam=audio=on" >> /boot/config.txt
fi

echo "Hardware interfaces configured. A reboot is required for these changes to take effect."

# Install Python dependencies
print_section "Installing Python Dependencies"

# Create virtual environment
VENV_DIR="/opt/nfc_player/venv"
PROJECT_DIR="/opt/nfc_player"

echo "Creating virtual environment..."
python3 -m venv "$VENV_DIR"

# Install Python packages
echo "Installing Python packages..."
"$VENV_DIR/bin/pip" install --upgrade pip -q
"$VENV_DIR/bin/pip" install -r requirements.txt -q

echo -e "${GREEN}Python dependencies installed!${NC}"

# Setup project directory
print_section "Setting Up Project Directory"

# Create project directory
mkdir -p "$PROJECT_DIR"
cp -r ./* "$PROJECT_DIR/" 2>/dev/null

# Create music directory
MUSIC_DIR="/home/pi/music"
mkdir -p "$MUSIC_DIR"
chown pi:pi "$MUSIC_DIR"

# Create config directory
CONFIG_DIR="$PROJECT_DIR/config"
mkdir -p "$CONFIG_DIR"

# Create example tags.json if it doesn't exist
if [ ! -f "$CONFIG_DIR/tags.json" ]; then
    cat > "$CONFIG_DIR/tags.json" << 'EOF'
{
  "version": "1.0",
  "description": "NFC Tag to Album Mapping",
  "tags": {},
  "default_volume": 70,
  "audio_output": "3.5mm",
  "auto_play": true,
  "resume_playback": false
}
EOF
fi

# Create systemd service for auto-start
print_section "Creating Systemd Service"

SERVICE_FILE="/etc/systemd/system/nfc-player.service"

cat > "$SERVICE_FILE" << EOF
[Unit]
Description=NFC Music Player
After=network.target sound.target

[Service]
Type=simple
User=pi
WorkingDirectory=$PROJECT_DIR
Environment="PYTHONUNBUFFERED=1"
ExecStart=$VENV_DIR/bin/python $PROJECT_DIR/player.py
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

echo "Systemd service created at $SERVICE_FILE"
echo "To enable auto-start on boot, run:"
echo "  systemctl enable nfc-player.service"
echo "To start the service now:"
echo "  systemctl start nfc-player.service"

# Set permissions
chown -R pi:pi "$PROJECT_DIR"
chmod -R 755 "$PROJECT_DIR"

# Final summary
print_section "Setup Complete!"

echo -e "${GREEN}✓ System packages installed${NC}"
echo -e "${GREEN}✓ Python dependencies installed${NC}"
echo -e "${GREEN}✓ Project files copied to $PROJECT_DIR${NC}"
echo -e "${GREEN}✓ Music directory created at $MUSIC_DIR${NC}"
echo -e "${GREEN}✓ Systemd service created${NC}"

echo ""
echo -e "${YELLOW}Important Notes:${NC}"
echo "1. You need to reboot for I2C/SPI changes to take effect"
echo "   Run: sudo reboot"
echo ""
echo "2. After reboot, test the NFC reader:"
echo "   Run: sudo i2cdetect -y 1"
echo "   (Should show device at address 0x24)"
echo ""
echo "3. To register your NFC tags:"
echo "   Run: sudo $VENV_DIR/bin/python $PROJECT_DIR/player.py --discover"
echo ""
echo "4. To start the player:"
echo "   Run: sudo systemctl start nfc-player.service"
echo ""
echo "5. To enable auto-start on boot:"
echo "   Run: sudo systemctl enable nfc-player.service"
echo ""
echo -e "${YELLOW}Hardware Setup:${NC}"
echo "Connect your PN532 NFC module:"
echo "  - SDA to GPIO 2 (Pin 3)"
echo "  - SCL to GPIO 3 (Pin 5)"
echo "  - GND to GND (Pin 6)"
echo "  - VCC to 3.3V (Pin 1)"
echo ""
echo "Connect your buttons:"
echo "  - Next: GPIO 17 (Pin 11)"
echo "  - Prev: GPIO 27 (Pin 13)"
echo "  - Vol+: GPIO 22 (Pin 15)"
echo "  - Vol-: GPIO 23 (Pin 16)"
echo ""

read -p "Reboot now? [y/N] " -n 1 -r
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo ""
    echo -e "${GREEN}Rebooting...${NC}"
    reboot
fi
