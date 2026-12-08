"""Custom high-craft PySide6 widgets for YDown."""

from __future__ import annotations

from PySide6.QtCore import (
    Property,
    QEasingCurve,
    QPoint,
    QPropertyAnimation,
    QRectF,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QWidget,
)

from ydown.ui.icons import icon_size, render_svg_pixmap, svg_icon
from ydown.ui.theme import COLORS


class ToggleSwitch(QAbstractButton):
    """Smooth custom-painted dark-orange toggle switch."""

    def __init__(self, checked: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setFixedSize(40, 22)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._offset = 1.0 if checked else 0.0
        self._anim = QPropertyAnimation(self, b"thumbOffset", self)
        self._anim.setDuration(150)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.toggled.connect(self._animate)

    def get_thumb_offset(self) -> float:
        return self._offset

    def set_thumb_offset(self, value: float) -> None:
        self._offset = value
        self.update()

    thumbOffset = Property(float, get_thumb_offset, set_thumb_offset)

    def _animate(self, checked: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._offset)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    def setCheckedSilent(self, checked: bool) -> None:
        self.blockSignals(True)
        self.setChecked(checked)
        self._offset = 1.0 if checked else 0.0
        self.blockSignals(False)
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        w, h = self.width(), self.height()
        radius = h / 2.0

        off_color = QColor("#252530") if self.isEnabled() else QColor("#1A1A22")
        on_color = QColor(COLORS["accent"]) if self.isEnabled() else QColor("#5B2B17")

        # Interpolate track color smoothly
        t = self._offset
        r = int(off_color.red() + (on_color.red() - off_color.red()) * t)
        g = int(off_color.green() + (on_color.green() - off_color.green()) * t)
        b = int(off_color.blue() + (on_color.blue() - off_color.blue()) * t)

        track_rect = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        painter.setPen(QPen(QColor("#323242") if t < 0.5 else QColor(COLORS["accent"]), 1.0))
        painter.setBrush(QColor(r, g, b))
        painter.drawRoundedRect(track_rect, radius, radius)

        # Thumb
        margin = 3.0
        thumb_d = h - 2.0 * margin
        thumb_x = margin + (w - 2.0 * margin - thumb_d) * t
        thumb_rect = QRectF(thumb_x, margin, thumb_d, thumb_d)

        thumb_color = QColor("#FFFFFF") if self.isEnabled() else QColor("#70707E")
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(thumb_color)
        painter.drawEllipse(thumb_rect)
        painter.end()


class SmoothProgressBar(QWidget):
    """Minimal dark-orange gradient progress bar with animated indeterminate pulse."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(8)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self._value = 0.0
        self._indeterminate = False
        self._state = "normal"  # normal, success, error
        self._pulse_pos = -0.35

        self._timer = QTimer(self)
        self._timer.setInterval(24)
        self._timer.timeout.connect(self._tick)

    def set_progress(self, value: float, indeterminate: bool = False, state: str = "normal") -> None:
        self._value = max(0.0, min(100.0, value))
        self._indeterminate = indeterminate
        self._state = state
        if indeterminate:
            if not self._timer.isActive():
                self._pulse_pos = -0.35
                self._timer.start()
        else:
            if self._timer.isActive():
                self._timer.stop()
        self.update()

    def _tick(self) -> None:
        self._pulse_pos += 0.026
        if self._pulse_pos > 1.05:
            self._pulse_pos = -0.35
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        w, h = float(self.width()), float(self.height())
        r = h / 2.0

        clip = QPainterPath()
        clip.addRoundedRect(QRectF(0, 0, w, h), r, r)
        painter.setClipPath(clip)

        # Background track
        painter.fillRect(QRectF(0, 0, w, h), QColor("#1F1F29"))

        if self._indeterminate:
            seg_w = w * 0.34
            x = self._pulse_pos * w
            grad = QLinearGradient(x, 0, x + seg_w, 0)
            grad.setColorAt(0.0, QColor(217, 83, 30, 0))
            grad.setColorAt(0.45, QColor(COLORS["accent"]))
            grad.setColorAt(0.8, QColor(COLORS["accent_bright"]))
            grad.setColorAt(1.0, QColor(249, 115, 22, 0))
            painter.fillRect(QRectF(x, 0, seg_w, h), grad)
        elif self._value > 0.0:
            fill_w = max(h, w * (self._value / 100.0))
            fill_rect = QRectF(0, 0, min(w, fill_w), h)
            if self._state == "success":
                painter.setBrush(QColor(COLORS["success"]))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawRoundedRect(fill_rect, r, r)
            elif self._state == "error":
                painter.setBrush(QColor(COLORS["error"]))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawRoundedRect(fill_rect, r, r)
            else:
                grad = QLinearGradient(0, 0, fill_rect.width(), 0)
                grad.setColorAt(0.0, QColor(COLORS["accent_pressed"]))
                grad.setColorAt(0.65, QColor(COLORS["accent"]))
                grad.setColorAt(1.0, QColor(COLORS["accent_bright"]))
                painter.setBrush(grad)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawRoundedRect(fill_rect, r, r)

        painter.end()


class SegmentedModeSwitch(QFrame):
    """2-option segmented pill switch for Video / Audio."""

    mode_changed = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("SegmentTrack")
        self.setFixedHeight(38)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.setSpacing(4)

        self._video_btn = QPushButton(" Video")
        self._audio_btn = QPushButton(" Audio")

        for btn in (self._video_btn, self._audio_btn):
            btn.setProperty("role", "segment")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFixedHeight(32)
            btn.setIconSize(icon_size(16))
            layout.addWidget(btn)

        self._video_btn.clicked.connect(lambda: self.set_mode("video", emit=True))
        self._audio_btn.clicked.connect(lambda: self.set_mode("audio", emit=True))

        self._mode = "video"
        self.set_mode("video", emit=False)

    def mode(self) -> str:
        return self._mode

    def set_mode(self, mode: str, emit: bool = False) -> None:
        self._mode = "audio" if mode == "audio" else "video"
        is_video = self._mode == "video"

        self._video_btn.setChecked(is_video)
        self._audio_btn.setChecked(not is_video)

        self._video_btn.setIcon(
            svg_icon("video", size=16, color="#FFFFFF" if is_video else COLORS["text_secondary"])
        )
        self._audio_btn.setIcon(
            svg_icon("audio", size=16, color="#FFFFFF" if not is_video else COLORS["text_secondary"])
        )

        if emit:
            self.mode_changed.emit(self._mode)

    def set_controls_enabled(self, enabled: bool) -> None:
        self._video_btn.setEnabled(enabled)
        self._audio_btn.setEnabled(enabled)


class EngineStatusPill(QPushButton):
    """Discreet header indicator showing yt-dlp readiness."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("EnginePill")
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.setFixedHeight(24)

        self._dot_color = QColor(COLORS["accent_bright"])
        self._text = "Checking..."
        self.setText("Checking...")

    def set_status(self, state: str, label: str, tooltip: str = "") -> None:
        color_map = {
            "loading": COLORS["accent_bright"],
            "ready": COLORS["success"],
            "warning": "#F59E0B",
            "error": COLORS["error"],
        }
        self._dot_color = QColor(color_map.get(state, COLORS["text_muted"]))
        self._text = label
        self.setText(label)
        self.setToolTip(tooltip)
        self.setCursor(
            Qt.CursorShape.PointingHandCursor
            if state == "error"
            else Qt.CursorShape.ArrowCursor
        )
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self._dot_color)
        dot_size = 6.5
        y = (self.height() - dot_size) / 2.0
        painter.drawEllipse(QRectF(10.0, y, dot_size, dot_size))
        painter.end()


