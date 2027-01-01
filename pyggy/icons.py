"""Built-in font-independent line icons and shared icon rendering helpers"""

from __future__ import annotations

from collections.abc import Sequence
import math
from typing import TYPE_CHECKING, Any

from pyggy import common as graphics

if TYPE_CHECKING:
    from pyggy.ui import UiContext

Rect = tuple[float, float, float, float]


def image_dimensions(img: Any) -> tuple[float, float]:
    """Return (width, height) for a Pyglet image or Qt QPixmap/QImage"""
    w = img.width() if callable(img.width) else img.width
    h = img.height() if callable(img.height) else img.height
    return (max(1.0, float(w)), max(1.0, float(h)))


def _arc_pts(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    a0: float,
    a1: float,
    steps: int = 12,
) -> list[tuple[float, float]]:
    return [
        (
            cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
            cy + ry * math.sin(a0 + (a1 - a0) * i / steps),
        )
        for i in range(steps + 1)
    ]


def _star_pts(
    outer: float = 0.9, inner: float = 0.4,
) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    for i in range(11):
        r = outer if i % 2 == 0 else inner
        a = -math.pi * 0.5 + i * math.pi / 5.0
        pts.append((r * math.cos(a), r * math.sin(a)))
    return pts


_SMALL_GLYPHS = frozenset({
    'plus', 'minus', 'close', 'check', 'left', 'right', 'up', 'down',
})


