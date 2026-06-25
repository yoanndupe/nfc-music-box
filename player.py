#!/usr/bin/env python3
"""
NFC Music Player
===============

A Raspberry Pi-based music player that plays albums when NFC tags are tapped.

Features:
- NFC tag detection triggers album playback
- 1 tag = 1 album (like a CD)
- Music stored on SD card (MP3, FLAC, WAV, etc.)
- GPIO button controls: next track, previous track, volume up/down
- Connects to preamp via 3.5mm audio jack or USB DAC

Usage:
    python3 player.py

Requirements:
    - Raspberry Pi with Raspberry Pi OS
    - PN532 NFC Module (or compatible)
    - NFC tags (NTAG213, NTAG215, NTAG216)
    - SD card with music library
    - Push buttons for controls

Author: NFC Music Player
Version: 1.0.0
"""

import os
import sys
import json
import time
import signal
import subprocess
import threading
from pathlib import Path
from typing import List, Dict, Optional, Tuple, Any

# Import GPIO and NFC libraries
try:
    import RPi.GPIO as GPIO
    HAS_GPIO = True
except ImportError:
    HAS_GPIO = False
    print("Warning: RPi.GPIO not available - GPIO controls disabled")

try:
    from pi_rc522 import SimpleMFRC522
    HAS_RC522 = True
except ImportError:
    HAS_RC522 = False
    print("Warning: pi_rc522 not available - NFC reading disabled")

try:
    import alsaaudio
    HAS_ALSA = True
except ImportError:
    HAS_ALSA = False
    print("Warning: alsaaudio not available - hardware volume control disabled")


