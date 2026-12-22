"""Editable Blender-inspired dark monochrome theme and layout metrics.

Themes are plain JSON-serializable dicts so they can be edited outside the
application, mutated live, or loaded from external JSON files.
"""

import json
from pathlib import Path
from typing import Any

DEFAULT_THEME: dict[str, Any] = {
    # Window and container surfaces (RGBA floats in 0.0..1.0)
    'window_bg': (0.141, 0.141, 0.141, 1.0),
    'frame_bg': (0.157, 0.157, 0.157, 1.0),
    'canvas_bg': (0.118, 0.118, 0.118, 1.0),
    'canvas_grid': (0.157, 0.157, 0.157, 1.0),
    'canvas_grid_major': (0.204, 0.204, 0.204, 1.0),
    'canvas_axis': (0.290, 0.290, 0.290, 1.0),
    'panel_bg': (0.188, 0.188, 0.188, 1.0),
    'panel_header': (0.220, 0.220, 0.220, 1.0),
    'panel_header_hot': (0.259, 0.259, 0.259, 1.0),
    'box_bg': (0.165, 0.165, 0.165, 1.0),
    'list_row_alt': (0.173, 0.173, 0.173, 1.0),
    'scrollbar_track': (0.118, 0.118, 0.118, 1.0),
    'scrollbar_thumb': (0.350, 0.350, 0.350, 1.0),
    'scrollbar_thumb_hot': (0.450, 0.450, 0.450, 1.0),
    'border': (0.102, 0.102, 0.102, 1.0),
    'separator': (0.259, 0.259, 0.259, 1.0),
    # Interactive widgets
    'widget_bg': (0.265, 0.265, 0.265, 1.0),
    'widget_hot': (0.335, 0.335, 0.335, 1.0),
    'widget_active': (0.480, 0.480, 0.480, 1.0),
    'input_bg': (0.125, 0.125, 0.125, 1.0),
    'input_hot': (0.157, 0.157, 0.157, 1.0),
    'focus_border': (0.620, 0.620, 0.620, 1.0),
    # Calm monochrome mid-gray accent, sliders, and progress bars
    'accent': (0.480, 0.480, 0.480, 1.0),
    'accent_hot': (0.550, 0.550, 0.550, 1.0),
    'progress_bg': (0.125, 0.125, 0.125, 1.0),
    'progress_fill': (0.450, 0.450, 0.450, 1.0),
    'slider_fill': (0.450, 0.450, 0.450, 1.0),
    # Overlays (dropdowns, popups, tooltips)
    'overlay_bg': (0.149, 0.149, 0.149, 1.0),
    'overlay_border': (0.086, 0.086, 0.086, 1.0),
    'overlay_hot': (0.480, 0.480, 0.480, 1.0),
    'overlay_backdrop': (0.0, 0.0, 0.0, 0.55),
    'tooltip_bg': (0.110, 0.110, 0.110, 0.96),
    'tooltip_border': (0.353, 0.353, 0.353, 1.0),
    # Text and caret
    'text': (0.865, 0.865, 0.865, 1.0),
    'text_muted': (0.610, 0.610, 0.610, 1.0),
    'text_active': (0.960, 0.960, 0.960, 1.0),
    'text_on_accent': (0.960, 0.960, 0.960, 1.0),
    'caret': (0.900, 0.900, 0.900, 1.0),
    'selection_bg': (0.440, 0.440, 0.440, 1.0),
    'selection_text': (0.960, 0.960, 0.960, 1.0),
    # Typography and layout metrics
    'ui_scale': 1.0,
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


def normalize_color(value: Any) -> tuple[float, float, float, float]:
    """Normalize a 3- or 4-element float sequence into RGBA [0.0, 1.0]."""
    r, g, b, *rest = value
    alpha = float(rest[0]) if rest else 1.0
    return (
        max(0.0, min(1.0, float(r))),
        max(0.0, min(1.0, float(g))),
        max(0.0, min(1.0, float(b))),
        max(0.0, min(1.0, alpha)),
    )


def _normalize_theme_values(theme: dict[str, Any]) -> None:
    """Ensure color entries are stored as 4-float RGBA tuples"""
    for key, default_val in DEFAULT_THEME.items():
        if key not in theme:
            theme[key] = default_val
        elif isinstance(default_val, tuple) and isinstance(
            theme[key], (list, tuple),
        ):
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