# Built-in line icons in normalized [-1, 1] coords (Y downward, (0, 0) center)
_GLYPH_STROKES: dict[str, list[list[tuple[float, float]]]] = {
    'plus': [
        [(-1.0, 0.0), (1.0, 0.0)],
        [(0.0, -1.0), (0.0, 1.0)],
    ],
    'minus': [
        [(-1.0, 0.0), (1.0, 0.0)],
    ],
    'close': [
        [(-0.8, -0.8), (0.8, 0.8)],
        [(-0.8, 0.8), (0.8, -0.8)],
    ],
    'check': [
        [(-0.9, 0.05), (-0.25, 0.72)],
        [(-0.25, 0.72), (0.9, -0.68)],
    ],
    'left': [
        [(0.5, -1.0), (-0.5, 0.0)],
        [(-0.5, 0.0), (0.5, 1.0)],
    ],
    'right': [
        [(-0.5, -1.0), (0.5, 0.0)],
        [(0.5, 0.0), (-0.5, 1.0)],
    ],
    'up': [
        [(-1.0, 0.5), (0.0, -0.5)],
        [(0.0, -0.5), (1.0, 0.5)],
    ],
    'down': [
        [(-1.0, -0.5), (0.0, 0.5)],
        [(0.0, 0.5), (1.0, -0.5)],
    ],
    'edit': [
        [(-0.85, 0.85), (-0.6, 0.25), (0.45, -0.8), (0.8, -0.45),
         (-0.25, 0.6), (-0.85, 0.85)],
        [(0.2, -0.55), (0.55, -0.2)],
    ],
    'trash': [
        [(-0.88, -0.55), (0.88, -0.55)],
        [(-0.32, -0.55), (-0.32, -0.9), (0.32, -0.9), (0.32, -0.55)],
        [(-0.66, -0.55), (-0.54, 0.88), (0.54, 0.88), (0.66, -0.55)],
        [(-0.22, -0.2), (-0.18, 0.55)],
        [(0.22, -0.2), (0.18, 0.55)],
    ],
    'refresh': [
        _arc_pts(0.0, 0.0, 0.8, 0.8, 0.45, 5.933, steps=22),
        [(0.786, -0.69), (0.751, -0.274), (0.363, -0.424)],
    ],
    'import': [
        [(-0.88, 0.25), (-0.88, 0.85), (0.88, 0.85), (0.88, 0.25)],
        [(0.0, -0.88), (0.0, 0.42)],
        [(-0.42, 0.0), (0.0, 0.42), (0.42, 0.0)],
    ],
    'export': [
        [(-0.88, 0.25), (-0.88, 0.85), (0.88, 0.85), (0.88, 0.25)],
        [(0.0, 0.45), (0.0, -0.85)],
        [(-0.42, -0.42), (0.0, -0.85), (0.42, -0.42)],
    ],
    'save': [
        [(-0.84, -0.84), (0.42, -0.84), (0.84, -0.42), (0.84, 0.84),
         (-0.84, 0.84), (-0.84, -0.84)],
        [(-0.42, -0.84), (-0.42, -0.32), (0.28, -0.32), (0.28, -0.84)],
        [(-0.46, 0.84), (-0.46, 0.2), (0.46, 0.2), (0.46, 0.84)],
    ],
    'copy': [
        [(-0.26, -0.26), (0.84, -0.26), (0.84, 0.84), (-0.26, 0.84),
         (-0.26, -0.26)],
        [(0.26, -0.58), (0.26, -0.84), (-0.84, -0.84), (-0.84, 0.26),
         (-0.58, 0.26)],
    ],
    'undo': [
        [(-0.34, -0.78), (-0.82, -0.3), (-0.34, 0.18)],
        [(-0.76, -0.3), (0.24, -0.3),
         *_arc_pts(0.24, 0.24, 0.54, 0.54, -math.pi * 0.5, math.pi * 0.5,
                   steps=8),
         (-0.2, 0.78)],
    ],
    'redo': [
        [(0.34, -0.78), (0.82, -0.3), (0.34, 0.18)],
        [(0.76, -0.3), (-0.24, -0.3),
         *_arc_pts(-0.24, 0.24, 0.54, 0.54, -math.pi * 0.5, -math.pi * 1.5,
                   steps=8),
         (0.2, 0.78)],
    ],
    'file': [
        [(-0.68, -0.9), (0.2, -0.9), (0.68, -0.42), (0.68, 0.9),
         (-0.68, 0.9), (-0.68, -0.9)],
        [(0.2, -0.9), (0.2, -0.42), (0.68, -0.42)],
    ],
    'folder': [
        [(-0.9, -0.7), (-0.18, -0.7), (0.06, -0.42), (0.9, -0.42),
         (0.9, 0.75), (-0.9, 0.75), (-0.9, -0.7)],
    ],
    'options': [
        [(-0.88, -0.62), (0.88, -0.62)],
        [(-0.35, -0.9), (-0.35, -0.34)],
        [(-0.88, 0.0), (0.88, 0.0)],
        [(0.38, -0.28), (0.38, 0.28)],
        [(-0.88, 0.62), (0.88, 0.62)],
        [(-0.12, 0.34), (-0.12, 0.9)],
    ],
    'filter': [
        [(-0.88, -0.78), (0.88, -0.78), (0.2, 0.04), (0.2, 0.82),
         (-0.2, 0.58), (-0.2, 0.04), (-0.88, -0.78)],
    ],
    'home': [
        [(-0.9, -0.06), (0.0, -0.86), (0.9, -0.06)],
        [(-0.64, -0.2), (-0.64, 0.84), (0.64, 0.84), (0.64, -0.2)],
        [(-0.22, 0.84), (-0.22, 0.26), (0.22, 0.26), (0.22, 0.84)],
    ],
    'eye': [
        _arc_pts(0.0, 0.55, 1.08, 1.08, -2.55, -0.59, steps=14),
        _arc_pts(0.0, -0.55, 1.08, 1.08, 0.59, 2.55, steps=14),
        _arc_pts(0.0, 0.0, 0.3, 0.3, 0.0, 2.0 * math.pi, steps=16),
    ],
    'eye_off': [
        _arc_pts(0.0, 0.55, 1.08, 1.08, -2.55, -0.59, steps=14),
        _arc_pts(0.0, -0.55, 1.08, 1.08, 0.59, 2.55, steps=14),
        [(-0.85, 0.82), (0.85, -0.82)],
    ],
    'search': [
        _arc_pts(-0.18, -0.18, 0.62, 0.62, 0.0, 2.0 * math.pi, steps=22),
        [(0.28, 0.28), (0.9, 0.9)],
    ],
    'grid': [
        [(-0.86, -0.86), (-0.22, -0.86), (-0.22, -0.22), (-0.86, -0.22),
         (-0.86, -0.86)],
        [(0.22, -0.86), (0.86, -0.86), (0.86, -0.22), (0.22, -0.22),
         (0.22, -0.86)],
        [(-0.86, 0.22), (-0.22, 0.22), (-0.22, 0.86), (-0.86, 0.86),
         (-0.86, 0.22)],
        [(0.22, 0.22), (0.86, 0.22), (0.86, 0.86), (0.22, 0.86),
         (0.22, 0.22)],
    ],
    'list': [
        [(-0.88, -0.6), (-0.65, -0.6)],
        [(-0.32, -0.6), (0.88, -0.6)],
        [(-0.88, 0.0), (-0.65, 0.0)],
        [(-0.32, 0.0), (0.88, 0.0)],
        [(-0.88, 0.6), (-0.65, 0.6)],
        [(-0.32, 0.6), (0.88, 0.6)],
    ],
    'play': [
        [(-0.55, -0.82), (0.78, 0.0), (-0.55, 0.82), (-0.55, -0.82)],
    ],
    'pause': [
        [(-0.42, -0.78), (-0.42, 0.78)],
        [(0.42, -0.78), (0.42, 0.78)],
    ],
    'stop': [
        [(-0.68, -0.68), (0.68, -0.68), (0.68, 0.68), (-0.68, 0.68),
         (-0.68, -0.68)],
    ],
    'lock': [
        [(-0.72, -0.05), (0.72, -0.05), (0.72, 0.85), (-0.72, 0.85),
         (-0.72, -0.05)],
        [(-0.42, -0.05), *_arc_pts(0.0, -0.45, 0.42, 0.42, math.pi,
                                   2.0 * math.pi, steps=8), (0.42, -0.05)],
    ],
    'unlock': [
        [(-0.72, -0.05), (0.72, -0.05), (0.72, 0.85), (-0.72, 0.85),
         (-0.72, -0.05)],
        [(-0.42, -0.05), *_arc_pts(0.0, -0.45, 0.42, 0.42, math.pi,
                                   1.82 * math.pi, steps=8)],
    ],
    'star': [_star_pts()],
    'info': [
        _arc_pts(0.0, 0.0, 0.88, 0.88, 0.0, 2.0 * math.pi, steps=22),
        [(0.0, -0.44), (0.0, -0.43)],
        [(0.0, -0.04), (0.0, 0.48)],
    ],
    'warning': [
        [(0.0, -0.84), (0.9, 0.78), (-0.9, 0.78), (0.0, -0.84)],
        [(0.0, -0.24), (0.0, 0.24)],
        [(0.0, 0.5), (0.0, 0.51)],
    ],
    'expand': [
        [(-0.84, -0.3), (-0.84, -0.84), (-0.3, -0.84)],
        [(0.3, -0.84), (0.84, -0.84), (0.84, -0.3)],
        [(0.84, 0.3), (0.84, 0.84), (0.3, 0.84)],
        [(-0.3, 0.84), (-0.84, 0.84), (-0.84, 0.3)],
    ],
    'user': [
        _arc_pts(0.0, -0.42, 0.4, 0.4, 0.0, 2.0 * math.pi, steps=20),
        [*_arc_pts(0.0, 0.88, 0.8, 0.72, math.pi, 2.0 * math.pi, steps=14),
         (-0.8, 0.88)],
    ],
    'file_new': [
        [(0.68, 0.0), (0.68, -0.42), (0.2, -0.9), (-0.68, -0.9),
         (-0.68, 0.9), (0.0, 0.9)],
        [(0.2, -0.9), (0.2, -0.42), (0.68, -0.42)],
        [(0.55, 0.2), (0.55, 0.9)],
        [(0.2, 0.55), (0.9, 0.55)],
    ],
    'increment': [
        [(-0.92, 0.0), (-0.12, 0.0)],
        [(-0.52, -0.4), (-0.52, 0.4)],
        [(0.24, -0.22), (0.52, -0.5), (0.52, 0.5)],
    ],
    'range': [
        [(-0.55, -0.8), (-0.9, -0.8), (-0.9, 0.8), (-0.55, 0.8)],
        [(0.55, -0.8), (0.9, -0.8), (0.9, 0.8), (0.55, 0.8)],
        [(-0.42, -0.35), (-0.42, 0.35)],
        [(0.0, -0.35), (0.0, 0.35)],
        [(0.42, -0.35), (0.42, 0.35)],
    ],
}