class NFCPlayer:
    """Main NFC Music Player class."""
    
    def __init__(self, config_dir: str = "config", music_root: str = "music"):
        """
        Initialize the NFC Music Player.
        
        Args:
            config_dir: Directory containing configuration files
            music_root: Root directory for music library
        """
        self.config_dir = Path(config_dir)
        self.music_root = Path(music_root)
        
        # Configuration
        self.tags_config: Dict[str, Any] = {}
        self.settings: Dict[str, Any] = {}
        
        # Player state
        self.current_album: Optional[str] = None
        self.current_tag_id: Optional[str] = None
        self.current_tracks: List[Path] = []
        self.current_track_index: int = 0
        self.is_playing: bool = False
        self.volume: int = 70
        self.playback_process: Optional[subprocess.Popen] = None
        self.stop_event = threading.Event()
        
        # NFC reader
        self.nfc_reader = None
        self.last_tag_time: float = 0
        self.tag_cooldown: float = 1.0  # Prevent rapid re-triggering
        
        # GPIO buttons
        self.button_handlers: Dict[int, Tuple[str, float]] = {}
        self.button_threads: List[threading.Thread] = []
        
        # Load configuration
        self.load_config()
        
        # Setup GPIO (if available)
        if HAS_GPIO:
            self.setup_gpio()
        
        # Setup NFC reader
        if HAS_RC522:
            self.setup_nfc()
        
        # Setup ALSA volume control
        if HAS_ALSA:
            self.setup_alsa()
    
    def load_config(self):
        """Load configuration from JSON files."""
        # Load tags configuration
        tags_file = self.config_dir / "tags.json"
        if tags_file.exists():
            with open(tags_file, 'r') as f:
                self.tags_config = json.load(f)
            print(f"Loaded {len(self.tags_config.get('tags', {}))} NFC tag mappings")
        else:
            print(f"Warning: Tags config not found at {tags_file}")
            self.tags_config = {"tags": {}, "default_volume": 70}
        
        # Load settings
        settings_file = self.config_dir / "settings.json"
        if settings_file.exists():
            with open(settings_file, 'r') as f:
                self.settings = json.load(f)
            print("Loaded settings")
        else:
            print(f"Warning: Settings not found at {settings_file}")
            self.settings = self.get_default_settings()
        
        # Initialize volume from config or default
        self.volume = self.tags_config.get("default_volume", 70)
    
    def get_default_settings(self) -> Dict[str, Any]:
        """Return default settings."""
        return {
            "player": {
                "volume_step": 5,
                "max_volume": 100,
                "min_volume": 0,
                "crossfade_ms": 500
            },
            "nfc": {
                "poll_interval": 0.5,
                "remove_delay": 1.0,
                "interface": "i2c",
                "i2c_bus": 1
            },
            "gpio": {
                "next_button": 17,
                "prev_button": 27,
                "volume_up": 22,
                "volume_down": 23,
                "use_pullup": True,
                "debounce_ms": 50
            },
            "audio": {
                "device": "default",
                "mixer": "PCM"
            },
            "file_types": [".mp3", ".flac", ".wav", ".ogg", ".m4a"],
            "sort_files": True,
            "recursive_search": False
        }
    
    def setup_gpio(self):
        """Setup GPIO buttons for control."""
        gpio_config = self.settings.get("gpio", {})
        
        # Use BCM pin numbering
        GPIO.setmode(GPIO.BCM)
        
        # Setup each button
        buttons = [
            ("next", gpio_config.get("next_button", 17)),
            ("prev", gpio_config.get("prev_button", 27)),
            ("volume_up", gpio_config.get("volume_up", 22)),
            ("volume_down", gpio_config.get("volume_down", 23))
        ]
        
        use_pullup = gpio_config.get("use_pullup", True)
        
        for action, pin in buttons:
            GPIO.setup(pin, GPIO.IN)
            if use_pullup:
                GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)
            else:
                GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_DOWN)
            
            # Store button info
            self.button_handlers[pin] = (action, gpio_config.get("debounce_ms", 50) / 1000.0)
            
            # Start monitoring thread
            thread = threading.Thread(target=self.monitor_button, args=(pin,), daemon=True)
            thread.start()
            self.button_threads.append(thread)
            
            print(f"Button '{action}' setup on GPIO {pin}")
    
    def monitor_button(self, pin: int):
        """Monitor a GPIO button for presses."""
        action, debounce = self.button_handlers.get(pin, ("unknown", 0.05))
        last_time = 0
        last_state = GPIO.input(pin)
        
        while not self.stop_event.is_set():
            current_state = GPIO.input(pin)
            current_time = time.time()
            
            # Check for state change
            if current_state != last_state:
                # Debounce
                if current_time - last_time > debounce:
                    # Button was pressed (assuming active low with pullup)
                    if current_state == GPIO.LOW:
                        self.handle_button_press(action)
                    last_time = current_time
                last_state = current_state
            
            time.sleep(0.01)
    
    def handle_button_press(self, action: str):
        """Handle a button press action."""
        print(f"Button pressed: {action}")
        
        if action == "next":
            self.next_track()
        elif action == "prev":
            self.previous_track()
        elif action == "volume_up":
            self.increase_volume()
        elif action == "volume_down":
            self.decrease_volume()
    
    def setup_nfc(self):
        """Setup NFC reader."""
        nfc_config = self.settings.get("nfc", {})
        interface = nfc_config.get("interface", "i2c")
        
        try:
            if interface == "i2c":
                i2c_bus = nfc_config.get("i2c_bus", 1)
                # SimpleMFRC522 defaults to bus=1
                self.nfc_reader = SimpleMFRC522(i2c_bus=i2c_bus)
                print(f"NFC reader initialized on I2C bus {i2c_bus}")
            else:
                # SPI interface
                spi_bus = nfc_config.get("spi_bus", 0)
                spi_device = nfc_config.get("spi_device", 0)
                self.nfc_reader = SimpleMFRC522(spi_bus=spi_bus, spi_device=spi_device)
                print(f"NFC reader initialized on SPI bus {spi_bus}, device {spi_device}")
            
            # Start NFC polling thread
            self.nfc_thread = threading.Thread(target=self.poll_nfc, daemon=True)
            self.nfc_thread.start()
            print("NFC polling thread started")
            
        except Exception as e:
            print(f"Error initializing NFC reader: {e}")
            self.nfc_reader = None
    
    def poll_nfc(self):
        """Poll NFC reader for tags."""
        if not self.nfc_reader:
            return
        
        nfc_config = self.settings.get("nfc", {})
        poll_interval = nfc_config.get("poll_interval", 0.5)
        
        while not self.stop_event.is_set():
            try:
                # Check if a tag is present
                tag_id = self.read_nfc_tag()
                
                if tag_id:
                    current_time = time.time()
                    
                    # Prevent rapid re-triggering
                    if current_time - self.last_tag_time > self.tag_cooldown:
                        self.handle_nfc_tag(tag_id)
                        self.last_tag_time = current_time
                
            except Exception as e:
                print(f"NFC read error: {e}")
            
            time.sleep(poll_interval)
    
    def read_nfc_tag(self) -> Optional[str]:
        """Read an NFC tag and return its ID as a formatted string."""
        if not self.nfc_reader:
            return None
        
        try:
            # Try to read the tag
            tag_id = self.nfc_reader.read_id()
            
            if tag_id:
                # Convert to hex string
                hex_id = ":".join(f"{b:02X}" for b in tag_id)
                return hex_id.upper()
            
        except Exception as e:
            print(f"Error reading NFC tag: {e}")
        
        return None
    
    def handle_nfc_tag(self, tag_id: str):
        """Handle a detected NFC tag."""
        print(f"NFC Tag detected: {tag_id}")
        
        # Look up the tag in our configuration
        tag_info = self.tags_config.get("tags", {}).get(tag_id)
        
        if tag_info:
            tag_type = tag_info.get("type", "album")
            tag_path = tag_info.get("path", "")
            tag_name = tag_info.get("name", tag_id)
            tag_volume = tag_info.get("volume", self.volume)
            
            if tag_type == "album":
                print(f"Playing album: {tag_name}")
                self.play_album(tag_path, tag_volume)
            elif tag_type == "radio":
                print(f"Playing radio station: {tag_name}")
                self.play_radio_station(tag_path)
            else:
                print(f"Unknown tag type: {tag_type}")
        else:
            print(f"Unknown NFC tag: {tag_id}")
            print("Please add this tag to your tags.json configuration")
    
    def play_album(self, album_path: str, volume: int = None):
        """Play an album from the specified path."""
        # Stop current playback
        self.stop_playback()
        
        # Resolve the full path
        if not os.path.isabs(album_path):
            full_path = self.music_root / album_path
        else:
            full_path = Path(album_path)
        
        # Check if path exists
        if not full_path.exists():
            print(f"Album path not found: {full_path}")
            return
        
        # Get all audio files in the album
        self.current_album = str(full_path)
        self.current_tracks = self.get_audio_files(full_path)
        
        if not self.current_tracks:
            print(f"No audio files found in: {full_path}")
            return
        
        # Sort tracks if configured
        if self.settings.get("sort_files", True):
            self.current_tracks.sort()
        
        self.current_track_index = 0
        self.current_tag_id = tag_id if hasattr(self, 'tag_id') else None
        
        # Set volume if specified
        if volume is not None:
            self.volume = volume
            self.set_volume(self.volume)
        
        # Start playback
        self.play_current_track()
    
    def get_audio_files(self, path: Path) -> List[Path]:
        """Get all audio files from a directory."""
        file_types = self.settings.get("file_types", [".mp3", ".flac", ".wav", ".ogg", ".m4a"])
        audio_files = []
        
        if self.settings.get("recursive_search", False):
            # Recursive search
            for root, dirs, files in os.walk(path):
                for file in files:
                    if Path(file).suffix.lower() in file_types:
                        audio_files.append(Path(root) / file)
        else:
            # Non-recursive
            for item in path.iterdir():
                if item.is_file() and item.suffix.lower() in file_types:
                    audio_files.append(item)
        
        return audio_files
    
    def play_current_track(self):
        """Play the current track."""
        if not self.current_tracks:
            print("No tracks to play")
            return
        
        if self.current_track_index >= len(self.current_tracks):
            self.current_track_index = 0
        
        track = self.current_tracks[self.current_track_index]
        print(f"Playing: {track.name}")
        
        # Play using mpg123
        self.play_file(str(track))
        self.is_playing = True
    
    def play_file(self, file_path: str):
        """Play a single audio file."""
        # Stop any current playback
        self.stop_playback()
        
        # Use mpg123 for playback
        try:
            cmd = [
                "mpg123",
                "-q",  # Quiet mode
                "--no-utf8",
                "-r", str(self.settings.get("audio", {}).get("sample_rate", 44100)),
                "-f", str(self.settings.get("player", {}).get("crossfade_ms", 500)),
                file_path
            ]
            
            self.playback_process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            
        except Exception as e:
            print(f"Error playing file: {e}")
            self.is_playing = False
    
    def stop_playback(self):
        """Stop current playback."""
        if self.playback_process:
            try:
                self.playback_process.terminate()
                self.playback_process.wait(timeout=1)
            except:
                self.playback_process.kill()
            self.playback_process = None
        
        self.is_playing = False
    
    def next_track(self):
        """Skip to the next track."""
        if not self.current_tracks:
            print("No tracks loaded")
            return
        
        self.current_track_index += 1
        if self.current_track_index >= len(self.current_tracks):
            self.current_track_index = 0
        
        print(f"Next track: {self.current_track_index + 1}/{len(self.current_tracks)}")
        self.play_current_track()
    
    def previous_track(self):
        """Go to the previous track."""
        if not self.current_tracks:
            print("No tracks loaded")
            return
        
        self.current_track_index -= 1
        if self.current_track_index < 0:
            self.current_track_index = len(self.current_tracks) - 1
        
        print(f"Previous track: {self.current_track_index + 1}/{len(self.current_tracks)}")
        self.play_current_track()
    
    def increase_volume(self):
        """Increase volume by one step."""
        step = self.settings.get("player", {}).get("volume_step", 5)
        max_vol = self.settings.get("player", {}).get("max_volume", 100)
        
        self.volume = min(self.volume + step, max_vol)
        self.set_volume(self.volume)
        print(f"Volume: {self.volume}%")
    
    def decrease_volume(self):
        """Decrease volume by one step."""
        step = self.settings.get("player", {}).get("volume_step", 5)
        min_vol = self.settings.get("player", {}).get("min_volume", 0)
        
        self.volume = max(self.volume - step, min_vol)
        self.set_volume(self.volume)
        print(f"Volume: {self.volume}%")
    
    def setup_alsa(self):
        """Setup ALSA audio control."""
        mixer_name = self.settings.get("audio", {}).get("mixer", "PCM")
        try:
            self.mixer = alsaaudio.Mixer(mixer_name)
            print(f"ALSA mixer initialized: {mixer_name}")
        except Exception as e:
            print(f"Warning: Could not initialize ALSA mixer: {e}")
            self.mixer = None
    
    def set_volume(self, volume: int):
        """Set the system volume."""
        if HAS_ALSA and self.mixer:
            try:
                # ALSA volume is 0-100
                self.mixer.setvolume(volume)
            except Exception as e:
                print(f"Error setting ALSA volume: {e}")
        
        # Also use amixer as fallback
        try:
            subprocess.run(["amixer", "set", "PCM", f"{volume}%"], check=False)
        except:
            pass
    
    def play_radio_station(self, station_url: str):
        """Play an online radio station."""
        print(f"Playing radio station: {station_url}")
        
        self.stop_playback()
        cmd = ["mpg123", "-q", station_url]
        self.playback_process = subprocess.Popen(cmd)
        self.is_playing = True
    
    def add_tag_mapping(self, tag_id: str, album_path: str, name: str = None):
        """Add a new NFC tag mapping to the configuration."""
        if not name:
            name = f"Album_{len(self.tags_config.get('tags', {})) + 1}"
        
        self.tags_config.setdefault("tags", {})[tag_id] = {
            "name": name,
            "path": album_path,
            "type": "album",
            "shuffle": False,
            "volume": self.volume
        }
        
        # Save to file
        tags_file = self.config_dir / "tags.json"
        with open(tags_file, 'w') as f:
            json.dump(self.tags_config, f, indent=2)
        
        print(f"Added tag mapping: {tag_id} -> {album_path}")
    
    def discover_tags(self, scan_duration: float = 10.0):
        """Discover and register new NFC tags."""
        print(f"Scanning for NFC tags for {scan_duration} seconds...")
        print("Tap a tag to add it to your library")
        
        end_time = time.time() + scan_duration
        
        while time.time() < end_time:
            tag_id = self.read_nfc_tag()
            if tag_id:
                # Ask for album path
                album_path = input(f"Enter album path for tag {tag_id}: ")
                album_name = input(f"Enter album name (optional): ") or None
                
                self.add_tag_mapping(tag_id, album_path, album_name)
                print(f"Tag {tag_id} registered!")
                
                # Wait before scanning for another tag
                time.sleep(2)
            
            time.sleep(0.5)
    
    def cleanup(self):
        """Clean up resources."""
        print("Cleaning up...")
        
        # Stop playback
        self.stop_playback()
        
        # Stop threads
        self.stop_event.set()
        
        # Cleanup GPIO
        if HAS_GPIO:
            GPIO.cleanup()
        
        print("Cleanup complete")
    
    def run(self):
        """Main run loop."""
        print("=" * 60)
        print("NFC Music Player")
        print("=" * 60)
        print(f"Music root: {self.music_root}")
        print(f"Loaded {len(self.tags_config.get('tags', {}))} tag mappings")
        print("Press Ctrl+C to exit")
        print("-" * 60)
        
        try:
            # Keep running until interrupted
            while not self.stop_event.is_set():
                time.sleep(1)
                
        except KeyboardInterrupt:
            print("\nShutting down...")
        finally:
            self.cleanup()


def main():
    """Main entry point."""
    # Parse command line arguments
    import argparse
    
    parser = argparse.ArgumentParser(description="NFC Music Player")
    parser.add_argument("--config", type=str, default="config", help="Config directory")
    parser.add_argument("--music", type=str, default="music", help="Music root directory")
    parser.add_argument("--discover", action="store_true", help="Discover and register new NFC tags")
    parser.add_argument("--scan-time", type=float, default=10.0, help="Duration to scan for tags in discover mode")
    
    args = parser.parse_args()
    
    # Create player instance
    player = NFCPlayer(config_dir=args.config, music_root=args.music)
    
    if args.discover:
        # Discover mode: register new tags
        player.discover_tags(scan_duration=args.scan_time)
        player.cleanup()
    else:
        # Normal mode: run the player
        player.run()


if __name__ == "__main__":
    main()
