"""Crisp minimalist SVG icons rendered cleanly for HiDPI displays (no emojis/stickers)."""

from __future__ import annotations

from PySide6.QtCore import QByteArray, QRectF, QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer


_SVG_TEMPLATES: dict[str, str] = {
    "logo": """
        <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
          <rect x="2" y="2" width="20" height="20" rx="6" fill="{color}"/>
          <path d="M12 6.8V14.2M12 14.2L8.7 10.9M12 14.2L15.3 10.9"
                stroke="#0D0D10" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
          <path d="M7.8 17.2H16.2"
                stroke="#0D0D10" stroke-width="2.2" stroke-linecap="round"/>
        </svg>
    """,
    "video": """
        <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
          <rect x="3" y="5" width="18" height="14" rx="3" stroke="{color}" stroke-width="1.8"/>
          <path d="M10.2 9.4L14.8 12L10.2 14.6V9.4Z" fill="{color}"/>
        </svg>
    """,
    "audio": """
        <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
          <path d="M5 12V12.5M8.5 8.5V15.5M12 5.5V18.5M15.5 8.5V15.5M19 11V13"
                stroke="{color}" stroke-width="1.9" stroke-linecap="round"/>
        </svg>
    """,
    "paste": """
        <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
          <rect x="6" y="5" width="12" height="15" rx="2.5" stroke="{color}" stroke-width="1.7"/>
          <path d="M9.5 5V4.5C9.5 3.67 10.17 3 11 3H13C13.83 3 14.5 3.67 14.5 4.5V5"
                stroke="{color}" stroke-width="1.7" stroke-linecap="round"/>
          <path d="M9.5 11H14.5M9.5 14.5H13" stroke="{color}" stroke-width="1.6" stroke-linecap="round"/>
        </svg>
    """,
    "clear": """
        <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
          <path d="M7.5 7.5L16.5 16.5M16.5 7.5L7.5 16.5"
                stroke="{color}" stroke-width="1.9" stroke-linecap="round"/>
        </svg>
    """,
    "folder": """
        <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
          <path d="M3.5 7.5C3.5 6.4 4.4 5.5 5.5 5.5H9.2L11 7.5H18.5C19.6 7.5 20.5 8.4 20.5 9.5V16.5C20.5 17.6 19.6 18.5 18.5 18.5H5.5C4.4 18.5 3.5 17.6 3.5 16.5V7.5Z"
                stroke="{color}" stroke-width="1.7" stroke-linejoin="round"/>
        </svg>
    """,
    "open_folder": """
        <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
          <path d="M14 5H19V10M19 5L11.5 12.5" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
          <path d="M18 14V17.5C18 18.33 17.33 19 16.5 19H6.5C5.67 19 5 18.33 5 17.5V7.5C5 6.67 5.67 6 6.5 6H10"
                stroke="{color}" stroke-width="1.8" stroke-linecap="round"/>
        </svg>
    """,
    "download": """
        <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
          <path d="M12 4.5V15M12 15L7.8 10.8M12 15L16.2 10.8"
                stroke="{color}" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/>
          <path d="M5 18.8H19" stroke="{color}" stroke-width="2.1" stroke-linecap="round"/>
        </svg>
    """,
    "stop": """
        <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
          <rect x="6.5" y="6.5" width="11" height="11" rx="2.2" fill="{color}"/>
        </svg>
    """,
    "minimize": """
        <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
          <path d="M6.5 12H17.5" stroke="{color}" stroke-width="1.9" stroke-linecap="round"/>
        </svg>
    """,
    "close": """
        <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
          <path d="M7 7L17 17M17 7L7 17" stroke="{color}" stroke-width="1.9" stroke-linecap="round"/>
        </svg>
    """,
}


def render_svg_pixmap(name: str, size: int = 20, color: str = "#F3F3F7", dpr: float = 2.0) -> QPixmap:
    """Render a named SVG icon into a crisp high-DPI QPixmap."""
    template = _SVG_TEMPLATES[name]
    svg_bytes = QByteArray(template.format(color=color).encode("utf-8"))
    renderer = QSvgRenderer(svg_bytes)

    pixel_size = max(1, int(round(size * dpr)))
    pixmap = QPixmap(pixel_size, pixel_size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(painter, QRectF(0, 0, pixel_size, pixel_size))
    painter.end()

    pixmap.setDevicePixelRatio(dpr)
    return pixmap


def svg_icon(name: str, size: int = 18, color: str = "#F3F3F7") -> QIcon:
    """Create a QIcon from a named SVG template."""
    icon = QIcon()
    icon.addPixmap(render_svg_pixmap(name, size=size, color=color, dpr=2.0))
    return icon


def icon_size(px: int) -> QSize:
    return QSize(px, px)
