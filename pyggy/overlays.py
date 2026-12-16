"""Floating overlays (menus, dropdowns, tooltips) and shared icon helpers."""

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
) -> bool:
    """Render an aspect-preserving icon centered inside rect."""
    if source is None:
        return False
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
    ui: Any,
    widget_id: Any,
    rect: Rect,
    text: str,
    icon: Any,
    fg: graphics.Color,
    order: int,
) -> None:
    """Render a centered label, centered icon, or icon+label pair in rect."""
    theme = ui.theme
    x, y, w, h = rect
    gl_y = ui.win_height - y - h * 0.5
    drew_ico = False

    if icon is not None:
        ico_sz = max(10.0, min(h - 8.0, w - 8.0))
        if not text:
            ico_rect = (
                x + (w - ico_sz) * 0.5,
                y + (h - ico_sz) * 0.5,
                ico_sz,
                ico_sz,
            )
            drew_ico = draw_icon(
                ui, (widget_id, 'ico'), ico_rect, icon,
                order, parent=ui.current_clip,
            )
        else:
            gap = 5.0
            est_tw = ui.text_width(text)
            grp_w = min(w - 10.0, ico_sz + gap + est_tw)
            start_x = x + max(5.0, (w - grp_w) * 0.5)
            ico_rect = (start_x, y + (h - ico_sz) * 0.5, ico_sz, ico_sz)
            drew_ico = draw_icon(
                ui, (widget_id, 'ico'), ico_rect, icon,
                order, parent=ui.current_clip,
            )
            if drew_ico:
                ui.cache.label(
                    (widget_id, 'lbl'),
                    text,
                    start_x + ico_sz + gap,
                    gl_y,
                    fg,
                    theme['font_name'],
                    theme['font_size'],
                    'left',
                    'center',
                    order,
                    parent=ui.current_clip,
                )

    if text and not drew_ico:
        ui.cache.label(
            (widget_id, 'lbl'),
            text,
            x + w * 0.5,
            gl_y,
            fg,
            theme['font_name'],
            theme['font_size'],
            'center',
            'center',
            order,
            parent=ui.current_clip,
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
        ui.cache.rect(
            (item_id, 'mb_bg'),
            graphics.to_gl_rect(
                (rect[0] + 1.0, rect[1] + 2.0, rect[2] - 2.0, rect[3] - 4.0),
                ui.win_height,
            ),
            bg,
            ui.layer(graphics.LAYER_WIDGET_FG),
            parent=ui.current_clip,
            radii=(r, r, r, r),
        )
    else:
        fg = theme['text']

    gl_y = ui.win_height - rect[1] - rect[3] * 0.5
    ui.cache.label(
        (item_id, 'mb_lbl'),
        title,
        rect[0] + rect[2] * 0.5,
        gl_y,
        fg,
        theme['font_name'],
        theme['font_size'],
        'center',
        'center',
        ui.layer(graphics.LAYER_CONTENT),
        parent=ui.current_clip,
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
    ui.cache.bordered_rect(
        (mid, 'ov_bg'),
        graphics.to_gl_rect(menu_rect, ui.win_height),
        theme['overlay_bg'],
        theme['overlay_border'],
        theme['border_width'],
        graphics.LAYER_OVERLAY_BG,
        parent=None,
        radii=(r, r, r, r),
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
            ui.cache.rect(
                (mid, 'ov_sep', idx),
                graphics.to_gl_rect(line_rect, ui.win_height),
                theme['separator'],
                graphics.LAYER_OVERLAY_WIDGET,
                parent=None,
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
            ui.cache.rect(
                (mid, 'ov_item', idx),
                graphics.to_gl_rect(item_rect, ui.win_height),
                col,
                graphics.LAYER_OVERLAY_WIDGET,
                parent=None,
                radii=(item_r, item_r, item_r, item_r),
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
                graphics.LAYER_OVERLAY_CONTENT, parent=None,
            )

        gl_y = ui.win_height - item_rect[1] - row_h * 0.5
        ui.cache.label(
            (mid, 'ov_lbl', idx),
            item_lbl,
            menu_x + 2.0 + t_pad + ico_pad,
            gl_y,
            lbl_col,
            theme['font_name'],
            theme['font_size'],
            'left',
            'center',
            graphics.LAYER_OVERLAY_CONTENT,
            parent=None,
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
    est_w = max(40.0, len(text) * (font_size * 0.64) + 2.0 * pad_x)
    est_h = font_size + 2.0 * pad_y + 6.0

    tx = ui.mouse_x + 12.0
    ty = ui.mouse_y + 18.0
    if tx + est_w > ui.win_width - 4.0:
        tx = max(4.0, ui.win_width - est_w - 4.0)
    if ty + est_h > ui.win_height - 4.0:
        ty = max(4.0, ui.mouse_y - est_h - 8.0)

    tip_rect = (tx, ty, est_w, est_h)
    r = theme['corner_radius']
    ui.cache.bordered_rect(
        ('tooltip', 'bg'),
        graphics.to_gl_rect(tip_rect, ui.win_height),
        theme['tooltip_bg'],
        theme['tooltip_border'],
        theme['border_width'],
        graphics.LAYER_TOOLTIP_BG,
        parent=None,
        radii=(r, r, r, r),
    )
    gl_y = ui.win_height - ty - est_h * 0.5
    ui.cache.label(
        ('tooltip', 'lbl'),
        text,
        tx + pad_x,
        gl_y,
        theme['text'],
        theme['font_name'],
        font_size,
        'left',
        'center',
        graphics.LAYER_TOOLTIP_CONTENT,
        parent=None,
    )
