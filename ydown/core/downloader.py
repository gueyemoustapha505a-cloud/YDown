"""Threaded yt-dlp subprocess runner with real-time progress parsing."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from ydown.core.command_builder import (
    POSTPROCESS_PREFIX,
    PROGRESS_PREFIX,
    build_ytdlp_command,
)
from ydown.core.models import DownloadRequest, ProgressState


_ITEM_RE = re.compile(r"\[download\]\s+Downloading item\s+(\d+)\s+of\s+(\d+)", re.IGNORECASE)
_STD_PROG_RE = re.compile(
    r"\[download\]\s+(\d+(?:\.\d+)?)%.*?(?:at\s+(\S+))?.*?(?:ETA\s+(\S+))?",
    re.IGNORECASE,
)
_DEST_RE = re.compile(r"\[download\]\s+Destination:\s+(.+)", re.IGNORECASE)
_ALREADY_RE = re.compile(r"\[download\]\s+(.+?)\s+has already been downloaded", re.IGNORECASE)


def _clean_field(value: str) -> str:
    cleaned = value.strip()
    if cleaned in ("", "NA", "None", "Unknown"):
        return ""
    return cleaned


def _parse_int(value: str) -> int | None:
    cleaned = _clean_field(value)
    if cleaned.isdigit():
        return int(cleaned)
    return None


def _parse_percent(value: str) -> float | None:
    cleaned = _clean_field(value).replace("%", "").strip()
    try:
        return max(0.0, min(100.0, float(cleaned)))
    except ValueError:
        return None


def parse_ytdlp_line(line: str, current: ProgressState) -> ProgressState | None:
    """Parse a single stdout line from yt-dlp and return an updated ProgressState if relevant."""
    text = line.strip()
    if not text:
        return None

    # 1. Structured download progress line
    if text.startswith(PROGRESS_PREFIX):
        parts = text[len(PROGRESS_PREFIX):].split("|", 5)
        if len(parts) == 6:
            pct_str, speed_str, eta_str, title_str, idx_str, total_str = parts
            pct = _parse_percent(pct_str)
            speed = _clean_field(speed_str)
            eta = _clean_field(eta_str)
            title = _clean_field(title_str) or current.title
            idx = _parse_int(idx_str) or current.item_index
            total = _parse_int(total_str) or current.item_total
            return ProgressState(
                phase="downloading",
                percent=pct if pct is not None else current.percent,
                indeterminate=pct is None,
                speed=speed,
                eta=eta,
                title=title,
                item_index=idx,
                item_total=total,
                message="Downloading...",
            )

    # 2. Structured post-processing line (merging video+audio or converting audio)
    if text.startswith(POSTPROCESS_PREFIX):
        parts = text[len(POSTPROCESS_PREFIX):].split("|", 1)
        if len(parts) == 2:
            status_str, title_str = parts
            title = _clean_field(title_str) or current.title
            status = _clean_field(status_str).lower()
            if status == "finished":
                return ProgressState(
                    phase="downloading",
                    percent=100.0,
                    indeterminate=False,
                    title=title,
                    item_index=current.item_index,
                    item_total=current.item_total,
                    message="Finalized item",
                )
            return ProgressState(
                phase="postprocessing",
                percent=100.0,
                indeterminate=True,
                title=title,
                item_index=current.item_index,
                item_total=current.item_total,
                message="Processing media...",
            )

    # 3. Playlist item counter fallback
    item_match = _ITEM_RE.search(text)
    if item_match:
        idx = int(item_match.group(1))
        total = int(item_match.group(2))
        return ProgressState(
            phase="preparing",
            percent=0.0,
            indeterminate=True,
            title=current.title,
            item_index=idx,
            item_total=total,
            message=f"Preparing item {idx} of {total}...",
        )

    # 4. Destination filename fallback
    dest_match = _DEST_RE.search(text)
    if dest_match:
        stem = Path(dest_match.group(1).strip()).stem
        return ProgressState(
            phase="downloading",
            percent=0.0,
            indeterminate=False,
            title=stem,
            item_index=current.item_index,
            item_total=current.item_total,
            message="Downloading...",
        )

    # 5. Already downloaded
    already_match = _ALREADY_RE.search(text)
    if already_match:
        stem = Path(already_match.group(1).strip()).stem
        return ProgressState(
            phase="downloading",
            percent=100.0,
            indeterminate=False,
            title=stem,
            item_index=current.item_index,
            item_total=current.item_total,
            message="Already downloaded",
        )

    # 6. Merger / ExtractAudio fallback
    if text.startswith(("[Merger]", "[ExtractAudio]", "[VideoRemuxer]")):
        return ProgressState(
            phase="postprocessing",
            percent=100.0,
            indeterminate=True,
            title=current.title,
            item_index=current.item_index,
            item_total=current.item_total,
            message="Merging & converting...",
        )

    # 7. Standard yt-dlp progress line fallback
    prog_match = _STD_PROG_RE.search(text)
    if prog_match:
        pct = float(prog_match.group(1))
        speed = _clean_field(prog_match.group(2) or "")
        eta = _clean_field(prog_match.group(3) or "")
        return ProgressState(
            phase="downloading",
            percent=pct,
            indeterminate=False,
            speed=speed,
            eta=eta,
            title=current.title,
            item_index=current.item_index,
            item_total=current.item_total,
            message="Downloading...",
        )

    return None


def _terminate_process_tree(proc: subprocess.Popen[str]) -> None:
    """Terminate subprocess and any child ffmpeg processes cleanly."""
    if proc.poll() is not None:
        return
    if sys.platform == "win32":
        try:
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW,
                timeout=5,
                check=False,
            )
            return
        except Exception:
            pass
    try:
        proc.terminate()
        proc.wait(timeout=3)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


class DownloadWorker(QThread):
    """Runs yt-dlp in a background thread and streams live progress updates."""

    progress_updated = Signal(object)  # ProgressState
    finished_ok = Signal(str)          # summary message
    failed = Signal(str)               # error message
    cancelled = Signal()

    def __init__(
        self,
        ytdlp_path: str | Path,
        request: DownloadRequest,
        has_ffmpeg: bool = True,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._ytdlp_path = Path(ytdlp_path)
        self._request = request
        self._has_ffmpeg = has_ffmpeg
        self._cancel_requested = False
        self._process: subprocess.Popen[str] | None = None

    def cancel(self) -> None:
        self._cancel_requested = True
        proc = self._process
        if proc is not None:
            _terminate_process_tree(proc)

    def run(self) -> None:
        output_dir = Path(self._request.output_dir)
        try:
            output_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            self.failed.emit(f"Cannot access destination folder: {exc}")
            return

        cmd = build_ytdlp_command(self._ytdlp_path, self._request, has_ffmpeg=self._has_ffmpeg)

        state = ProgressState(
            phase="preparing",
            percent=0.0,
            indeterminate=True,
            message="Fetching media info...",
        )
        self.progress_updated.emit(state)

        creationflags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"

        last_error_line = ""

        try:
            self._process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                creationflags=creationflags,
                env=env,
            )

            assert self._process.stdout is not None
            for raw_line in self._process.stdout:
                if self._cancel_requested:
                    break
                line = raw_line.strip()
                if not line:
                    continue

                if line.startswith("ERROR:"):
                    last_error_line = line[len("ERROR:"):].strip()

                updated = parse_ytdlp_line(line, state)
                if updated is not None:
                    state = updated
                    self.progress_updated.emit(state)

            return_code = self._process.wait()

            if self._cancel_requested:
                self.cancelled.emit()
                return

            if return_code == 0:
                summary = "Playlist download complete" if (
                    self._request.download_playlist and (state.item_total or 0) > 1
                ) else "Download complete"
                self.finished_ok.emit(summary)
            else:
                msg = last_error_line or f"yt-dlp exited with code {return_code}."
                # Simplify overly verbose yt-dlp error prefixes
                if ";" in msg and len(msg) > 120:
                    msg = msg.split(";", 1)[0].strip()
                self.failed.emit(msg)
        except FileNotFoundError:
            self.failed.emit("yt-dlp executable could not be found.")
        except Exception as exc:
            if self._cancel_requested:
                self.cancelled.emit()
            else:
                self.failed.emit(str(exc))
        finally:
            self._process = None
