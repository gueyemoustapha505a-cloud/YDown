"""Dark obsidian & dark-orange design tokens and QSS stylesheet for YDown."""

from __future__ import annotations

COLORS = {
    "bg_base": "#0D0D10",
    "bg_surface": "#141419",
    "bg_control": "#1B1B22",
    "bg_control_hover": "#23232D",
    "border_subtle": "#24242F",
    "border_strong": "#333342",
    "accent": "#D9531E",
    "accent_hover": "#EA612A",
    "accent_pressed": "#B54114",
    "accent_bright": "#F97316",
    "accent_soft": "#FF945E",
    "text_primary": "#F3F3F7",
    "text_secondary": "#9A9AA8",
    "text_muted": "#646474",
    "success": "#22C55E",
    "error": "#EF4444",
}


def build_stylesheet() -> str:
    c = COLORS
    return f"""
    QWidget {{
        color: {c['text_primary']};
        font-family: "Segoe UI Variable Text", "Segoe UI", "Inter", sans-serif;
        font-size: 13px;
    }}

    #MainShell {{
        background-color: {c['bg_base']};
        border: 1px solid {c['border_subtle']};
        border-radius: 18px;
    }}

    #TitleBar {{
        background-color: transparent;
        border-bottom: 1px solid #1A1A22;
    }}

    #BrandTitle {{
        font-size: 16px;
        font-weight: 700;
        letter-spacing: 0.4px;
        color: {c['text_primary']};
    }}

    QLabel[role="sectionLabel"] {{
        font-size: 10px;
        font-weight: 700;
        letter-spacing: 1.3px;
        color: {c['text_muted']};
    }}

    QLabel[role="badge"] {{
        font-size: 10px;
        font-weight: 700;
        letter-spacing: 0.8px;
        color: {c['accent_soft']};
        background-color: rgba(217, 83, 30, 0.14);
        border: 1px solid rgba(217, 83, 30, 0.35);
        border-radius: 6px;
        padding: 2px 7px;
    }}

    QLabel[role="subtext"] {{
        font-size: 11px;
        color: {c['text_muted']};
    }}

    #EnginePill {{
        background-color: {c['bg_surface']};
        border: 1px solid {c['border_subtle']};
        border-radius: 10px;
        padding: 3px 10px 3px 22px;
        font-size: 11px;
        font-weight: 600;
        color: {c['text_secondary']};
    }}

    #EnginePill:hover {{
        border-color: {c['border_strong']};
        color: {c['text_primary']};
    }}

    QPushButton[role="winControl"] {{
        background-color: transparent;
        border: none;
        border-radius: 8px;
    }}

    QPushButton[role="winControl"]:hover {{
        background-color: {c['bg_control']};
    }}

    QPushButton[role="winClose"] {{
        background-color: transparent;
        border: none;
        border-radius: 8px;
    }}

    QPushButton[role="winClose"]:hover {{
        background-color: rgba(239, 68, 68, 0.18);
    }}

    /* Elevated Card */
    QFrame[role="card"] {{
        background-color: {c['bg_surface']};
        border: 1px solid {c['border_subtle']};
        border-radius: 13px;
    }}

    /* URL Input Container */
    #UrlBox {{
        background-color: {c['bg_surface']};
        border: 1px solid {c['border_subtle']};
        border-radius: 12px;
    }}

    #UrlBox[focused="true"] {{
        border: 1px solid {c['accent']};
        background-color: #17151A;
    }}

    #UrlInput {{
        background-color: transparent;
        border: none;
        color: {c['text_primary']};
        font-size: 13px;
        padding: 0px 4px;
        selection-background-color: {c['accent']};
        selection-color: #FFFFFF;
    }}

    QPushButton[role="inlineAction"] {{
        background-color: {c['bg_control']};
        border: 1px solid {c['border_subtle']};
        border-radius: 8px;
        color: {c['text_secondary']};
        font-size: 11px;
        font-weight: 600;
        padding: 0px 10px;
    }}

    QPushButton[role="inlineAction"]:hover {{
        background-color: {c['bg_control_hover']};
        border-color: {c['border_strong']};
        color: {c['text_primary']};
    }}

    QPushButton[role="inlineAction"]:pressed {{
        background-color: #16161C;
    }}

    QPushButton[role="ghostIcon"] {{
        background-color: transparent;
        border: none;
        border-radius: 7px;
    }}

    QPushButton[role="ghostIcon"]:hover {{
        background-color: {c['bg_control']};
    }}

    /* Segmented Mode Control */
    #SegmentTrack {{
        background-color: {c['bg_surface']};
        border: 1px solid {c['border_subtle']};
        border-radius: 12px;
    }}

    QPushButton[role="segment"] {{
        background-color: transparent;
        border: none;
        border-radius: 9px;
        color: {c['text_secondary']};
        font-size: 13px;
        font-weight: 600;
    }}

    QPushButton[role="segment"]:hover {{
        color: {c['text_primary']};
    }}

    QPushButton[role="segment"]:checked {{
        background-color: {c['accent']};
        color: #FFFFFF;
    }}

    /* Resolution & Audio Option Pills */
    QPushButton[role="optionPill"] {{
        background-color: {c['bg_surface']};
        border: 1px solid {c['border_subtle']};
        border-radius: 10px;
        color: {c['text_secondary']};
        font-size: 12px;
        font-weight: 600;
        padding: 0px 8px;
    }}

    QPushButton[role="optionPill"]:hover {{
        background-color: {c['bg_control']};
        border-color: {c['border_strong']};
        color: {c['text_primary']};
    }}

    QPushButton[role="optionPill"]:checked {{
        background-color: rgba(217, 83, 30, 0.18);
        border: 1px solid {c['accent']};
        color: #FFFFFF;
    }}

    QPushButton[role="optionPill"]:disabled {{
        color: #464652;
        background-color: #121216;
        border-color: #1B1B22;
    }}

    QPushButton[role="optionPill"]:checked:disabled {{
        background-color: rgba(217, 83, 30, 0.12);
        border: 1px solid rgba(217, 83, 30, 0.45);
        color: #D48A6A;
    }}

    /* Toggle Option Row Titles */
    QLabel[role="rowTitle"] {{
        font-size: 13px;
        font-weight: 600;
        color: {c['text_primary']};
    }}

    QLabel[role="rowTitle"][dimmed="true"] {{
        color: {c['text_muted']};
    }}

    QLabel[role="rowSubtitle"] {{
        font-size: 11px;
        color: {c['text_muted']};
    }}

    QFrame[role="divider"] {{
        background-color: #1E1E27;
        max-height: 1px;
        min-height: 1px;
        border: none;
    }}

    /* Destination Path */
    #PathLabel {{
        font-size: 12px;
        color: {c['text_secondary']};
    }}

    /* Progress Panel */
    #ProgressTitle {{
        font-size: 12px;
        font-weight: 600;
        color: {c['text_primary']};
    }}

    #ProgressCounter {{
        font-size: 11px;
        font-weight: 700;
        color: {c['accent_soft']};
        background-color: rgba(217, 83, 30, 0.14);
        border-radius: 6px;
        padding: 2px 7px;
    }}

    #ProgressPercent {{
        font-size: 12px;
        font-weight: 700;
        color: {c['text_primary']};
    }}

    #ProgressMeta {{
        font-size: 11px;
        color: {c['text_secondary']};
    }}

    /* Primary Download Button */
    #PrimaryButton {{
        background: qlineargradient(
            x1:0, y1:0, x2:1, y2:1,
            stop:0 {c['accent_hover']},
            stop:1 {c['accent']}
        );
        border: none;
        border-radius: 13px;
        color: #FFFFFF;
        font-size: 14px;
        font-weight: 700;
        letter-spacing: 0.3px;
    }}

    #PrimaryButton:hover {{
        background: qlineargradient(
            x1:0, y1:0, x2:1, y2:1,
            stop:0 #F46C34,
            stop:1 {c['accent_hover']}
        );
    }}

    #PrimaryButton:pressed {{
        background-color: {c['accent_pressed']};
    }}

    #PrimaryButton:disabled {{
        background: {c['bg_control']};
        color: {c['text_muted']};
        border: 1px solid {c['border_subtle']};
    }}

    #PrimaryButton[cancelling="true"] {{
        background: #1D1517;
        border: 1px solid rgba(239, 68, 68, 0.55);
        color: #FCA5A5;
    }}

    #PrimaryButton[cancelling="true"]:hover {{
        background: rgba(239, 68, 68, 0.18);
        border: 1px solid {c['error']};
        color: #FFFFFF;
    }}
    """
