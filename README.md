# NFC Music Player

A Raspberry Pi-based music player that plays albums when NFC tags are tapped. Similar to a CD player, but with contactless tags!

## Features

- **NFC Tag Detection**: Tap an NFC tag to start playing the corresponding album
- **1 Tag = 1 Album**: Each NFC tag maps to a specific album
- **SD Card Storage**: Music library stored on SD card (MP3, FLAC, WAV, OGG, M4A)
- **Physical Controls**:
  - Next track button
  - Previous track button
  - Volume up/down buttons
- **Connects to Preamp**: Audio output via 3.5mm jack or USB DAC
- **Auto-Start**: Can run as a systemd service for auto-start on boot
- **Tag Discovery Mode**: Easy registration of new NFC tags

## Hardware Requirements

| Component | Recommended Model | Cost | Notes |
|-----------|------------------|------|-------|
| Raspberry Pi | Pi 4 or Pi 3B+ | $35-55 | Pi 4 has better audio |
| NFC Reader | PN532 NFC Module V3 | $10-15 | I2C or SPI interface |
| NFC Tags | NTAG213/215/216 | $0.10-0.50 each | Buy in packs of 10-100 |
| microSD Card | 32GB+ Class 10 | $5-10 | For music library |
| Push Buttons | 6mmx6mm momentary | $2-5 for 4 | For controls |
| Jumper Wires | Male-Female | $3 | For connections |
| USB Power | 5V/3A | $10 | Standard Pi PSU |
| USB DAC (Optional) | Sabrent or similar | $20 | Better audio quality |

**Total Cost**: ~$70-120

## Wiring Diagram

### Raspberry Pi GPIO Pinout (Relevant Pins)

```
Raspberry Pi GPIO Header:

3.3V  (1)  (2)  5V
SDA   (3)  (4)  5V
SCL   (5)  (6)  GND
GND   (9)  (10) ...
GPIO17(11) (12) ...
GPIO27(13) (14) GND
GPIO22(15) (16) GPIO23
         (17) 3.3V
         (18) ...
```

### Connections

#### NFC Reader (PN532) - I2C Mode (Recommended)
```
PN532  ->  Raspberry Pi
------------------------
VCC    ->  3.3V (Pin 1)
GND    ->  GND (Pin 6)
SDA    ->  GPIO 2 / SDA (Pin 3)
SCL    ->  GPIO 3 / SCL (Pin 5)
```

#### Buttons (with internal pull-up resistors)
```
Button   ->  Raspberry Pi
-----------------------
Next     ->  GPIO 17 (Pin 11)
Previous ->  GPIO 27 (Pin 13)
Volume+  ->  GPIO 22 (Pin 15)
Volume-  ->  GPIO 23 (Pin 16)
GND      ->  GND (Pin 6) - Connect one side of each button to GND
```

#### Audio Output
- **Option 1**: Built-in 3.5mm audio jack (direct to preamp)
- **Option 2**: USB Audio DAC (better quality, connect to preamp via RCA)

## Quick Start

### 1. Install Raspberry Pi OS

Download and install **Raspberry Pi OS Lite** (headless, no desktop):
```bash
# Use Raspberry Pi Imager to install the OS on your SD card
```

### 2. Enable SSH (Headless Setup)

Create an empty file named `ssh` in the boot partition of the SD card.

### 3. Connect to Your Pi

```bash
ssh pi@raspberrypi.local
# Default password: raspberry
```

### 4. Run Setup Script

```bash
# Clone or copy the project files
git clone <repository-url> /home/pi/nfc_player
cd /home/pi/nfc_player

# Make setup script executable
chmod +x setup.sh

# Run setup (as root)
sudo ./setup.sh
```

### 5. Reboot

```bash
sudo reboot
```

### 6. Test NFC Reader

```bash
# Install i2c-tools if not already installed
sudo apt install i2c-tools

# Check if PN532 is detected
sudo i2cdetect -y 1
# Should show device at address 0x24
```

### 7. Register Your NFC Tags

```bash
# Run in discover mode
sudo /opt/nfc_player/venv/bin/python /opt/nfc_player/player.py --discover

# Tap each NFC tag when prompted
# Enter the path to your album (relative to /home/pi/music)
# Example: Artist Name/Album Name
```

### 8. Copy Your Music

```bash
# Copy your music to the music directory
# On your computer:
scp -r /path/to/your/music pi@raspberrypi.local:/home/pi/music/

# Or use a USB drive:
# 1. Plug in USB drive with music
# 2. Copy files to /home/pi/music/
```

