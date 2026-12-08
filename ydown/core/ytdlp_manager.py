"""Detect and automatically download yt-dlp (and detect ffmpeg)."""

from __future__ import annotations

import os
import shutil
import stat
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QThread, Signal

from ydown.config import get_bin_dir


YTDLP_RELEASE_BASE = "https://github.com/yt-dlp/yt-dlp/releases/latest/download"


def get_ytdlp_binary_name() -> str:
    if sys.platform == "win32":
        return "yt-dlp.exe"
    return "yt-dlp"


def get_ytdlp_download_url() -> str:
    if sys.platform == "win32":
        return f"{YTDLP_RELEASE_BASE}/yt-dlp.exe"
    if sys.platform == "darwin":
        return f"{YTDLP_RELEASE_BASE}/yt-dlp_macos"
    return f"{YTDLP_RELEASE_BASE}/yt-dlp"


def get_managed_ytdlp_path(bin_dir: Path | None = None) -> Path:
    target_dir = bin_dir or get_bin_dir()
    return target_dir / get_ytdlp_binary_name()


def find_ytdlp(bin_dir: Path | None = None) -> Path | None:
    """Locate yt-dlp in managed YDown bin directory first, then on system PATH."""
    managed = get_managed_ytdlp_path(bin_dir)
    if managed.is_file() and managed.stat().st_size > 0:
        return managed

    system_path = shutil.which("yt-dlp")
    if system_path:
        p = Path(system_path)
        if p.is_file():
            return p

    return None


def find_ffmpeg(bin_dir: Path | None = None) -> Path | None:
    """Locate ffmpeg in managed bin directory or system PATH."""
    exe_name = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"
    managed = (bin_dir or get_bin_dir()) / exe_name
    if managed.is_file() and managed.stat().st_size > 0:
        return managed

    system_path = shutil.which("ffmpeg")
    if system_path:
        return Path(system_path)
    return None


def download_ytdlp(
    bin_dir: Path | None = None,
    progress_callback: Callable[[float, int, int], None] | None = None,
    timeout: int = 30,
) -> Path:
    """Download the official latest yt-dlp standalone binary atomically."""
    target_dir = bin_dir or get_bin_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = get_managed_ytdlp_path(target_dir)
    tmp_path = target_path.with_suffix(target_path.suffix + ".part")

    url = get_ytdlp_download_url()
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "YDown/1.0 (https://github.com/yt-dlp/yt-dlp)"},
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            total_header = response.headers.get("Content-Length")
            total_bytes = int(total_header) if total_header and total_header.isdigit() else 0
            downloaded = 0
            chunk_size = 64 * 1024

            with tmp_path.open("wb") as out_file:
                while True:
                    chunk = response.read(chunk_size)
                    if not chunk:
                        break
                    out_file.write(chunk)
                    downloaded += len(chunk)
                    if progress_callback:
                        pct = (downloaded / total_bytes * 100.0) if total_bytes > 0 else -1.0
                        progress_callback(pct, downloaded, total_bytes)

        if tmp_path.stat().st_size == 0:
            raise RuntimeError("Downloaded yt-dlp binary is empty.")

        if sys.platform != "win32":
            mode = tmp_path.stat().st_mode
            tmp_path.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

        os.replace(tmp_path, target_path)
        return target_path
    except Exception:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise


class YtdlpSetupWorker(QThread):
    """Background worker that verifies yt-dlp availability and downloads it if absent."""

    status_changed = Signal(str)
    download_progress = Signal(float, int, int)  # percent (-1 if unknown), downloaded, total
    ready = Signal(str, bool)                  # ytdlp_path, has_ffmpeg
    failed = Signal(str)

    def __init__(self, bin_dir: Path | None = None, parent=None) -> None:
        super().__init__(parent)
        self._bin_dir = bin_dir

    def run(self) -> None:
        try:
            self.status_changed.emit("Checking yt-dlp...")
            has_ffmpeg = find_ffmpeg(self._bin_dir) is not None
            ytdlp_path = find_ytdlp(self._bin_dir)

            if ytdlp_path is not None:
                self.ready.emit(str(ytdlp_path), has_ffmpeg)
                return

            self.status_changed.emit("Downloading yt-dlp...")
            ytdlp_path = download_ytdlp(
                bin_dir=self._bin_dir,
                progress_callback=lambda pct, done, total: self.download_progress.emit(pct, done, total),
            )
            self.ready.emit(str(ytdlp_path), has_ffmpeg)
        except urllib.error.URLError as exc:
            self.failed.emit(f"Network error while downloading yt-dlp: {exc.reason}")
        except Exception as exc:
            self.failed.emit(f"Failed to prepare yt-dlp: {exc}")
