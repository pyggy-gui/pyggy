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


_MENU_MAX_LIST_H = 260.0


def _menu_item_offsets(
    items: list[tuple[Any, str, Any]],
    row_h: float,
) -> tuple[list[tuple[float, float]], float]:
    """Compute vertical (offset, height) pairs and total height for items"""
    offsets: list[tuple[float, float]] = []
    cy = 0.0
    for val, lbl, _ic in items:
        h = _SEP_HEIGHT if _is_separator_item(val, lbl) else row_h
        offsets.append((cy, h))
        cy += h
    return offsets, cy


def draw_menu_overlay(ui: Any) -> None:
    """Render active dropdown, menu_bar, or context menu with scroll/search."""
    menu = ui.open_menu
    if menu is None:
        return

    theme = ui.theme
    all_items = menu['items']
    if not all_items:
        ui.close_menu()
        return

    row_h = theme['row_height']
    kind = menu['kind']
    is_dropdown = kind == 'dropdown'
    is_bar = kind == 'menu_bar'
    searchable = is_dropdown and bool(menu.get('searchable'))
    query = str(menu.get('query') or '') if searchable else ''
    tokens = query.strip().lower().split() if searchable else []

    if tokens:
        items = [
            it for it in all_items
            if not _is_separator_item(it[0], it[1])
            and all(tok in it[1].lower() for tok in tokens)
        ]
    else:
        items = all_items

    ico_sz = max(10.0, row_h - 8.0)
    has_icons = any(
        ic is not None
        for v, lbl, ic in all_items
        if not _is_separator_item(v, lbl)
    )
    ico_pad = (ico_sz + 6.0) if has_icons else 0.0
    search_h = (row_h + 4.0) if searchable else 0.0

    offsets, raw_content_h = _menu_item_offsets(items, row_h)
    content_h = max(row_h, raw_content_h) if searchable else raw_content_h

    if is_dropdown:
        bx, by, bw, bh = menu['rect']
        menu_w = bw
        menu_x = bx
        space_below = max(0.0, ui.win_height - (by + bh + 6.0))
        space_above = max(0.0, by - 6.0)
        want_h = min(content_h, _MENU_MAX_LIST_H) + search_h + 4.0
        place_below = space_below >= want_h or space_below >= space_above
        avail_space = space_below if place_below else space_above
        avail_list = max(row_h, avail_space - search_h - 4.0)
        list_h = min(content_h, min(_MENU_MAX_LIST_H, avail_list))
        menu_h = 4.0 + search_h + list_h
        menu_y = (
            (by + bh + 2.0)
            if place_below
            else max(4.0, by - menu_h - 2.0)
        )
    elif is_bar:
        bx, by, _bw, bh = menu['rect']
        longest = max(
            (
                len(lbl)
                for v, lbl, _ic in all_items
                if not _is_separator_item(v, lbl)
            ),
            default=8,
        )
        menu_w = max(150.0, longest * 7.5 + 28.0 + ico_pad)
        menu_x = max(2.0, min(bx, ui.win_width - menu_w - 4.0))
        avail_list = max(row_h, ui.win_height - (by + bh + 6.0))
        list_h = min(content_h, min(_MENU_MAX_LIST_H, avail_list))
        menu_h = 4.0 + list_h
        menu_y = by + bh + 1.0
    else:
        px, py = menu['pos']
        longest = max(
            (
                len(lbl)
                for v, lbl, _ic in all_items
                if not _is_separator_item(v, lbl)
            ),
            default=8,
        )
        menu_w = max(140.0, longest * 7.5 + 24.0 + ico_pad)
        menu_x = max(4.0, min(px, ui.win_width - menu_w - 4.0))
        list_h = min(
            content_h, min(_MENU_MAX_LIST_H, max(row_h, ui.win_height - 12.0)),
        )
        menu_h = 4.0 + list_h
        menu_y = max(4.0, min(py, ui.win_height - menu_h - 4.0))

    menu_rect = (menu_x, menu_y, menu_w, menu_h)
    ui.overlay_rect = menu_rect
    mid = menu['id']
    sb_drag_id = (mid, 'ov_sb')
    dragging_sb = (
        ui.scroll_drag is not None and ui.scroll_drag.get('id') == sb_drag_id
    )

    if (
        ui.mouse_pressed
        and not ui.point_in_rect(menu_rect)
        and not dragging_sb
    ):
        anchor = menu.get('anchor_rect', menu['rect'])
        keep_open = (is_dropdown or is_bar) and ui.point_in_rect(anchor)
        if not keep_open:
            ui.close_menu()
            return

    r = theme['corner_radius']
    ui.draw_box(
        (mid, 'ov_bg'), menu_rect, theme['overlay_bg'],
        theme['overlay_border'], graphics.LAYER_OVERLAY_BG,
        radii=(r, r, r, r), parent=None,
    )

    max_scroll = max(0.0, content_h - list_h)
    scroll_y = max(0.0, min(max_scroll, float(menu.get('scroll', 0.0))))
    if (
        max_scroll > 0.5
        and ui.scroll_dy != 0.0
        and ui.point_in_rect(menu_rect)
    ):
        new_sy = max(
            0.0, min(max_scroll, scroll_y - ui.scroll_dy * row_h * 3.0),
        )
        ui.scroll_dy = 0.0
        if new_sy != scroll_y:
            scroll_y = new_sy
            ui.request_redraw()

    t_pad = theme['text_padding']
    item_r = max(0.0, r - 1.0)
    if searchable:
        sr = (menu_x + 3.0, menu_y + 3.0, max(1.0, menu_w - 6.0), row_h)
        ui.draw_box(
            (mid, 'ov_srch_bg'), sr, theme['input_bg'],
            theme['focus_border'], graphics.LAYER_OVERLAY_WIDGET,
            radii=(item_r, item_r, item_r, item_r), parent=None,
        )
        s_ico = max(10.0, row_h - 10.0)
        draw_icon(
            ui, (mid, 'ov_srch_ico'),
            (sr[0] + 5.0, sr[1] + (row_h - s_ico) * 0.5, s_ico, s_ico),
            'search', graphics.LAYER_OVERLAY_CONTENT,
            parent=None, color=theme['text_muted'],
        )
        clear_w = (s_ico + 8.0) if query else 0.0
        if query:
            clr_rect = (
                sr[0] + sr[2] - clear_w, sr[1], clear_w, row_h,
            )
            clr_hot = ui.point_in_rect(clr_rect)
            draw_icon(
                ui, (mid, 'ov_srch_clr'),
                (
                    clr_rect[0] + 4.0, sr[1] + (row_h - s_ico) * 0.5,
                    s_ico, s_ico,
                ),
                'close', graphics.LAYER_OVERLAY_CONTENT, parent=None,
                color=theme['text'] if clr_hot else theme['text_muted'],
            )
            if clr_hot and ui.mouse_pressed:
                query = ''
                tokens = []
                items = all_items
                offsets, raw_content_h = _menu_item_offsets(items, row_h)
                content_h = max(row_h, raw_content_h)
                max_scroll = max(0.0, content_h - list_h)
                scroll_y = 0.0
                menu['query'] = ''
                menu['scroll'] = 0.0
                menu['kb_idx'] = None
                ui.request_redraw()
        txt_x = sr[0] + s_ico + 10.0
        disp = f'{query}|' if query else 'filter...'
        disp_col = theme['text'] if query else theme['text_muted']
        ui.draw_text(
            (mid, 'ov_srch_txt'), disp, txt_x, sr[1] + row_h * 0.5,
            disp_col, graphics.LAYER_OVERLAY_CONTENT, parent=None,
        )

    get_val = menu.get('get_val')
    set_val = menu.get('set_val')
    if is_dropdown:
        current = (
            get_val()
            if get_val is not None
            else prop.get_prop(menu['data'], menu['key'])
        )
    else:
        current = object()
    selectable = [
        i for i, (v, lbl, _ic) in enumerate(items)
        if not _is_separator_item(v, lbl)
    ]
    kb_idx: int | None = menu.get('kb_idx')
    if kb_idx not in selectable and selectable:
        if is_dropdown and not tokens:
            kb_idx = next(
                (i for i in selectable if items[i][0] == current),
                selectable[0],
            )
            menu['kb_idx'] = kb_idx
        elif is_dropdown:
            kb_idx = selectable[0]
            menu['kb_idx'] = kb_idx
        else:
            kb_idx = None

    if is_dropdown and not menu.get('scrolled_init'):
        menu['scrolled_init'] = True
        if kb_idx is not None and kb_idx < len(offsets):
            y_off, i_h = offsets[kb_idx]
            if y_off + i_h > scroll_y + list_h:
                scroll_y = min(max_scroll, max(0.0, y_off - list_h * 0.5))

    kb_moved = False
    if selectable:
        page = max(1, int(list_h // max(1.0, row_h)))
        pos = selectable.index(kb_idx) if kb_idx in selectable else -1
        if ui.consume_key(graphics.KEY_DOWN):
            kb_idx = selectable[(pos + 1) % len(selectable)]
            kb_moved = True
        elif ui.consume_key(graphics.KEY_UP):
            kb_idx = selectable[
                (pos - 1) % len(selectable) if pos >= 0 else -1
            ]
            kb_moved = True
        elif ui.consume_key(graphics.KEY_HOME):
            kb_idx = selectable[0]
            kb_moved = True
        elif ui.consume_key(graphics.KEY_END):
            kb_idx = selectable[-1]
            kb_moved = True
        elif ui.consume_key(graphics.KEY_PAGEUP):
            kb_idx = selectable[max(0, (pos if pos >= 0 else 0) - page)]
            kb_moved = True
        elif ui.consume_key(graphics.KEY_PAGEDOWN):
            kb_idx = selectable[
                min(len(selectable) - 1, (pos if pos >= 0 else 0) + page)
            ]
            kb_moved = True
        elif (
            ui.consume_key(graphics.KEY_ENTER)
            or ui.consume_key(graphics.KEY_RETURN)
            or (not searchable and ui.consume_key(graphics.KEY_SPACE))
        ):
            if kb_idx in selectable:
                chosen_val = items[kb_idx][0]
                if is_dropdown:
                    if current != chosen_val:
                        if set_val is not None:
                            set_val(chosen_val)
                        else:
                            prop.set_prop(
                                menu['data'], menu['key'], chosen_val,
                            )
                        ui.mark_modified(mid)
                else:
                    ui.menu_result = (mid, chosen_val)
            ui.close_menu()
            return
    elif (
        ui.consume_key(graphics.KEY_ENTER)
        or ui.consume_key(graphics.KEY_RETURN)
    ):
        ui.close_menu()
        return

    if kb_moved and kb_idx is not None:
        menu['kb_idx'] = kb_idx
        y_off, i_h = offsets[kb_idx]
        if y_off < scroll_y:
            scroll_y = y_off
        elif y_off + i_h > scroll_y + list_h:
            scroll_y = min(max_scroll, y_off + i_h - list_h)
        ui.request_redraw()

    menu['scroll'] = scroll_y

    has_sb = max_scroll > 0.5
    sb_w = (theme['scrollbar_width'] + 5.0) if has_sb else 0.0
    list_x = menu_x + 2.0
    list_y = menu_y + 2.0 + search_h
    list_w = max(1.0, menu_w - 4.0 - sb_w)
    list_rect = (list_x, list_y, list_w, list_h)

    if has_sb:
        sb_tw = theme['scrollbar_width']
        tx = menu_x + menu_w - sb_tw - 3.0
        thumb_h = max(16.0, list_h * (list_h / max(1.0, content_h)))
        travel = max(1.0, list_h - thumb_h)
        sb_hit = (tx - 2.0, list_y, sb_tw + 4.0, list_h)
        thumb_y = list_y + (scroll_y / max_scroll) * travel

        if dragging_sb:
            if ui.mouse_down:
                delta = ui.mouse_y - ui.scroll_drag['start_y']
                new_sy = max(
                    0.0,
                    min(
                        max_scroll,
                        ui.scroll_drag['start_scroll']
                        + (delta / travel) * max_scroll,
                    ),
                )
                if new_sy != scroll_y:
                    scroll_y = new_sy
                    menu['scroll'] = scroll_y
                    thumb_y = list_y + (scroll_y / max_scroll) * travel
                    ui.request_redraw()
            else:
                ui.scroll_drag = None
                dragging_sb = False
        elif ui.mouse_pressed and ui.point_in_rect(sb_hit):
            if not (thumb_y <= ui.mouse_y <= thumb_y + thumb_h):
                rel = (ui.mouse_y - list_y - thumb_h * 0.5) / travel
                ratio = max(0.0, min(1.0, rel))
                scroll_y = ratio * max_scroll
                menu['scroll'] = scroll_y
                thumb_y = list_y + (scroll_y / max_scroll) * travel
            ui.scroll_drag = {
                'id': sb_drag_id,
                'start_y': ui.mouse_y,
                'start_scroll': scroll_y,
            }
            dragging_sb = True
            ui.request_redraw()

        clip_parent: Any = ui.scissor(
            (mid, 'ov_clip'), list_rect,
            graphics.LAYER_OVERLAY_WIDGET, parent=None,
        )
        bg_ord = 0
        fg_ord = 1
        sb_r = sb_tw * 0.5
        thumb_hot = dragging_sb or ui.point_in_rect(sb_hit)
        thumb_col = (
            theme['scrollbar_thumb_hot']
            if thumb_hot
            else theme['scrollbar_thumb']
        )
        ui.draw_rect(
            (mid, 'ov_sb_trk'), (tx, list_y, sb_tw, list_h),
            theme['scrollbar_track'], graphics.LAYER_OVERLAY_WIDGET,
            radii=(sb_r, sb_r, sb_r, sb_r), parent=None,
        )
        ui.draw_rect(
            (mid, 'ov_sb_th'), (tx, thumb_y, sb_tw, thumb_h),
            thumb_col, graphics.LAYER_OVERLAY_CONTENT,
            radii=(sb_r, sb_r, sb_r, sb_r), parent=None,
        )
    else:
        clip_parent = None
        bg_ord = graphics.LAYER_OVERLAY_WIDGET
        fg_ord = graphics.LAYER_OVERLAY_CONTENT

    if not items:
        ui.draw_text(
            (mid, 'ov_empty'), 'no matches',
            list_x + t_pad, list_y + row_h * 0.5,
            theme['text_muted'], fg_ord, parent=clip_parent,
        )
        return

    in_list = not dragging_sb and ui.point_in_rect(list_rect)
    min_step = max(1.0, min(row_h, _SEP_HEIGHT))
    pool_size = max(16, int(list_h // min_step) + 4)
    for idx, (item_val, item_lbl, item_ico) in enumerate(items):
        y_off, i_h = offsets[idx]
        cy = list_y + y_off - scroll_y
        if cy + i_h < list_y or cy > list_y + list_h:
            continue
        slot = idx % pool_size
        if _is_separator_item(item_val, item_lbl):
            line_rect = (
                list_x + 4.0, cy + _SEP_HEIGHT * 0.5,
                max(1.0, list_w - 8.0), 1.0,
            )
            ui.draw_rect(
                (mid, 'ov_sep', slot), line_rect, theme['separator'],
                bg_ord, parent=clip_parent,
            )
            continue

        item_rect = (list_x, cy, list_w, row_h)
        hovered = in_list and ui.point_in_rect(item_rect)
        if hovered and (ui.mouse_dx != 0.0 or ui.mouse_dy != 0.0):
            kb_idx = idx
            menu['kb_idx'] = idx
        highlighted = (idx == kb_idx) if kb_idx is not None else hovered
        selected = is_dropdown and item_val == current

        if highlighted or selected:
            col = theme['overlay_hot'] if highlighted else theme['widget_bg']
            ui.draw_rect(
                (mid, 'ov_item', slot), item_rect, col, bg_ord,
                radii=(item_r, item_r, item_r, item_r), parent=clip_parent,
            )

        if highlighted:
            lbl_col = theme['text_on_accent']
        elif selected:
            lbl_col = theme['text_active']
        else:
            lbl_col = theme['text']

        if item_ico is not None:
            ico_rect = (
                list_x + t_pad,
                item_rect[1] + (row_h - ico_sz) * 0.5,
                ico_sz,
                ico_sz,
            )
            draw_icon(
                ui, (mid, 'ov_ico', slot), ico_rect, item_ico,
                fg_ord, parent=clip_parent, color=lbl_col,
            )

        ui.draw_text(
            (mid, 'ov_lbl', slot), item_lbl,
            list_x + t_pad + ico_pad, item_rect[1] + row_h * 0.5,
            lbl_col, fg_ord, parent=clip_parent,
        )

        if hovered and ui.mouse_pressed:
            if is_dropdown:
                if current != item_val:
                    if set_val is not None:
                        set_val(item_val)
                    else:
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
