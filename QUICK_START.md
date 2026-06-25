# NFC Music Player - Quick Start Guide

## 🎯 What You're Building

A Raspberry Pi-based music player that:
- Plays albums when you tap NFC tags (like a CD player)
- Has buttons for next/previous track and volume control
- Connects to your preamp
- Stores music on an SD card

## 🛒 Shopping List

### Essential Hardware
- [ ] **Raspberry Pi 4** (2GB+ RAM) - $35-55
- [ ] **PN532 NFC Module V3** - $10-15
- [ ] **NFC Tags** (NTAG215, pack of 10) - $5-10
- [ ] **microSD Card** (32GB+ Class 10) - $5-10
- [ ] **4x Push Buttons** (6mm momentary) - $2-5
- [ ] **Jumper Wires** (Male-Female) - $3
- [ ] **USB Power Supply** (5V/3A) - $10

### Optional (Better Audio)
- [ ] **USB Audio DAC** (Sabrent, Creative, etc.) - $20

**Total**: ~$70-120

## 🔧 Wiring

### NFC Reader (PN532) → Raspberry Pi
```
PN532 Pin    Raspberry Pi Pin    Raspberry Pi GPIO
-----------------------------------------------
VCC          Pin 1              3.3V
GND          Pin 6              GND
SDA          Pin 3              GPIO 2 (SDA)
SCL          Pin 5              GPIO 3 (SCL)
```

### Buttons → Raspberry Pi
```
Button        Raspberry Pi Pin    Raspberry Pi GPIO
-------------------------------------------------
Next          Pin 11             GPIO 17
Previous      Pin 13             GPIO 27
Volume Up     Pin 15             GPIO 22
Volume Down   Pin 16             GPIO 23
Common GND    Pin 6              GND
```

### Audio Output → Preamp
- **Option A**: Raspberry Pi 3.5mm jack → Preamp input
- **Option B**: USB DAC → Preamp input (better quality)

## 🚀 Setup Steps

### 1. Prepare Raspberry Pi
```bash
# Install Raspberry Pi OS Lite on SD card
# Enable SSH (create empty 'ssh' file in boot partition)
# Boot and connect via SSH:
ssh pi@raspberrypi.local
# Default password: raspberry
```

### 2. Enable Interfaces
```bash
sudo raspi-config
# Navigate to: Interface Options -> I2C -> Enable
# Navigate to: Interface Options -> SPI -> Enable
# Navigate to: System Options -> Audio -> Headphones (3.5mm jack)
# Exit and reboot when prompted
```

### 3. Install Dependencies
```bash
sudo apt update && sudo apt upgrade -y
sudo apt install python3 python3-pip python3-venv mpg123 alsa-utils i2c-tools -y
```

### 4. Get Project Files
```bash
# Create project directory
mkdir -p ~/nfc_player
cd ~/nfc_player

# Copy files from this project:
# - player.py
# - config/
# - requirements.txt
# - setup.sh (optional)
```

### 5. Install Python Dependencies
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 6. Test NFC Reader
```bash
# Check if I2C is working
sudo i2cdetect -y 1
# Should show device at 0x24
```

### 7. Register Your NFC Tags
```bash
# Run discover mode
source venv/bin/activate
python player.py --discover --scan-time 30

# When prompted, tap a tag and enter:
# - Album path (relative to your music folder)
#   Example: "The Beatles/Abbey Road"
# - Album name (optional)
#   Example: "Abbey Road"
```

### 8. Copy Your Music
```bash
# On your computer, copy music to Pi:
scp -r /path/to/music pi@raspberrypi.local:/home/pi/music/

# Or use a USB drive on the Pi
cp -r /media/pi/USB/music/* ~/music/
```

Organize music like:
```
/home/pi/music/
├── Artist/
│   └── Album/
│       ├── 01 Song.mp3
│       └── 02 Song.mp3
└── Another Artist/
    └── Another Album/
        └── 01 Song.mp3
```

### 9. Start the Player
```bash
source venv/bin/activate
python player.py
```

### 10. (Optional) Auto-Start on Boot
```bash
# Create systemd service
sudo nano /etc/systemd/system/nfc-player.service
```

Add:
```ini
[Unit]
Description=NFC Music Player
After=network.target sound.target

[Service]
Type=simple
User=pi
WorkingDirectory=/home/pi/nfc_player
Environment="PYTHONUNBUFFERED=1"
ExecStart=/home/pi/nfc_player/venv/bin/python /home/pi/nfc_player/player.py
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Enable and start:
```bash
sudo systemctl enable nfc-player.service
sudo systemctl start nfc-player.service
```

## 🎵 Using Your NFC Music Player

### Basic Operation
| Action | How to Do It |
|--------|--------------|
| Play Album | Tap NFC tag on reader |
| Next Track | Press Next button |
| Previous Track | Press Previous button |
| Volume Up | Press Volume Up button |
| Volume Down | Press Volume Down button |
| Stop | Press Ctrl+C in terminal (or service stops on shutdown) |

### Adding New Albums
```bash
# Run discover mode again
source venv/bin/activate
python player.py --discover
```

### Edit Tags Manually
```bash
nano config/tags.json
```

Example:
```json
{
  "tags": {
    "04:AA:BB:CC:DD:EE:FF": {
      "name": "My Album",
      "path": "Artist/Album",
      "type": "album",
      "volume": 80
    }
  }
}
```

## ❓ Troubleshooting

### NFC Reader Not Working
```bash
# Check I2C
sudo i2cdetect -y 1

# Check connections:
# - VCC (3.3V)
# - GND
# - SDA (GPIO 2)
# - SCL (GPIO 3)
```

### No Sound
```bash
# Test audio output
speaker-test -t wav -c 2

# Check volume
alsamixer

# Ensure audio is routed to 3.5mm jack
sudo raspi-config
# System Options -> Audio -> Headphones
```

### Buttons Not Working
```bash
# Test a button manually
python3 -c "
import RPi.GPIO as GPIO
GPIO.setmode(GPIO.BCM)
GPIO.setup(17, GPIO.IN, pull_up_down=GPIO.PUD_UP)
print('Press button...')
while True:
    if GPIO.input(17) == GPIO.LOW:
        print('Button pressed!')
        break
"
```

## 📚 File Structure

```
nfc_player/
├── player.py              # Main application
├── config/
│   ├── tags.json          # NFC tag -> album mappings
│   └── settings.json      # Player settings
├── music/                 # Your music library
│   └── Artist/
│       └── Album/
│           └── tracks...
└── requirements.txt       # Python dependencies
```

## 🎉 Done!

Your NFC Music Player is now ready. Enjoy tapping tags and listening to your favorite albums!
