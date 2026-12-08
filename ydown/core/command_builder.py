"""YouTube URL inspection and yt-dlp command builder."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import parse_qs, urlparse

from ydown.core.models import DownloadRequest, MediaMode, UrlKind


YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
    "www.youtu.be",
    "youtube-nocookie.com",
    "www.youtube-nocookie.com",
}

PROGRESS_PREFIX = "YDOWN_PROG|"
POSTPROCESS_PREFIX = "YDOWN_POST|"


def classify_url(raw_url: str) -> UrlKind:
    """Inspect a pasted URL and identify whether it is a YouTube video or playlist."""
    url = raw_url.strip()
    if not url:
        return UrlKind.EMPTY

    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return UrlKind.INVALID

    host = parsed.netloc.lower().split(":")[0]
    path = parsed.path.rstrip("/")
    query = parse_qs(parsed.query)
    has_list = bool(query.get("list"))

    if host in YOUTUBE_HOSTS:
        if path == "/playlist" and has_list:
            return UrlKind.PLAYLIST
        if has_list and (query.get("v") or host.endswith("youtu.be") or path.startswith("/shorts/")):
            return UrlKind.VIDEO_IN_PLAYLIST
        if has_list:
            return UrlKind.PLAYLIST
        if (
            query.get("v")
            or (host.endswith("youtu.be") and len(path) > 1)
            or path.startswith(("/shorts/", "/live/", "/embed/"))
        ):
            return UrlKind.VIDEO
        return UrlKind.INVALID

    # Allow other direct URLs supported by yt-dlp? Keep validation friendly:
    # if it has a valid http/https host, classify as VIDEO (or PLAYLIST if list= param).
    if "." in host:
        return UrlKind.VIDEO_IN_PLAYLIST if has_list else UrlKind.VIDEO

    return UrlKind.INVALID


def build_output_template(request: DownloadRequest) -> str:
    """Build the yt-dlp output filename template respecting playlist numbering."""
    if request.download_playlist:
        if request.number_playlist:
            # Places playlist items inside a playlist subfolder with 01 - Title numbering,
            # while safely saving directly in output_dir if yt-dlp resolves a single video.
            return "%(playlist_title|.)s/%(playlist_index&{:02d} - |)s%(title)s.%(ext)s"
        return "%(playlist_title|.)s/%(title)s.%(ext)s"
    return "%(title)s.%(ext)s"


def build_video_format_selector(resolution: str, has_ffmpeg: bool) -> str:
    """Build yt-dlp -f format selector for the chosen video resolution."""
    if resolution == "best":
        if has_ffmpeg:
            return "bv*[ext=mp4]+ba[ext=m4a]/bv*+ba/b"
        return "b[ext=mp4]/b"

    height = resolution
    if has_ffmpeg:
        return (
            f"bv*[height<={height}][ext=mp4]+ba[ext=m4a]/"
            f"bv*[height<={height}]+ba/"
            f"b[height<={height}][ext=mp4]/"
            f"b[height<={height}]/b"
        )
    return f"b[height<={height}][ext=mp4]/b[height<={height}]/b"


def build_ytdlp_command(
    ytdlp_path: str | Path,
    request: DownloadRequest,
    has_ffmpeg: bool = True,
) -> list[str]:
    """Assemble the complete yt-dlp argument list for a download request."""
    output_dir = Path(request.output_dir)
    template = build_output_template(request)

    cmd: list[str] = [
        str(ytdlp_path),
        "--newline",
        "--progress",
        "--no-colors",
        "--no-warnings",
        "--progress-template",
        (
            f"download:{PROGRESS_PREFIX}"
            "%(progress._percent_str)s|"
            "%(progress._speed_str)s|"
            "%(progress._eta_str)s|"
            "%(info.title)s|"
            "%(info.playlist_index)s|"
            "%(info.n_entries)s"
        ),
        "--progress-template",
        f"postprocess:{POSTPROCESS_PREFIX}%(progress.status)s|%(info.title)s",
        "-P",
        str(output_dir),
        "-o",
        template,
    ]

    if request.download_playlist:
        cmd.extend(["--yes-playlist", "--ignore-errors"])
    else:
        cmd.append("--no-playlist")

    if request.mode == MediaMode.AUDIO:
        if has_ffmpeg:
            cmd.extend([
                "-f",
                "ba/b",
                "-x",
                "--audio-format",
                request.audio_format,
                "--audio-quality",
                request.audio_quality,
            ])
        else:
            cmd.extend(["-f", "ba[ext=m4a]/ba/b"])
    else:
        fmt = build_video_format_selector(request.resolution, has_ffmpeg=has_ffmpeg)
        cmd.extend(["-f", fmt])
        if has_ffmpeg:
            cmd.extend(["--merge-output-format", "mp4"])

    cmd.append(request.url.strip())
    return cmd
