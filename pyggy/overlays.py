"""Floating overlays (menus, dropdowns, tooltips) and shared icon helpers."""

import math
from typing import Any

from pyggy import common as graphics, prop

Rect = tuple[float, float, float, float]
Radii = tuple[float, float, float, float]

_SEP_HEIGHT = 9.0


def _is_separator_item(item_val: Any, item_lbl: str) -> bool:
    return item_val is None or item_lbl == '---'


def normalize_items(
    items: list[Any] | tuple[Any, ...] | None,
) -> list[tuple[Any, str, Any]]:
    """Normalize enum, tab, or menu items to (value, label, icon) triples."""
    if not items:
        return []
    result: list[tuple[Any, str, Any]] = []
    for item in items:
        if isinstance(item, dict):
            val = item.get('value', item.get('id', item.get('label')))
            raw_lbl = item.get('label')
            if raw_lbl is None:
                raw_lbl = '' if val is None else str(val)
            result.append((val, str(raw_lbl), item.get('icon')))
        elif isinstance(item, (tuple, list)) and len(item) >= 3:
            result.append((item[0], str(item[1]), item[2]))
        elif isinstance(item, (tuple, list)) and len(item) == 2:
            result.append((item[0], str(item[1]), None))
        else:
            result.append((item, str(item), None))
    return result


def image_dimensions(img: Any) -> tuple[float, float]:
    """Return (width, height) for a Pyglet image or Qt QPixmap/QImage."""
    w = img.width() if callable(img.width) else img.width
    h = img.height() if callable(img.height) else img.height
    return (max(1.0, float(w)), max(1.0, float(h)))


def draw_icon(
    ui: Any,
    key: Any,
    rect: Rect,
    source: Any,
    order: int,
    parent: Any = None,
    opacity: int = 255,
    color: graphics.Color | None = None,
) -> bool:
    """Render a built-in glyph or aspect-preserving image icon inside rect"""
    if source is None:
        return False
    if isinstance(source, str) and source in glyph_names:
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
        _arc_pts(0.0, 0.0, 0.8, 0.8, -0.55, 4.35, steps=20),
        [(0.62, -0.84), (0.682, -0.418), (0.26, -0.44)],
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