# Icons drawn with lines, so they look the same whatever the font
glyph_names = tuple(_GLYPH_STROKES.keys())


def register_icon(
    name: str,
    strokes: Sequence[Sequence[tuple[float, float]]],
) -> None:
    """Register a custom vector line icon in normalized [-1, 1] coords"""
    if not isinstance(name, str) or not name:
        raise ValueError('Icon name must be a non-empty string')
    normalized = [
        [(float(px), float(py)) for px, py in stroke]
        for stroke in strokes
        if len(stroke) >= 2
    ]
    if not normalized:
        raise ValueError(
            'Icon strokes must contain at least one 2-point polyline',
        )
    _GLYPH_STROKES[name] = normalized
    global glyph_names
    glyph_names = tuple(_GLYPH_STROKES.keys())


def draw_glyph(
    ui: UiContext,
    key: Any,
    rect: Rect,
    name: str,
    color: graphics.Color,
    order: int,
    parent: Any = None,
) -> None:
    """Draw a built-in line icon centered and scaled inside rect"""
    x, y, w, h = rect
    cx = round(x + w * 0.5)
    cy = round(y + h * 0.5)
    box = min(w, h)
    is_small = name in _SMALL_GLYPHS
    scale = 0.56 if is_small else 0.78
    r = round(box * scale) * 0.5
    base_thick = 1.5 if is_small else 1.35
    thickness = max(base_thick, base_thick * (box / 16.0))

    for idx, stroke in enumerate(_GLYPH_STROKES[name]):
        pts = [
            (cx + px * r, ui.win_height - (cy + py * r))
            for px, py in stroke
        ]
        ui.cache.polyline(
            (key, idx), pts, thickness, color, order, parent=parent,
        )


