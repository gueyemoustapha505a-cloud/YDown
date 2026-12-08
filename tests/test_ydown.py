"""Automated tests for YDown core logic, yt-dlp command building, progress parsing, and 9:16 UI."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ydown.config import ASPECT_RATIO, SettingsStore
from ydown.core.command_builder import (
    POSTPROCESS_PREFIX,
    PROGRESS_PREFIX,
    build_output_template,
    build_ytdlp_command,
    classify_url,
)
from ydown.core.downloader import parse_ytdlp_line
from ydown.core.models import DownloadRequest, MediaMode, ProgressState, UrlKind
from ydown.core.ytdlp_manager import find_ytdlp, get_ytdlp_binary_name


class TestUrlClassification(unittest.TestCase):
    def test_classify_empty_and_invalid(self) -> None:
        self.assertEqual(classify_url(""), UrlKind.EMPTY)
        self.assertEqual(classify_url("   "), UrlKind.EMPTY)
        self.assertEqual(classify_url("not a url"), UrlKind.INVALID)
        self.assertEqual(classify_url("https://www.youtube.com/"), UrlKind.INVALID)

    def test_classify_single_videos(self) -> None:
        self.assertEqual(classify_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ"), UrlKind.VIDEO)
        self.assertEqual(classify_url("https://youtu.be/dQw4w9WgXcQ"), UrlKind.VIDEO)
        self.assertEqual(classify_url("https://www.youtube.com/shorts/abc12345"), UrlKind.VIDEO)

    def test_classify_playlists(self) -> None:
        self.assertEqual(
            classify_url("https://www.youtube.com/playlist?list=PL1234567890"),
            UrlKind.PLAYLIST,
        )
        self.assertEqual(
            classify_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ&list=PL1234567890"),
            UrlKind.VIDEO_IN_PLAYLIST,
        )


class TestCommandBuilder(unittest.TestCase):
    def test_single_video_1080p_command(self) -> None:
        req = DownloadRequest(
            url="https://youtu.be/dQw4w9WgXcQ",
            output_dir=Path("/tmp/out"),
            mode=MediaMode.VIDEO,
            resolution="1080",
            download_playlist=False,
        )
        cmd = build_ytdlp_command("yt-dlp", req, has_ffmpeg=True)
        self.assertIn("--no-playlist", cmd)
        self.assertIn("--merge-output-format", cmd)
        self.assertIn("mp4", cmd)
        fmt = cmd[cmd.index("-f") + 1]
        self.assertIn("height<=1080", fmt)
        self.assertEqual(cmd[cmd.index("-o") + 1], "%(title)s.%(ext)s")

    def test_numbered_playlist_video_command(self) -> None:
        req = DownloadRequest(
            url="https://www.youtube.com/playlist?list=PL999",
            output_dir=Path("/tmp/out"),
            mode=MediaMode.VIDEO,
            resolution="720",
            download_playlist=True,
            number_playlist=True,
        )
        cmd = build_ytdlp_command("yt-dlp", req, has_ffmpeg=True)
        self.assertIn("--yes-playlist", cmd)
        self.assertIn("--ignore-errors", cmd)
        template = build_output_template(req)
        self.assertIn("playlist_index", template)
        self.assertIn("02d", template)

    def test_unnumbered_playlist_audio_command(self) -> None:
        req = DownloadRequest(
            url="https://www.youtube.com/playlist?list=PL999",
            output_dir=Path("/tmp/out"),
            mode=MediaMode.AUDIO,
            audio_format="mp3",
            audio_quality="320K",
            download_playlist=True,
            number_playlist=False,
        )
        cmd = build_ytdlp_command("yt-dlp", req, has_ffmpeg=True)
        self.assertIn("-x", cmd)
        self.assertIn("--audio-format", cmd)
        self.assertIn("mp3", cmd)
        self.assertIn("--audio-quality", cmd)
        self.assertIn("320K", cmd)
        template = build_output_template(req)
        self.assertNotIn("playlist_index", template)

    def test_no_ffmpeg_fallback(self) -> None:
        req = DownloadRequest(
            url="https://youtu.be/abc",
            output_dir=Path("/tmp/out"),
            mode=MediaMode.AUDIO,
        )
        cmd = build_ytdlp_command("yt-dlp", req, has_ffmpeg=False)
        self.assertNotIn("-x", cmd)


class TestProgressParser(unittest.TestCase):
    def test_parse_structured_progress_line(self) -> None:
        state = ProgressState()
        line = f"{PROGRESS_PREFIX} 42.5%| 5.42MiB/s|00:18|Cool Video Title|3|12"
        updated = parse_ytdlp_line(line, state)
        self.assertIsNotNone(updated)
        assert updated is not None
        self.assertEqual(updated.phase, "downloading")
        self.assertAlmostEqual(updated.percent, 42.5)
        self.assertEqual(updated.speed, "5.42MiB/s")
        self.assertEqual(updated.eta, "00:18")
        self.assertEqual(updated.title, "Cool Video Title")
        self.assertEqual(updated.item_index, 3)
        self.assertEqual(updated.item_total, 12)

    def test_parse_postprocess_line(self) -> None:
        state = ProgressState(title="My Track", item_index=1, item_total=5)
        updated = parse_ytdlp_line(f"{POSTPROCESS_PREFIX}started|My Track", state)
        self.assertIsNotNone(updated)
        assert updated is not None
        self.assertEqual(updated.phase, "postprocessing")
        self.assertTrue(updated.indeterminate)

    def test_parse_playlist_item_line(self) -> None:
        state = ProgressState()
        updated = parse_ytdlp_line("[download] Downloading item 4 of 20", state)
        self.assertIsNotNone(updated)
        assert updated is not None
        self.assertEqual(updated.item_index, 4)
        self.assertEqual(updated.item_total, 20)


class TestYtdlpManager(unittest.TestCase):
    def test_find_managed_binary_first(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp)
            fake_bin = bin_dir / get_ytdlp_binary_name()
            fake_bin.write_bytes(b"binary-content")
            found = find_ytdlp(bin_dir=bin_dir)
            self.assertEqual(found, fake_bin)

    def test_find_returns_none_when_absent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with patch("ydown.core.ytdlp_manager.shutil.which", return_value=None):
                self.assertIsNone(find_ytdlp(bin_dir=Path(tmp)))


class TestUIWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication

        cls._app = QApplication.instance() or QApplication(sys.argv)

    def test_window_strict_9_16_and_interactions(self) -> None:
        from ydown.ui.main_window import YDownWindow

        with tempfile.TemporaryDirectory() as tmp:
            store = SettingsStore(path=Path(tmp) / "settings.json")
            win = YDownWindow(settings=store, auto_setup=False)

            # Check strict 9:16 aspect ratio
            ratio = win.width() / win.height()
            self.assertAlmostEqual(ratio, ASPECT_RATIO, places=2)

            # Simulate yt-dlp ready
            win._on_setup_ready("yt-dlp", True)
            self.assertTrue(win._engine_ready)

            # Paste playlist URL -> auto-detects playlist & toggles full playlist
            win._url_input.setText("https://www.youtube.com/playlist?list=PLTEST123")
            self.assertTrue(win._playlist_toggle.isChecked())
            self.assertIn("Playlist", win._action_btn.text())

            # Switch to Audio mode
            win._mode_switch.set_mode("audio", emit=True)
            self.assertEqual(win._quality_stack.currentIndex(), 1)
            self.assertIn("Audio", win._action_btn.text())

            win.close()


if __name__ == "__main__":
    unittest.main()