def draw_glyph(
    ui: Any,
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


def draw_icon_label(
    ui: Any,
    widget_id: Any,
    rect: Rect,
    text: str,
    icon: Any,
    fg: graphics.Color,
    order: int,
) -> None:
    """Render a centered label, centered icon, or icon+label pair in rect."""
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


def interact_menu_bar_item(
    ui: Any,
    bar_id: Any,
    item_id: Any,
    rect: Rect | None,
    items: list[tuple[Any, str, Any]],
) -> Any:
    """Handle click and hover-switching on a menu_bar top-level item."""
    if rect is not None:
        hovered = ui.hit_test(rect, item_id)
        is_this_open = (
            ui.open_menu is not None
            and ui.open_menu['kind'] == 'menu_bar'
            and ui.open_menu['id'] == item_id
        )
        any_bar_open = (
            ui.open_menu is not None
            and ui.open_menu['kind'] == 'menu_bar'
            and ui.open_menu.get('bar_id') == bar_id
        )
        if hovered and ui.mouse_pressed:
            if is_this_open:
                ui.close_menu()
            else:
                ui.open_menu = {
                    'id': item_id,
                    'bar_id': bar_id,
                    'kind': 'menu_bar',
                    'rect': rect,
                    'items': items,
                }
                ui.request_redraw()
        elif hovered and any_bar_open and not is_this_open:
            ui.open_menu = {
                'id': item_id,
                'bar_id': bar_id,
                'kind': 'menu_bar',
                'rect': rect,
                'items': items,
            }
            ui.request_redraw()
    return ui.consume_menu_result(item_id)


def render_menu_bar_item(
    ui: Any,
    item_id: Any,
    rect: Rect,
    title: str,
) -> None:
    """Render a single compact top-level menu_bar button."""
    theme = ui.theme
    is_open = (
        ui.open_menu is not None
        and ui.open_menu['kind'] == 'menu_bar'
        and ui.open_menu['id'] == item_id
    )
    if is_open:
        ui.open_menu['rect'] = rect
    hovered = ui.hit_test(rect, item_id)
    r = max(0.0, theme['corner_radius'] - 1.0)

    if is_open or hovered:
        bg = theme['accent'] if is_open else theme['widget_hot']
        fg = theme['text_on_accent'] if is_open else theme['text']
        ui.draw_rect(
            (item_id, 'mb_bg'),
            (rect[0] + 1.0, rect[1] + 2.0, rect[2] - 2.0, rect[3] - 4.0),
            bg,
            ui.layer(graphics.LAYER_WIDGET_FG),
            radii=(r, r, r, r),
        )
    else:
        fg = theme['text']

    ui.draw_text(
        (item_id, 'mb_lbl'), title,
        rect[0] + rect[2] * 0.5, rect[1] + rect[3] * 0.5,
        fg, ui.layer(graphics.LAYER_CONTENT), align='center',
    )


def draw_menu_overlay(ui: Any) -> None:
    """Render active dropdown, menu_bar, or context menu with separators."""
    menu = ui.open_menu
    if menu is None:
        return

    theme = ui.theme
    items = menu['items']
    if not items:
        ui.close_menu()
        return

    row_h = theme['row_height']
    kind = menu['kind']
    is_dropdown = kind == 'dropdown'
    is_bar = kind == 'menu_bar'
    ico_sz = max(10.0, row_h - 8.0)
    has_icons = any(
        ic is not None
        for v, lbl, ic in items
        if not _is_separator_item(v, lbl)
    )
    ico_pad = (ico_sz + 6.0) if has_icons else 0.0

    menu_h = 4.0 + sum(
        _SEP_HEIGHT if _is_separator_item(v, lbl) else row_h
        for v, lbl, _ic in items
    )

    if is_dropdown:
        bx, by, bw, bh = menu['rect']
        menu_w = bw
        menu_x = bx
        menu_y = by + bh + 2.0
        if menu_y + menu_h > ui.win_height - 4.0 and by - menu_h - 2.0 >= 4.0:
            menu_y = by - menu_h - 2.0
    elif is_bar:
        bx, by, _bw, bh = menu['rect']
        longest = max(
            (
                len(lbl)
                for v, lbl, _ic in items
                if not _is_separator_item(v, lbl)
            ),
            default=8,
        )
        menu_w = max(150.0, longest * 7.5 + 28.0 + ico_pad)
        menu_x = max(2.0, min(bx, ui.win_width - menu_w - 4.0))
        menu_y = by + bh + 1.0
    else:
        px, py = menu['pos']
        longest = max(
            (
                len(lbl)
                for v, lbl, _ic in items
                if not _is_separator_item(v, lbl)
            ),
            default=8,
        )
        menu_w = max(140.0, longest * 7.5 + 24.0 + ico_pad)
        menu_x = max(4.0, min(px, ui.win_width - menu_w - 4.0))
        menu_y = max(4.0, min(py, ui.win_height - menu_h - 4.0))

    menu_rect = (menu_x, menu_y, menu_w, menu_h)
    ui.overlay_rect = menu_rect

    if ui.mouse_pressed and not ui.point_in_rect(menu_rect):
        keep_open = (is_dropdown or is_bar) and ui.point_in_rect(menu['rect'])
        if not keep_open:
            ui.close_menu()
            return

    mid = menu['id']
    r = theme['corner_radius']
    ui.draw_box(
        (mid, 'ov_bg'), menu_rect, theme['overlay_bg'],
        theme['overlay_border'], graphics.LAYER_OVERLAY_BG,
        radii=(r, r, r, r), parent=None,
    )

    current = (
        prop.get_prop(menu['data'], menu['key']) if is_dropdown else object()
    )
    selectable = [
        i for i, (v, lbl, _ic) in enumerate(items)
        if not _is_separator_item(v, lbl)
    ]
    kb_idx: int | None = menu.get('kb_idx')
    if kb_idx not in selectable and selectable:
        if is_dropdown:
            kb_idx = next(
                (i for i in selectable if items[i][0] == current),
                selectable[0],
            )
            menu['kb_idx'] = kb_idx
        else:
            kb_idx = None

    if selectable:
        if ui.consume_key(graphics.KEY_DOWN):
            if kb_idx in selectable:
                kb_idx = selectable[
                    (selectable.index(kb_idx) + 1) % len(selectable)
                ]
            else:
                kb_idx = selectable[0]
            menu['kb_idx'] = kb_idx
            ui.request_redraw()
        elif ui.consume_key(graphics.KEY_UP):
            if kb_idx in selectable:
                kb_idx = selectable[
                    (selectable.index(kb_idx) - 1) % len(selectable)
                ]
            else:
                kb_idx = selectable[-1]
            menu['kb_idx'] = kb_idx
            ui.request_redraw()
        elif (
            ui.consume_key(graphics.KEY_ENTER)
            or ui.consume_key(graphics.KEY_SPACE)
        ):
            if kb_idx in selectable:
                chosen_val = items[kb_idx][0]
                if is_dropdown:
                    if current != chosen_val:
                        prop.set_prop(menu['data'], menu['key'], chosen_val)
                        ui.mark_modified(mid)
                else:
                    ui.menu_result = (mid, chosen_val)
            ui.close_menu()
            return

    item_r = max(0.0, r - 1.0)
    t_pad = theme['text_padding']
    cy = menu_y + 2.0

    for idx, (item_val, item_lbl, item_ico) in enumerate(items):
        if _is_separator_item(item_val, item_lbl):
            line_rect = (
                menu_x + 6.0, cy + _SEP_HEIGHT * 0.5,
                max(1.0, menu_w - 12.0), 1.0,
            )
            ui.draw_rect(
                (mid, 'ov_sep', idx), line_rect, theme['separator'],
                graphics.LAYER_OVERLAY_WIDGET, parent=None,
            )
            cy += _SEP_HEIGHT
            continue

        item_rect = (menu_x + 2.0, cy, max(1.0, menu_w - 4.0), row_h)
        cy += row_h
        hovered = ui.point_in_rect(item_rect)
        if hovered and (ui.mouse_dx != 0.0 or ui.mouse_dy != 0.0):
            kb_idx = idx
            menu['kb_idx'] = idx
        highlighted = (idx == kb_idx) if kb_idx is not None else hovered
        selected = is_dropdown and item_val == current

        if highlighted or selected:
            col = theme['overlay_hot'] if highlighted else theme['widget_bg']
            ui.draw_rect(
                (mid, 'ov_item', idx), item_rect, col,
                graphics.LAYER_OVERLAY_WIDGET,
                radii=(item_r, item_r, item_r, item_r), parent=None,
            )

        if highlighted:
            lbl_col = theme['text_on_accent']
        elif selected:
            lbl_col = theme['text_active']
        else:
            lbl_col = theme['text']

        if item_ico is not None:
            ico_rect = (
                menu_x + 2.0 + t_pad,
                item_rect[1] + (row_h - ico_sz) * 0.5,
                ico_sz,
                ico_sz,
            )
            draw_icon(
                ui, (mid, 'ov_ico', idx), ico_rect, item_ico,
                graphics.LAYER_OVERLAY_CONTENT, parent=None, color=lbl_col,
            )

        ui.draw_text(
            (mid, 'ov_lbl', idx), item_lbl,
            menu_x + 2.0 + t_pad + ico_pad, item_rect[1] + row_h * 0.5,
            lbl_col, graphics.LAYER_OVERLAY_CONTENT, parent=None,
        )

        if hovered and ui.mouse_pressed:
            if is_dropdown:
                if current != item_val:
                    prop.set_prop(menu['data'], menu['key'], item_val)
                    ui.mark_modified(mid)
            else:
                ui.menu_result = (mid, item_val)
            ui.close_menu()
            return


def draw_tooltip_overlay(ui: Any) -> None:
    """Render a lightweight floating tooltip bubble near the pointer."""
    text = ui.tooltip_text
    if not text:
        return
    theme = ui.theme
    pad_x = 8.0
    pad_y = 5.0
    font_size = theme['font_size']
    est_w = max(40.0, ui.text_width(text) + 2.0 * pad_x)
    est_h = font_size + 2.0 * pad_y + 6.0

    tx = ui.mouse_x + 12.0
    ty = ui.mouse_y + 18.0
    if tx + est_w > ui.win_width - 4.0:
        tx = max(4.0, ui.win_width - est_w - 4.0)
    if ty + est_h > ui.win_height - 4.0:
        ty = max(4.0, ui.mouse_y - est_h - 8.0)

    tip_rect = (tx, ty, est_w, est_h)
    r = theme['corner_radius']
    ui.draw_box(
        ('tooltip', 'bg'), tip_rect, theme['tooltip_bg'],
        theme['tooltip_border'], graphics.LAYER_TOOLTIP_BG,
        radii=(r, r, r, r), parent=None,
    )
    ui.draw_text(
        ('tooltip', 'lbl'), text, tx + pad_x, ty + est_h * 0.5,
        theme['text'], graphics.LAYER_TOOLTIP_CONTENT,
        size=font_size, parent=None,
    )
