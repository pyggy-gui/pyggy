"""Editable Blender-inspired dark monochrome theme and layout metrics.

Themes are plain JSON-serializable dicts so they can be edited outside the
application, mutated live, or loaded from external JSON files.
"""

import json
from pathlib import Path
from typing import Any

DEFAULT_THEME: dict[str, Any] = {
    # Window and container surfaces (RGBA)
    'window_bg': (36, 36, 36, 255),
    'frame_bg': (40, 40, 40, 255),
    'canvas_bg': (30, 30, 30, 255),
    'canvas_grid': (40, 40, 40, 255),
    'canvas_grid_major': (52, 52, 52, 255),
    'canvas_axis': (74, 74, 74, 255),
    'panel_bg': (48, 48, 48, 255),
    'panel_header': (56, 56, 56, 255),
    'panel_header_hot': (66, 66, 66, 255),
    'box_bg': (42, 42, 42, 255),
    'list_row_alt': (44, 44, 44, 255),
    'scrollbar_track': (30, 30, 30, 255),
    'scrollbar_thumb': (96, 96, 96, 255),
    'scrollbar_thumb_hot': (136, 136, 136, 255),
    'border': (26, 26, 26, 255),
    'separator': (66, 66, 66, 255),
    # Interactive widgets
    'widget_bg': (74, 74, 74, 255),
    'widget_hot': (92, 92, 92, 255),
    'widget_active': (208, 208, 208, 255),
    'input_bg': (32, 32, 32, 255),
    'input_hot': (40, 40, 40, 255),
    'focus_border': (212, 212, 212, 255),
    # Monochrome light-gray/white accent, sliders, and progress bars
    'accent': (208, 208, 208, 255),
    'accent_hot': (228, 228, 228, 255),
    'progress_bg': (32, 32, 32, 255),
    'progress_fill': (120, 120, 120, 255),
    'slider_fill': (118, 118, 118, 255),
    # Overlays (dropdowns, popups, tooltips)
    'overlay_bg': (38, 38, 38, 255),
    'overlay_border': (22, 22, 22, 255),
    'overlay_hot': (208, 208, 208, 255),
    'overlay_backdrop': (0, 0, 0, 140),
    'tooltip_bg': (28, 28, 28, 245),
    'tooltip_border': (90, 90, 90, 255),
    # Text and caret
    'text': (230, 230, 230, 255),
    'text_muted': (162, 162, 162, 255),
    'text_active': (255, 255, 255, 255),
    'text_on_accent': (24, 24, 24, 255),
    'caret': (235, 235, 235, 255),
    'selection_bg': (150, 150, 150, 255),
    'selection_text': (20, 20, 20, 255),
    # Typography and layout metrics
    'font_name': None,
    'font_size': 10,
    'row_height': 24,
    'panel_header_height': 24,
    'spacing': 6,
    'padding': 8,
    'box_padding': 6,
    'text_padding': 6,
    'border_width': 1.0,
    'corner_radius': 4.0,
    'disabled_alpha': 0.42,
    'scrollbar_width': 8.0,
    'tooltip_delay': 0.45,
    'separator_height': 10,
    'split_factor': 0.4,
}


def normalize_color(value: Any) -> tuple[int, int, int, int]:
    """Normalize a 3- or 4-element sequence into an RGBA int tuple."""
    r, g, b, *rest = value
    alpha = int(rest[0]) if rest else 255
    return (int(r), int(g), int(b), alpha)


def _normalize_theme_values(theme: dict[str, Any]) -> None:
    """Ensure color entries loaded from JSON lists are stored as RGBA."""
    for key, default_val in DEFAULT_THEME.items():
        if key not in theme:
            theme[key] = default_val
        elif isinstance(default_val, tuple) and isinstance(theme[key], list):
            theme[key] = normalize_color(theme[key])


def make_theme(overrides: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return a fresh theme dict merged with optional overrides."""
    theme = dict(DEFAULT_THEME)
    if overrides:
        theme.update(overrides)
        _normalize_theme_values(theme)
    return theme


def bind_theme(theme: dict[str, Any] | None = None) -> dict[str, Any]:
    """Bind an external theme dict in place, filling any missing defaults."""
    if theme is None:
        return make_theme()
    _normalize_theme_values(theme)
    return theme


def load_theme(path: str | Path) -> dict[str, Any]:
    """Load a theme dict from a JSON file merged over DEFAULT_THEME."""
    raw = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(raw, dict):
        raise ValueError('Theme JSON root must be an object.')
    return make_theme(raw)


def save_theme(
    path: str | Path,
    theme: dict[str, Any] | None = None,
) -> None:
    """Save a theme dict to a human-readable JSON file."""
    data = DEFAULT_THEME if theme is None else theme
    serializable = {
        k: list(v) if isinstance(v, tuple) else v
        for k, v in data.items()
    }
    Path(path).write_text(
        json.dumps(serializable, indent=2) + '\n',
        encoding='utf-8',
    )