class TitleBar(QFrame):
    """Minimalist frameless header bar with drag support and window controls."""

    minimize_clicked = Signal()
    close_clicked = Signal()
    retry_engine_clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("TitleBar")
        self.setFixedHeight(46)
        self._drag_pos: QPoint | None = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 0, 14, 0)
        layout.setSpacing(10)

        logo_label = QLabel()
        logo_label.setPixmap(render_svg_pixmap("logo", size=24, color=COLORS["accent"], dpr=2.0))
        logo_label.setFixedSize(24, 24)

        title_label = QLabel("YDown")
        title_label.setObjectName("BrandTitle")

        self.engine_pill = EngineStatusPill()
        self.engine_pill.clicked.connect(self.retry_engine_clicked.emit)

        min_btn = QPushButton()
        min_btn.setProperty("role", "winControl")
        min_btn.setFixedSize(30, 30)
        min_btn.setIcon(svg_icon("minimize", size=15, color=COLORS["text_secondary"]))
        min_btn.setIconSize(icon_size(15))
        min_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        min_btn.setToolTip("Minimize")
        min_btn.clicked.connect(self.minimize_clicked.emit)

        close_btn = QPushButton()
        close_btn.setProperty("role", "winClose")
        close_btn.setFixedSize(30, 30)
        close_btn.setIcon(svg_icon("close", size=15, color=COLORS["text_secondary"]))
        close_btn.setIconSize(icon_size(15))
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setToolTip("Close")
        close_btn.clicked.connect(self.close_clicked.emit)

        layout.addWidget(logo_label)
        layout.addWidget(title_label)
        layout.addStretch(1)
        layout.addWidget(self.engine_pill)
        layout.addSpacing(4)
        layout.addWidget(min_btn)
        layout.addWidget(close_btn)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.window().frameGeometry().topLeft()
            event.accept()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_pos is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.window().move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._drag_pos = None
        super().mouseReleaseEvent(event)