def draw_icon(
    ui: UiContext,
    key: Any,
    rect: Rect,
    source: Any,
    order: int,
    parent: Any = None,
    opacity: float = 1.0,
    color: graphics.Color | None = None,
) -> bool:
    """Render a built-in glyph or aspect-preserving image icon inside rect"""
    if source is None:
        return False
    if isinstance(source, str) and source in _GLYPH_STROKES:
        draw_glyph(
            ui, key, rect, source, color or ui.theme['text'],
            order, parent=parent,
        )
        return True
    img = ui.cache.resolve_image(source)
    if img is None:
        return False
    x, y, w, h = rect
    if w <= 1.0 or h <= 1.0:
        return False
    img_w, img_h = image_dimensions(img)
    scale = min(w / img_w, h / img_h)
    dw = max(1.0, img_w * scale)
    dh = max(1.0, img_h * scale)
    dx = round(x + (w - dw) * 0.5)
    dy = round(y + (h - dh) * 0.5)
    ui.cache.sprite(
        key,
        img,
        graphics.to_gl_rect((dx, dy, dw, dh), ui.win_height),
        order,
        parent=parent,
        opacity=opacity,
    )
    return True


def draw_icon_label(
    ui: UiContext,
    widget_id: Any,
    rect: Rect,
    text: str,
    icon: Any,
    fg: graphics.Color,
    order: int,
) -> None:
    """Render a centered label, centered icon, or icon+label pair in rect"""
    x, y, w, h = rect
    cy = y + h * 0.5
    drew_ico = False

    if icon is not None:
        max_sz = max(10.0, min(h - 8.0, w - 8.0))
        if not text:
            ico_sz = max_sz
            ico_rect = (
                x + (w - ico_sz) * 0.5,
                y + (h - ico_sz) * 0.5,
                ico_sz,
                ico_sz,
            )
            drew_ico = draw_icon(
                ui, (widget_id, 'ico'), ico_rect, icon, order,
                parent=ui.current_clip, color=fg,
            )
        else:
            ico_sz = min(max_sz, max(12.0, ui.theme['font_size'] * 1.45))
            gap = 5.0
            est_tw = ui.text_width(text)
            grp_w = min(w - 10.0, ico_sz + gap + est_tw)
            start_x = x + max(5.0, (w - grp_w) * 0.5)
            ico_rect = (start_x, y + (h - ico_sz) * 0.5, ico_sz, ico_sz)
            drew_ico = draw_icon(
                ui, (widget_id, 'ico'), ico_rect, icon, order,
                parent=ui.current_clip, color=fg,
            )
            if drew_ico:
                ui.draw_text(
                    (widget_id, 'lbl'), text, start_x + ico_sz + gap, cy,
                    fg, order,
                )

    if text and not drew_ico:
        ui.draw_text(
            (widget_id, 'lbl'), text, x + w * 0.5, cy,
            fg, order, align='center',
        )
