"""Main 9:16 portrait window for YDown."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, QObject, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QFontMetrics, QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ydown.config import (
    APP_NAME,
    ASPECT_RATIO,
    AUDIO_FORMATS,
    AUDIO_QUALITIES,
    BASE_HEIGHT,
    BASE_WIDTH,
    SettingsStore,
    VIDEO_RESOLUTIONS,
)
from ydown.core.command_builder import classify_url
from ydown.core.downloader import DownloadWorker
from ydown.core.models import DownloadRequest, MediaMode, ProgressState, UrlKind
from ydown.core.ytdlp_manager import YtdlpSetupWorker
from ydown.ui.icons import icon_size, render_svg_pixmap, svg_icon
from ydown.ui.theme import COLORS, build_stylesheet
from ydown.ui.widgets import (
    SegmentedModeSwitch,
    SmoothProgressBar,
    TitleBar,
    ToggleSwitch,
)


def _format_bytes_mb(num_bytes: int) -> str:
    return f"{num_bytes / (1024 * 1024):.1f} MB"


class YDownWindow(QWidget):
    """Strict 9:16 portrait YouTube Video & Audio Downloader window."""

    def __init__(self, settings: SettingsStore | None = None, auto_setup: bool = True) -> None:
        super().__init__()
        self._settings = settings or SettingsStore()
        self._ytdlp_path: str | None = None
        self._has_ffmpeg: bool = False
        self._engine_ready: bool = False
        self._is_downloading: bool = False
        self._setup_worker: YtdlpSetupWorker | None = None
        self._download_worker: DownloadWorker | None = None
        self._output_dir = Path(self._settings.get("output_dir", str(Path.home() / "Downloads")))
        self._full_progress_title = "Ready to download"

        self._configure_window()
        self._build_ui()
        self._restore_state()
        self._connect_signals()
        self._refresh_action_button()

        if auto_setup:
            self.start_ytdlp_check()

    def _configure_window(self) -> None:
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(svg_icon("logo", size=32, color=COLORS["accent"]))
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Window
            | Qt.WindowType.WindowMinimizeButtonHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet(build_stylesheet())

        # Maintain strict 9:16 portrait aspect ratio, scaling cleanly to fit shorter screens
        target_w, target_h = BASE_WIDTH, BASE_HEIGHT
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            max_h = avail.height() - 18
            if max_h < target_h and max_h >= 680:
                target_h = max_h
                target_w = int(round(target_h * ASPECT_RATIO))

        self.setFixedSize(target_w, target_h)

        if screen is not None:
            avail = screen.availableGeometry()
            self.move(
                avail.x() + (avail.width() - target_w) // 2,
                avail.y() + (avail.height() - target_h) // 2,
            )

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self._shell = QFrame()
        self._shell.setObjectName("MainShell")
        outer.addWidget(self._shell)

        shell_layout = QVBoxLayout(self._shell)
        shell_layout.setContentsMargins(0, 0, 0, 0)
        shell_layout.setSpacing(0)

        # Frameless Title Bar
        self._title_bar = TitleBar()
        shell_layout.addWidget(self._title_bar)

        # Body Content
        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(20, 10, 20, 16)
        body_layout.setSpacing(10)
        shell_layout.addWidget(body, 1)

        # 1. URL Input Section
        body_layout.addWidget(self._build_url_section())

        # 2. Format Mode Switch (Video / Audio)
        body_layout.addWidget(self._build_mode_section())

        # 3. Quality / Resolution Selector
        body_layout.addWidget(self._build_quality_section())

        # 4. Playlist Options Card
        body_layout.addWidget(self._build_playlist_section())

        # 5. Destination Folder Card
        body_layout.addWidget(self._build_destination_section())

        body_layout.addStretch(1)

        # 6. Real-Time Progress Card
        body_layout.addWidget(self._build_progress_section())

        # 7. Primary Download Action Button
        self._action_btn = QPushButton(" Download Video")
        self._action_btn.setObjectName("PrimaryButton")
        self._action_btn.setFixedHeight(44)
        self._action_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._action_btn.setIconSize(icon_size(18))
        body_layout.addWidget(self._action_btn)

    def _section_header(self, text: str, right_widget: QWidget | None = None) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setContentsMargins(2, 0, 2, 0)
        row.setSpacing(8)
        label = QLabel(text)
        label.setProperty("role", "sectionLabel")
        row.addWidget(label)
        row.addStretch(1)
        if right_widget is not None:
            row.addWidget(right_widget)
        return row

    def _build_url_section(self) -> QWidget:
        section = QWidget()
        layout = QVBoxLayout(section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)

        self._url_badge = QLabel("PLAYLIST")
        self._url_badge.setProperty("role", "badge")
        self._url_badge.setVisible(False)
        layout.addLayout(self._section_header("YOUTUBE LINK", self._url_badge))

        self._url_box = QFrame()
        self._url_box.setObjectName("UrlBox")
        self._url_box.setFixedHeight(40)
        box_layout = QHBoxLayout(self._url_box)
        box_layout.setContentsMargins(10, 4, 5, 4)
        box_layout.setSpacing(5)

        self._url_input = QLineEdit()
        self._url_input.setObjectName("UrlInput")
        self._url_input.setPlaceholderText("Paste video or playlist URL...")
        self._url_input.installEventFilter(self)

        self._clear_btn = QPushButton()
        self._clear_btn.setProperty("role", "ghostIcon")
        self._clear_btn.setFixedSize(26, 26)
        self._clear_btn.setIcon(svg_icon("clear", size=14, color=COLORS["text_muted"]))
        self._clear_btn.setIconSize(icon_size(14))
        self._clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._clear_btn.setToolTip("Clear link")
        self._clear_btn.setVisible(False)

        self._paste_btn = QPushButton(" Paste")
        self._paste_btn.setProperty("role", "inlineAction")
        self._paste_btn.setFixedHeight(28)
        self._paste_btn.setIcon(svg_icon("paste", size=13, color=COLORS["text_secondary"]))
        self._paste_btn.setIconSize(icon_size(13))
        self._paste_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        box_layout.addWidget(self._url_input, 1)
        box_layout.addWidget(self._clear_btn)
        box_layout.addWidget(self._paste_btn)

        layout.addWidget(self._url_box)
        return section

    def _build_mode_section(self) -> QWidget:
        section = QWidget()
        layout = QVBoxLayout(section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)

        layout.addLayout(self._section_header("FORMAT"))
        self._mode_switch = SegmentedModeSwitch()
        layout.addWidget(self._mode_switch)
        return section

    def _build_quality_section(self) -> QWidget:
        section = QWidget()
        layout = QVBoxLayout(section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)

        self._quality_header_label = QLabel("RESOLUTION")
        self._quality_header_label.setProperty("role", "sectionLabel")
        self._quality_hint = QLabel("")
        self._quality_hint.setProperty("role", "subtext")

        header = QHBoxLayout()
        header.setContentsMargins(2, 0, 2, 0)
        header.addWidget(self._quality_header_label)
        header.addStretch(1)
        header.addWidget(self._quality_hint)
        layout.addLayout(header)

        self._quality_stack = QStackedWidget()
        self._quality_stack.setFixedHeight(108)

        # Page 0: Video Resolutions
        video_page = QWidget()
        video_layout = QVBoxLayout(video_page)
        video_layout.setContentsMargins(0, 0, 0, 0)
        video_layout.setSpacing(6)

        self._res_group = QButtonGroup(self)
        self._res_group.setExclusive(True)
        self._res_buttons: dict[str, QPushButton] = {}

        # Top full-width Best Available pill
        best_val, best_label = VIDEO_RESOLUTIONS[0]
        best_btn = QPushButton(best_label)
        best_btn.setProperty("role", "optionPill")
        best_btn.setCheckable(True)
        best_btn.setFixedHeight(32)
        best_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._res_group.addButton(best_btn)
        self._res_buttons[best_val] = best_btn
        video_layout.addWidget(best_btn)

        # 2 x 3 Resolution Grid
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(7)
        grid.setVerticalSpacing(6)

        for idx, (val, label) in enumerate(VIDEO_RESOLUTIONS[1:]):
            btn = QPushButton(label)
            btn.setProperty("role", "optionPill")
            btn.setCheckable(True)
            btn.setFixedHeight(32)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self._res_group.addButton(btn)
            self._res_buttons[val] = btn
            grid.addWidget(btn, idx // 3, idx % 3)

        video_layout.addLayout(grid)
        self._quality_stack.addWidget(video_page)

        # Page 1: Audio Format & Quality
        audio_page = QWidget()
        audio_layout = QVBoxLayout(audio_page)
        audio_layout.setContentsMargins(0, 0, 0, 0)
        audio_layout.setSpacing(4)

        fmt_label = QLabel("Codec")
        fmt_label.setProperty("role", "subtext")
        audio_layout.addWidget(fmt_label)

        fmt_row = QHBoxLayout()
        fmt_row.setSpacing(7)
        self._audio_fmt_group = QButtonGroup(self)
        self._audio_fmt_group.setExclusive(True)
        self._audio_fmt_buttons: dict[str, QPushButton] = {}

        for val, label in AUDIO_FORMATS:
            btn = QPushButton(label)
            btn.setProperty("role", "optionPill")
            btn.setCheckable(True)
            btn.setFixedHeight(32)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self._audio_fmt_group.addButton(btn)
            self._audio_fmt_buttons[val] = btn
            fmt_row.addWidget(btn)
        audio_layout.addLayout(fmt_row)

        audio_layout.addSpacing(4)

        qual_label = QLabel("Bitrate")
        qual_label.setProperty("role", "subtext")
        audio_layout.addWidget(qual_label)

        qual_row = QHBoxLayout()
        qual_row.setSpacing(7)
        self._audio_qual_group = QButtonGroup(self)
        self._audio_qual_group.setExclusive(True)
        self._audio_qual_buttons: dict[str, QPushButton] = {}

        for val, label in AUDIO_QUALITIES:
            btn = QPushButton(label)
            btn.setProperty("role", "optionPill")
            btn.setCheckable(True)
            btn.setFixedHeight(32)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self._audio_qual_group.addButton(btn)
            self._audio_qual_buttons[val] = btn
            qual_row.addWidget(btn)
        audio_layout.addLayout(qual_row)

        self._quality_stack.addWidget(audio_page)
        layout.addWidget(self._quality_stack)
        return section

    def _build_playlist_section(self) -> QWidget:
        section = QWidget()
        layout = QVBoxLayout(section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)

        layout.addLayout(self._section_header("PLAYLIST"))

        card = QFrame()
        card.setProperty("role", "card")
        card.setFixedHeight(104)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(14, 9, 14, 9)
        card_layout.setSpacing(7)

        # Row 1: Download full playlist
        row1 = QHBoxLayout()
        row1.setSpacing(10)
        r1_text = QVBoxLayout()
        r1_text.setContentsMargins(0, 0, 0, 0)
        r1_text.setSpacing(1)
        r1_title = QLabel("Download full playlist")
        r1_title.setProperty("role", "rowTitle")
        r1_sub = QLabel("Fetch all entries from a playlist link")
        r1_sub.setProperty("role", "rowSubtitle")
        r1_text.addWidget(r1_title)
        r1_text.addWidget(r1_sub)
        self._playlist_toggle = ToggleSwitch(False)
        row1.addLayout(r1_text, 1)
        row1.addWidget(self._playlist_toggle, 0, Qt.AlignmentFlag.AlignVCenter)

        divider = QFrame()
        divider.setProperty("role", "divider")

        # Row 2: Number files automatically
        row2 = QHBoxLayout()
        row2.setSpacing(10)
        r2_text = QVBoxLayout()
        r2_text.setContentsMargins(0, 0, 0, 0)
        r2_text.setSpacing(1)
        self._number_title = QLabel("Number playlist items")
        self._number_title.setProperty("role", "rowTitle")
        r2_sub = QLabel("Prefix files as 01 - Title, 02 - Title")
        r2_sub.setProperty("role", "rowSubtitle")
        r2_text.addWidget(self._number_title)
        r2_text.addWidget(r2_sub)
        self._number_toggle = ToggleSwitch(True)
        row2.addLayout(r2_text, 1)
        row2.addWidget(self._number_toggle, 0, Qt.AlignmentFlag.AlignVCenter)

        card_layout.addLayout(row1)
        card_layout.addWidget(divider)
        card_layout.addLayout(row2)
        layout.addWidget(card)
        return section

    def _build_destination_section(self) -> QWidget:
        section = QWidget()
        layout = QVBoxLayout(section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)

        layout.addLayout(self._section_header("DESTINATION"))

        card = QFrame()
        card.setProperty("role", "card")
        card.setFixedHeight(42)
        row = QHBoxLayout(card)
        row.setContentsMargins(12, 4, 6, 4)
        row.setSpacing(8)

        folder_icon = QLabel()
        folder_icon.setPixmap(render_svg_pixmap("folder", size=17, color=COLORS["accent"], dpr=2.0))
        folder_icon.setFixedSize(17, 17)

        self._path_label = QLabel()
        self._path_label.setObjectName("PathLabel")
        self._path_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

        self._open_dir_btn = QPushButton()
        self._open_dir_btn.setProperty("role", "ghostIcon")
        self._open_dir_btn.setFixedSize(28, 28)
        self._open_dir_btn.setIcon(svg_icon("open_folder", size=15, color=COLORS["text_secondary"]))
        self._open_dir_btn.setIconSize(icon_size(15))
        self._open_dir_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._open_dir_btn.setToolTip("Open destination folder")

        self._browse_btn = QPushButton("Browse")
        self._browse_btn.setProperty("role", "inlineAction")
        self._browse_btn.setFixedHeight(28)
        self._browse_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        row.addWidget(folder_icon)
        row.addWidget(self._path_label, 1)
        row.addWidget(self._open_dir_btn)
        row.addWidget(self._browse_btn)

        layout.addWidget(card)
        return section

    def _build_progress_section(self) -> QWidget:
        card = QFrame()
        card.setProperty("role", "card")
        card.setFixedHeight(86)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(8)

        top_row = QHBoxLayout()
        top_row.setSpacing(8)

        self._progress_title = QLabel("Ready to download")
        self._progress_title.setObjectName("ProgressTitle")
        self._progress_title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

        self._progress_counter = QLabel("")
        self._progress_counter.setObjectName("ProgressCounter")
        self._progress_counter.setVisible(False)

        top_row.addWidget(self._progress_title, 1)
        top_row.addWidget(self._progress_counter)

        self._progress_bar = SmoothProgressBar()

        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(8)

        self._progress_percent = QLabel("0%")
        self._progress_percent.setObjectName("ProgressPercent")

        self._progress_meta = QLabel("Idle")
        self._progress_meta.setObjectName("ProgressMeta")
        self._progress_meta.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        bottom_row.addWidget(self._progress_percent)
        bottom_row.addStretch(1)
        bottom_row.addWidget(self._progress_meta)

        layout.addLayout(top_row)
        layout.addWidget(self._progress_bar)
        layout.addLayout(bottom_row)
        return card

    def _restore_state(self) -> None:
        mode = self._settings.get("mode", "video")
        self._mode_switch.set_mode(mode, emit=False)
        self._apply_mode_ui(mode)

        res = self._settings.get("resolution", "1080")
        if res not in self._res_buttons:
            res = "1080"
        self._res_buttons[res].setChecked(True)

        audio_fmt = self._settings.get("audio_format", "mp3")
        if audio_fmt not in self._audio_fmt_buttons:
            audio_fmt = "mp3"
        self._audio_fmt_buttons[audio_fmt].setChecked(True)

        audio_qual = self._settings.get("audio_quality", "0")
        if audio_qual not in self._audio_qual_buttons:
            audio_qual = "0"
        self._audio_qual_buttons[audio_qual].setChecked(True)

        dl_playlist = bool(self._settings.get("download_playlist", False))
        num_playlist = bool(self._settings.get("number_playlist", True))
        self._playlist_toggle.setCheckedSilent(dl_playlist)
        self._number_toggle.setCheckedSilent(num_playlist)
        self._sync_playlist_numbering_state()

        self._set_output_dir(self._output_dir, persist=False)

    def _connect_signals(self) -> None:
        self._title_bar.minimize_clicked.connect(self.showMinimized)
        self._title_bar.close_clicked.connect(self.close)
        self._title_bar.retry_engine_clicked.connect(self._on_engine_pill_clicked)

        self._url_input.textChanged.connect(self._on_url_changed)
        self._url_input.returnPressed.connect(self._on_primary_clicked)
        self._paste_btn.clicked.connect(self._on_paste_clicked)
        self._clear_btn.clicked.connect(self._url_input.clear)

        self._mode_switch.mode_changed.connect(self._on_mode_changed)

        for val, btn in self._res_buttons.items():
            btn.clicked.connect(lambda _=False, v=val: self._settings.set("resolution", v))

        for val, btn in self._audio_fmt_buttons.items():
            btn.clicked.connect(lambda _=False, v=val: self._settings.set("audio_format", v))

        for val, btn in self._audio_qual_buttons.items():
            btn.clicked.connect(lambda _=False, v=val: self._settings.set("audio_quality", v))

        self._playlist_toggle.toggled.connect(self._on_playlist_toggled)
        self._number_toggle.toggled.connect(lambda v: self._settings.set("number_playlist", v))

        self._browse_btn.clicked.connect(self._on_browse_clicked)
        self._open_dir_btn.clicked.connect(self._on_open_dir_clicked)

        self._action_btn.clicked.connect(self._on_primary_clicked)

        esc_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        esc_shortcut.activated.connect(self._url_input.clearFocus)

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if obj is self._url_input and event.type() in (
            QEvent.Type.FocusIn,
            QEvent.Type.FocusOut,
        ):
            focused = event.type() == QEvent.Type.FocusIn
            self._url_box.setProperty("focused", "true" if focused else "false")
            self._url_box.style().unpolish(self._url_box)
            self._url_box.style().polish(self._url_box)
        return super().eventFilter(obj, event)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._update_elided_path()
        self._update_elided_progress_title()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._update_elided_path()
        self._update_elided_progress_title()

    # ------------------------------------------------------------------
    # yt-dlp availability & auto-download
    # ------------------------------------------------------------------
    def start_ytdlp_check(self) -> None:
        if self._setup_worker is not None and self._setup_worker.isRunning():
            return
        self._engine_ready = False
        self._title_bar.engine_pill.set_status("loading", "Checking...", "Checking yt-dlp installation")
        self._set_progress_ui(
            title="Checking yt-dlp availability...",
            percent=0.0,
            indeterminate=True,
            meta="Engine setup",
            bar_state="normal",
        )
        self._refresh_action_button()

        self._setup_worker = YtdlpSetupWorker(parent=self)
        self._setup_worker.status_changed.connect(self._on_setup_status)
        self._setup_worker.download_progress.connect(self._on_setup_progress)
        self._setup_worker.ready.connect(self._on_setup_ready)
        self._setup_worker.failed.connect(self._on_setup_failed)
        self._setup_worker.start()

    def _on_engine_pill_clicked(self) -> None:
        if not self._engine_ready and not self._is_downloading:
            self.start_ytdlp_check()

    def _on_setup_status(self, message: str) -> None:
        if "Downloading" in message:
            self._title_bar.engine_pill.set_status("loading", "Installing...", message)
            self._set_progress_ui(
                title="Downloading yt-dlp binary...",
                percent=0.0,
                indeterminate=True,
                meta="GitHub Releases",
                bar_state="normal",
            )

    def _on_setup_progress(self, pct: float, downloaded: int, total: int) -> None:
        if pct >= 0:
            meta = f"{_format_bytes_mb(downloaded)} / {_format_bytes_mb(total)}"
            self._set_progress_ui(
                title="Downloading yt-dlp...",
                percent=pct,
                indeterminate=False,
                meta=meta,
                bar_state="normal",
            )
        else:
            self._set_progress_ui(
                title="Downloading yt-dlp...",
                percent=0.0,
                indeterminate=True,
                meta=_format_bytes_mb(downloaded),
                bar_state="normal",
            )

    def _on_setup_ready(self, ytdlp_path: str, has_ffmpeg: bool) -> None:
        self._ytdlp_path = ytdlp_path
        self._has_ffmpeg = has_ffmpeg
        self._engine_ready = True

        if has_ffmpeg:
            self._title_bar.engine_pill.set_status(
                "ready",
                "yt-dlp ready",
                f"yt-dlp: {ytdlp_path}\nffmpeg: available",
            )
            self._quality_hint.setText("")
        else:
            self._title_bar.engine_pill.set_status(
                "warning",
                "yt-dlp ready",
                f"yt-dlp: {ytdlp_path}\nffmpeg not found — using direct streams",
            )
            self._quality_hint.setText("ffmpeg missing (direct streams)")

        self._set_progress_ui(
            title="Ready to download",
            percent=0.0,
            indeterminate=False,
            meta="Idle",
            bar_state="normal",
            percent_text="0%",
        )
        self._refresh_action_button()

    def _on_setup_failed(self, error: str) -> None:
        self._engine_ready = False
        self._title_bar.engine_pill.set_status(
            "error",
            "Retry yt-dlp",
            f"{error}\nClick to retry downloading yt-dlp.",
        )
        self._set_progress_ui(
            title=error,
            percent=100.0,
            indeterminate=False,
            meta="Click status pill to retry",
            bar_state="error",
            percent_text="Error",
        )
        self._refresh_action_button()

    # ------------------------------------------------------------------
    # UI Interactions
    # ------------------------------------------------------------------
    def _on_paste_clicked(self) -> None:
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            text = clipboard.text().strip()
            if text:
                self._url_input.setText(text)
                self._url_input.setCursorPosition(len(text))

    def _on_url_changed(self, text: str) -> None:
        has_text = bool(text.strip())
        self._clear_btn.setVisible(has_text)

        kind = classify_url(text)
        if kind == UrlKind.PLAYLIST:
            self._url_badge.setText("PLAYLIST")
            self._url_badge.setVisible(True)
            if not self._playlist_toggle.isChecked():
                self._playlist_toggle.setChecked(True)
        elif kind == UrlKind.VIDEO_IN_PLAYLIST:
            self._url_badge.setText("PLAYLIST LINK")
            self._url_badge.setVisible(True)
        else:
            self._url_badge.setVisible(False)

        self._refresh_action_button()

    def _on_mode_changed(self, mode: str) -> None:
        self._settings.set("mode", mode)
        self._apply_mode_ui(mode)
        self._refresh_action_button()

    def _apply_mode_ui(self, mode: str) -> None:
        is_video = mode == "video"
        self._quality_stack.setCurrentIndex(0 if is_video else 1)
        self._quality_header_label.setText("RESOLUTION" if is_video else "AUDIO OPTIONS")

    def _on_playlist_toggled(self, checked: bool) -> None:
        self._settings.set("download_playlist", checked)
        self._sync_playlist_numbering_state()
        self._refresh_action_button()

    def _sync_playlist_numbering_state(self) -> None:
        enabled = self._playlist_toggle.isChecked() and not self._is_downloading
        self._number_toggle.setEnabled(enabled)
        self._number_title.setProperty("dimmed", "false" if self._playlist_toggle.isChecked() else "true")
        self._number_title.style().unpolish(self._number_title)
        self._number_title.style().polish(self._number_title)

    def _on_browse_clicked(self) -> None:
        chosen = QFileDialog.getExistingDirectory(
            self,
            "Select Download Destination",
            str(self._output_dir),
        )
        if chosen:
            self._set_output_dir(Path(chosen), persist=True)

    def _on_open_dir_clicked(self) -> None:
        self._output_dir.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._output_dir)))

    def _set_output_dir(self, path: Path, persist: bool = True) -> None:
        self._output_dir = path
        self._path_label.setToolTip(str(path))
        self._update_elided_path()
        if persist:
            self._settings.set("output_dir", str(path))

    def _update_elided_path(self) -> None:
        width = max(120, self._path_label.width())
        metrics = QFontMetrics(self._path_label.font())
        self._path_label.setText(metrics.elidedText(str(self._output_dir), Qt.TextElideMode.ElideMiddle, width))

    def _update_elided_progress_title(self) -> None:
        width = max(140, self._progress_title.width())
        metrics = QFontMetrics(self._progress_title.font())
        self._progress_title.setText(
            metrics.elidedText(self._full_progress_title, Qt.TextElideMode.ElideRight, width)
        )

    def _selected_resolution(self) -> str:
        for val, btn in self._res_buttons.items():
            if btn.isChecked():
                return val
        return "1080"

    def _selected_audio_format(self) -> str:
        for val, btn in self._audio_fmt_buttons.items():
            if btn.isChecked():
                return val
        return "mp3"

    def _selected_audio_quality(self) -> str:
        for val, btn in self._audio_qual_buttons.items():
            if btn.isChecked():
                return val
        return "0"

    def _set_controls_locked(self, locked: bool) -> None:
        enabled = not locked
        self._url_input.setEnabled(enabled)
        self._paste_btn.setEnabled(enabled)
        self._clear_btn.setEnabled(enabled)
        self._mode_switch.set_controls_enabled(enabled)
        for btn in self._res_buttons.values():
            btn.setEnabled(enabled)
        for btn in self._audio_fmt_buttons.values():
            btn.setEnabled(enabled)
        for btn in self._audio_qual_buttons.values():
            btn.setEnabled(enabled)
        self._playlist_toggle.setEnabled(enabled)
        self._sync_playlist_numbering_state()
        self._browse_btn.setEnabled(enabled)

    def _refresh_action_button(self) -> None:
        if self._is_downloading:
            self._action_btn.setEnabled(True)
            self._action_btn.setProperty("cancelling", "true")
            self._action_btn.setText(" Cancel Download")
            self._action_btn.setIcon(svg_icon("stop", size=14, color="#FCA5A5"))
        else:
            self._action_btn.setProperty("cancelling", "false")
            if not self._engine_ready:
                self._action_btn.setEnabled(False)
                self._action_btn.setText("Preparing yt-dlp...")
                self._action_btn.setIcon(svg_icon("download", size=17, color=COLORS["text_muted"]))
            else:
                url_kind = classify_url(self._url_input.text())
                can_start = url_kind not in (UrlKind.EMPTY, UrlKind.INVALID)
                self._action_btn.setEnabled(can_start)
                is_audio = self._mode_switch.mode() == "audio"
                is_pl = self._playlist_toggle.isChecked()
                if is_pl:
                    label = " Download Audio Playlist" if is_audio else " Download Video Playlist"
                else:
                    label = " Download Audio" if is_audio else " Download Video"
                self._action_btn.setText(label)
                icon_color = "#FFFFFF" if can_start else COLORS["text_muted"]
                self._action_btn.setIcon(svg_icon("download", size=17, color=icon_color))

        self._action_btn.style().unpolish(self._action_btn)
        self._action_btn.style().polish(self._action_btn)

    def _set_progress_ui(
        self,
        title: str,
        percent: float,
        indeterminate: bool,
        meta: str,
        bar_state: str = "normal",
        counter: str = "",
        percent_text: str | None = None,
    ) -> None:
        self._full_progress_title = title
        self._progress_title.setToolTip(title)
        self._update_elided_progress_title()

        if counter:
            self._progress_counter.setText(counter)
            self._progress_counter.setVisible(True)
        else:
            self._progress_counter.setVisible(False)

        self._progress_bar.set_progress(percent, indeterminate=indeterminate, state=bar_state)
        if percent_text is not None:
            self._progress_percent.setText(percent_text)
        elif indeterminate:
            self._progress_percent.setText("...")
        else:
            self._progress_percent.setText(f"{percent:.1f}%")
        self._progress_meta.setText(meta)

    # ------------------------------------------------------------------
    # Download Lifecycle
    # ------------------------------------------------------------------
    def _on_primary_clicked(self) -> None:
        if self._is_downloading:
            if self._download_worker is not None:
                self._action_btn.setEnabled(False)
                self._action_btn.setText(" Cancelling...")
                self._download_worker.cancel()
            return

        if not self._engine_ready or not self._ytdlp_path:
            return

        url = self._url_input.text().strip()
        kind = classify_url(url)
        if kind in (UrlKind.EMPTY, UrlKind.INVALID):
            self._set_progress_ui(
                title="Please enter a valid YouTube link",
                percent=0.0,
                indeterminate=False,
                meta="Invalid URL",
                bar_state="error",
                percent_text="!",
            )
            return

        request = DownloadRequest(
            url=url,
            output_dir=self._output_dir,
            mode=MediaMode.AUDIO if self._mode_switch.mode() == "audio" else MediaMode.VIDEO,
            resolution=self._selected_resolution(),
            audio_format=self._selected_audio_format(),
            audio_quality=self._selected_audio_quality(),
            download_playlist=self._playlist_toggle.isChecked(),
            number_playlist=self._number_toggle.isChecked(),
        )

        self._is_downloading = True
        self._set_controls_locked(True)
        self._refresh_action_button()

        self._set_progress_ui(
            title="Connecting to YouTube...",
            percent=0.0,
            indeterminate=True,
            meta="Starting yt-dlp",
            bar_state="normal",
        )

        self._download_worker = DownloadWorker(
            ytdlp_path=self._ytdlp_path,
            request=request,
            has_ffmpeg=self._has_ffmpeg,
            parent=self,
        )
        self._download_worker.progress_updated.connect(self._on_download_progress)
        self._download_worker.finished_ok.connect(self._on_download_finished)
        self._download_worker.failed.connect(self._on_download_failed)
        self._download_worker.cancelled.connect(self._on_download_cancelled)
        self._download_worker.start()

    def _on_download_progress(self, state: ProgressState) -> None:
        title = state.title or state.message or "Downloading..."
        counter = ""
        if state.item_index is not None and state.item_total is not None and state.item_total > 1:
            counter = f"{state.item_index} / {state.item_total}"

        meta_parts: list[str] = []
        if state.phase == "postprocessing":
            meta_parts.append(state.message or "Processing...")
        else:
            if state.speed:
                meta_parts.append(state.speed)
            if state.eta:
                meta_parts.append(f"ETA {state.eta}")
            if not meta_parts:
                meta_parts.append(state.message or "Working...")

        self._set_progress_ui(
            title=title,
            percent=state.percent,
            indeterminate=state.indeterminate,
            meta="  ·  ".join(meta_parts),
            bar_state="normal",
            counter=counter,
        )

    def _on_download_finished(self, summary: str) -> None:
        self._is_downloading = False
        self._set_controls_locked(False)
        self._refresh_action_button()
        self._set_progress_ui(
            title=summary,
            percent=100.0,
            indeterminate=False,
            meta="Saved to destination",
            bar_state="success",
            percent_text="100%",
        )

    def _on_download_failed(self, error: str) -> None:
        self._is_downloading = False
        self._set_controls_locked(False)
        self._refresh_action_button()
        self._set_progress_ui(
            title=error,
            percent=100.0,
            indeterminate=False,
            meta="Download failed",
            bar_state="error",
            percent_text="Error",
        )

    def _on_download_cancelled(self) -> None:
        self._is_downloading = False
        self._set_controls_locked(False)
        self._refresh_action_button()
        self._set_progress_ui(
            title="Download cancelled",
            percent=0.0,
            indeterminate=False,
            meta="Stopped by user",
            bar_state="normal",
            percent_text="0%",
        )

    def closeEvent(self, event) -> None:
        if self._download_worker is not None and self._download_worker.isRunning():
            self._download_worker.cancel()
            self._download_worker.wait(2500)
        if self._setup_worker is not None and self._setup_worker.isRunning():
            self._setup_worker.quit()
            self._setup_worker.wait(1000)
        super().closeEvent(event)
