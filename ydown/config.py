"""Application constants and persistent user settings for YDown."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any


APP_NAME = "YDown"
APP_VERSION = "1.0.0"

# Strict 9:16 portrait dimensions
BASE_WIDTH = 450
BASE_HEIGHT = 800
ASPECT_RATIO = 9 / 16

VIDEO_RESOLUTIONS: list[tuple[str, str]] = [
    ("best", "Best Available"),
    ("2160", "2160p"),
    ("1440", "1440p"),
    ("1080", "1080p"),
    ("720", "720p"),
    ("480", "480p"),
    ("360", "360p"),
]

AUDIO_FORMATS: list[tuple[str, str]] = [
    ("mp3", "MP3"),
    ("m4a", "M4A"),
    ("opus", "OPUS"),
    ("flac", "FLAC"),
]

AUDIO_QUALITIES: list[tuple[str, str]] = [
    ("0", "Best"),
    ("320K", "320k"),
    ("192K", "192k"),
    ("128K", "128k"),
]


def get_app_data_dir() -> Path:
    """Return the platform-appropriate directory for YDown binaries and settings."""
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA")
        root = Path(base) if base else (Path.home() / "AppData" / "Local")
        path = root / APP_NAME
    elif sys.platform == "darwin":
        path = Path.home() / "Library" / "Application Support" / APP_NAME
    else:
        xdg = os.environ.get("XDG_DATA_HOME")
        root = Path(xdg) if xdg else (Path.home() / ".local" / "share")
        path = root / APP_NAME.lower()
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_bin_dir() -> Path:
    """Return the managed binary folder for downloaded yt-dlp."""
    bin_dir = get_app_data_dir() / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    return bin_dir


def get_default_download_dir() -> Path:
    """Return the user's Downloads directory (or home fallback)."""
    downloads = Path.home() / "Downloads"
    if downloads.exists():
        return downloads
    return Path.home()


class SettingsStore:
    """Simple JSON settings persistence for YDown."""

    def __init__(self, path: Path | None = None) -> None:
        self._path = path or (get_app_data_dir() / "settings.json")
        self._data: dict[str, Any] = self._load()

    def _defaults(self) -> dict[str, Any]:
        return {
            "output_dir": str(get_default_download_dir()),
            "mode": "video",
            "resolution": "1080",
            "audio_format": "mp3",
            "audio_quality": "0",
            "download_playlist": False,
            "number_playlist": True,
        }

    def _load(self) -> dict[str, Any]:
        defaults = self._defaults()
        if not self._path.exists():
            return defaults
        try:
            loaded = json.loads(self._path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                defaults.update(loaded)
        except (OSError, json.JSONDecodeError):
            pass
        return defaults

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self._data[key] = value
        self.save()

    def update(self, values: dict[str, Any]) -> None:
        self._data.update(values)
        self.save()

    def save(self) -> None:
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._path.write_text(json.dumps(self._data, indent=2), encoding="utf-8")
        except OSError:
            pass