### 9. Start the Player

```bash
# Manual start (for testing)
sudo /opt/nfc_player/venv/bin/python /opt/nfc_player/player.py

# Start as a service
sudo systemctl start nfc-player.service

# Enable auto-start on boot
sudo systemctl enable nfc-player.service
```

## Usage

### Playing Music

1. **Tap an NFC tag** on the reader to start playing the corresponding album
2. **Next Track**: Press the "Next" button
3. **Previous Track**: Press the "Previous" button
4. **Volume Up**: Press the "Volume Up" button
5. **Volume Down**: Press the "Volume Down" button

### Adding New Tags

```bash
# Run discover mode
sudo /opt/nfc_player/venv/bin/python /opt/nfc_player/player.py --discover --scan-time 30

# Tap tags one at a time and follow the prompts
```

### Managing Tags Manually

Edit the tags configuration file:
```bash
sudo nano /opt/nfc_player/config/tags.json
```

Example format:
```json
{
  "version": "1.0",
  "tags": {
    "04:12:34:56:78:9A:BC": {
      "name": "My Favorite Album",
      "path": "Artist Name/Album Name",
      "type": "album",
      "volume": 80
    }
  },
  "default_volume": 70
}
```

### Configuration Options

Edit `/opt/nfc_player/config/settings.json` to customize:

```json
{
  "player": {
    "volume_step": 5,
    "max_volume": 100,
    "min_volume": 0,
    "crossfade_ms": 500
  },
  "nfc": {
    "poll_interval": 0.5,
    "interface": "i2c"
  },
  "gpio": {
    "next_button": 17,
    "prev_button": 27,
    "volume_up": 22,
    "volume_down": 23
  },
  "file_types": [".mp3", ".flac", ".wav"]
}
```

## Music Library Organization

Recommended structure:
```
/home/pi/music/
├── Artist 1/
│   ├── Album 1/
│   │   ├── 01 Track 1.mp3
│   │   ├── 02 Track 2.mp3
│   │   └── ...
│   └── Album 2/
│       └── ...
└── Artist 2/
    └── Album 1/
        └── ...
```

Track files are sorted alphabetically by default. Prefix with numbers (01, 02, etc.) for proper ordering.

## Troubleshooting

### NFC Reader Not Detected

1. Check wiring (SDA, SCL, GND, 3.3V)
2. Verify I2C is enabled:
   ```bash
   sudo raspi-config
   # Go to Interface Options -> I2C -> Enable
   ```
3. Check with:
   ```bash
   sudo i2cdetect -y 1
   ```

### No Audio Output

1. Check audio jack is connected properly
2. Test with:
   ```bash
   speaker-test -t wav -c 2
   ```
3. Check volume:
   ```bash
   alsamixer
   ```
4. Ensure correct audio output is selected:
   ```bash
   sudo raspi-config
   # Go to System Options -> Audio -> Headphones
   ```

### Buttons Not Working

1. Check wiring (button between GPIO pin and GND)
2. Test GPIO manually:
   ```bash
   # Install gpio tools
   sudo apt install python3-gpiozero
   
   # Test a pin
   python3 -c "from gpiozero import Button; b=Button(17); b.wait_for_press(); print('Pressed')"
   ```

### Permission Issues

```bash
# Add pi user to i2c and gpio groups
sudo usermod -aG i2c,spi,gpio,audio,video pi
sudo reboot
```

## Future Enhancements

### Online Radio Stations

To add radio station support, edit the `tags.json` file:

```json
{
  "tags": {
    "04:12:34:56:78:9A:BD": {
      "name": "My Favorite Radio",
      "path": "http://stream.example.com:8000/radio.mp3",
      "type": "radio",
      "volume": 70
    }
  }
}
```

Then uncomment the radio playback code in `player.py`.

### Display Support

Add an OLED or LCD display to show:
- Currently playing track
- Volume level
- NFC tag name

### Playlist Support

Extend the tag mapping to support playlists that span multiple albums.

### Shuffle/Repeat Modes

Add buttons or NFC tags to control playback modes.

## License

This project is open source and free to use.

## Credits

- NFC library: [pi-rc522](https://github.com/ondryaso/pi-rc522)
- Audio playback: [mpg123](https://www.mpg123.de/)
- GPIO: [RPi.GPIO](https://pypi.org/project/RPi.GPIO/)

---

**Enjoy your NFC Music Player!** 🎵
