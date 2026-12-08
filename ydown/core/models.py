"""Domain data models for YDown."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class MediaMode(str, Enum):
    VIDEO = "video"
    AUDIO = "audio"


class UrlKind(str, Enum):
    EMPTY = "empty"
    INVALID = "invalid"
    VIDEO = "video"
    PLAYLIST = "playlist"
    VIDEO_IN_PLAYLIST = "video_in_playlist"


@dataclass(frozen=True)
class DownloadRequest:
    url: str
    output_dir: Path
    mode: MediaMode = MediaMode.VIDEO
    resolution: str = "1080"       # "best", "2160", "1440", "1080", "720", "480", "360"
    audio_format: str = "mp3"      # "mp3", "m4a", "opus", "flac"
    audio_quality: str = "0"       # "0" (best), "320K", "192K", "128K"
    download_playlist: bool = False
    number_playlist: bool = True


@dataclass(frozen=True)
class ProgressState:
    phase: str = "idle"            # idle, preparing, downloading, postprocessing, finished, cancelled, error
    percent: float = 0.0
    indeterminate: bool = False
    speed: str = ""
    eta: str = ""
    title: str = ""
    item_index: int | None = None
    item_total: int | None = None
    message: str = ""
