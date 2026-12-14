"""Scrollbars, list_view, tree_view, tabs, menu_bar, image, and overlays."""

from collections.abc import Callable
from pathlib import Path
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
    img_w, img_h = _image_dimensions(img)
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


def handle_scrollbar_v(
    ui: Any,
    scroll_id: Any,
    view_rect: Rect,
    content_h: float,
    scroll_state: list[float],
) -> None:
    """Handle vertical wheel/thumb scrolling and draw scrollbar if needed."""
    vx, vy, vw, vh = view_rect
    max_scroll = max(0.0, content_h - vh)
    scroll_state[1] = max(0.0, min(max_scroll, scroll_state[1]))

    if (
        not ui.disabled
        and max_scroll > 0.5
        and ui.scroll_dy != 0.0
        and ui.open_menu is None
        and (ui.open_popup is None or ui.in_overlay)
        and ui.point_in_rect(view_rect)
    ):
        new_y = max(
            0.0, min(max_scroll, scroll_state[1] - ui.scroll_dy * 36.0),
        )
        if new_y != scroll_state[1]:
            scroll_state[1] = new_y
            ui.request_redraw()
        ui.scroll_dy = 0.0

    if max_scroll <= 0.5:
        return

    theme = ui.theme
    sb_w = float(theme['scrollbar_width'])
    pad = 2.0
    tx = vx + vw - sb_w - pad
    ty = vy + pad
    th = max(8.0, vh - 2.0 * pad)
    track_rect = (tx, ty, sb_w, th)

    thumb_h = max(20.0, th * (vh / max(1.0, content_h)))
    thumb_travel = max(1.0, th - thumb_h)
    ratio = scroll_state[1] / max_scroll
    thumb_y = ty + ratio * thumb_travel
    thumb_rect = (tx, thumb_y, sb_w, thumb_h)

    drag_key = (scroll_id, 'sb_v')
    hovered_thumb = ui.hit_test(thumb_rect)
    hovered_track = ui.hit_test(track_rect)

    if hovered_thumb and ui.mouse_pressed:
        ui.scroll_drag = {
            'id': drag_key,
            'start_mouse': ui.mouse_y,
            'start_scroll': scroll_state[1],
            'max_scroll': max_scroll,
            'travel': thumb_travel,
        }
    elif hovered_track and ui.mouse_pressed:
        click_ratio = max(
            0.0, min(1.0, (ui.mouse_y - ty - thumb_h * 0.5) / thumb_travel),
        )
        scroll_state[1] = click_ratio * max_scroll
        ui.request_redraw()

    dragging = (
        ui.scroll_drag is not None and ui.scroll_drag['id'] == drag_key
    )
    if dragging and ui.mouse_down:
        dy = ui.mouse_y - ui.scroll_drag['start_mouse']
        delta = (dy / ui.scroll_drag['travel']) * ui.scroll_drag['max_scroll']
        new_y = max(
            0.0, min(max_scroll, ui.scroll_drag['start_scroll'] + delta),
        )
        if new_y != scroll_state[1]:
            scroll_state[1] = new_y
            ui.request_redraw()
        ratio = scroll_state[1] / max_scroll
        thumb_y = ty + ratio * thumb_travel
        thumb_rect = (tx, thumb_y, sb_w, thumb_h)

    r = sb_w * 0.5
    ui.cache.rect(
        (scroll_id, 'sb_track'),
        graphics.to_gl_rect(track_rect, ui.win_height),
        theme['scrollbar_track'],
        ui.layer(graphics.LAYER_CONTENT + 2),
        parent=ui.current_clip,
        radii=(r, r, r, r),
    )
    thumb_col = (
        theme['scrollbar_thumb_hot']
        if (hovered_thumb or dragging)
        else theme['scrollbar_thumb']
    )
    ui.cache.rect(
        (scroll_id, 'sb_thumb'),
        graphics.to_gl_rect(thumb_rect, ui.win_height),
        thumb_col,
        ui.layer(graphics.LAYER_CONTENT + 3),
        parent=ui.current_clip,
        radii=(r, r, r, r),
    )


def _rows_ensure_visible(
    idx: int,
    row_h: float,
    content_h: float,
    view_h: float,
    scroll_state: list[float],
) -> None:
    """Scroll vertically so fixed-height row idx lies inside the viewport."""
    top = idx * row_h
    bot = top + row_h
    if top < scroll_state[1]:
        scroll_state[1] = max(0.0, top)
    elif bot > scroll_state[1] + view_h:
        max_scroll = max(0.0, content_h - view_h)
        scroll_state[1] = min(max_scroll, bot - view_h)


def interact_list_view(
    ui: Any,
    widget_id: Any,
    rect: Rect | None,
    items: list[Any] | tuple[Any, ...],
    data: Any,
    active_index_key: str,
    on_activate: Callable[[int, Any], None] | None = None,
) -> bool:
    """Handle clicks, double-click activation, and key nav in list_view."""
    if rect is None:
        return False
    count = len(items)
    theme = ui.theme
    row_h = float(theme['row_height'])
    x, y, w, h = rect
    pad = 2.0
    sb_w = float(theme['scrollbar_width']) + 4.0
    content_h = count * row_h
    view_h = max(1.0, h - 2.0 * pad)
    has_sb = content_h > view_h + 0.5
    item_w = max(1.0, w - 2.0 * pad - (sb_w if has_sb else 0.0))
    view_rect = (x + pad, y + pad, item_w, view_h)
    scroll_state = ui.get_scroll(widget_id)
    scroll_y = scroll_state[1]
    raw_cur = prop.get_prop(data, active_index_key)
    cur_idx: int | None = None if raw_cur is None else int(raw_cur)
    changed = False

    if ui.hit_test(view_rect, widget_id) and ui.mouse_pressed:
        hit_idx: int | None = None
        for idx in range(count):
            iy = y + pad + idx * row_h - scroll_y
            if iy + row_h < y + pad or iy > y + h - pad:
                continue
            item_rect = (x + pad, iy, item_w, row_h)
            if ui.point_in_rect(item_rect):
                hit_idx = idx
                break

        if hit_idx is not None:
            ui.focus_widget(widget_id)
            if ui.ctrl_down and hit_idx == cur_idx:
                prop.set_prop(data, active_index_key, None)
                ui.mark_modified(widget_id)
                cur_idx = None
                changed = True
            elif hit_idx != cur_idx:
                prop.set_prop(data, active_index_key, hit_idx)
                ui.mark_modified(widget_id)
                cur_idx = hit_idx
                changed = True
            if ui.double_clicked and on_activate is not None:
                on_activate(hit_idx, items[hit_idx])
        else:
            if ui.focused_id == widget_id:
                ui.focused_id = None
            if cur_idx is not None:
                prop.set_prop(data, active_index_key, None)
                ui.mark_modified(widget_id)
                cur_idx = None
                changed = True

    if (
        ui.focused_id == widget_id
        and ui.focused_editor is None
        and ui.open_menu is None
        and count > 0
    ):
        page = max(1, int(view_h // max(1.0, row_h)))
        base = 0 if cur_idx is None else max(0, min(count - 1, cur_idx))
        nxt: int | None = None
        if ui.consume_key(graphics.KEY_UP):
            nxt = max(0, base - 1) if cur_idx is not None else 0
        elif ui.consume_key(graphics.KEY_DOWN):
            nxt = min(count - 1, base + 1) if cur_idx is not None else 0
        elif ui.consume_key(graphics.KEY_HOME):
            nxt = 0
        elif ui.consume_key(graphics.KEY_END):
            nxt = count - 1
        elif ui.consume_key(graphics.KEY_PAGEUP):
            nxt = max(0, base - page) if cur_idx is not None else 0
        elif ui.consume_key(graphics.KEY_PAGEDOWN):
            nxt = min(count - 1, base + page) if cur_idx is not None else 0
        elif (
            ui.consume_key(graphics.KEY_RETURN)
            or ui.consume_key(graphics.KEY_ENTER)
        ):
            if cur_idx is not None and 0 <= cur_idx < count:
                if on_activate is not None:
                    on_activate(cur_idx, items[cur_idx])

        if nxt is not None and nxt != cur_idx:
            prop.set_prop(data, active_index_key, nxt)
            _rows_ensure_visible(nxt, row_h, content_h, view_h, scroll_state)
            ui.mark_modified(widget_id)
            changed = True

    return changed


def render_list_view(
    ui: Any,
    widget_id: Any,
    rect: Rect,
    items: list[Any] | tuple[Any, ...],
    data: Any,
    active_index_key: str,
    label_fn: Callable[[Any], str] | None = None,
    icon_key: str | None = 'icon',
    icon_fn: Callable[[Any], Any] | None = None,
    radii: Radii | None = None,
) -> None:
    """Render a Blender UIList-style scrollable selectable list."""
    theme = ui.theme
    r = float(theme['corner_radius'])
    rad = (r, r, r, r) if radii is None else radii
    x, y, w, h = rect
    pad = 2.0
    row_h = float(theme['row_height'])

    focused = ui.focused_id == widget_id
    ui.cache.bordered_rect(
        (widget_id, 'lv_bg'),
        graphics.to_gl_rect(rect, ui.win_height),
        theme['frame_bg'],
        theme['focus_border'] if focused else theme['border'],
        theme['border_width'],
        ui.layer(graphics.LAYER_WIDGET),
        parent=ui.current_clip,
        radii=rad,
    )

    content_h = len(items) * row_h
    view_h = max(1.0, h - 2.0 * pad)
    has_sb = content_h > view_h + 0.5
    sb_reserve = (float(theme['scrollbar_width']) + 4.0) if has_sb else 0.0
    item_w = max(1.0, w - 2.0 * pad - sb_reserve)
    inner_rect = (x + pad, y + pad, max(1.0, w - 2.0 * pad), view_h)
    scroll_state = ui.get_scroll(widget_id)

    handle_scrollbar_v(ui, widget_id, inner_rect, content_h, scroll_state)
    scroll_y = scroll_state[1]

    clip_rect = (x + pad, y + pad, item_w, view_h)
    scissor_px = graphics.to_gl_scissor(
        clip_rect, ui.win_height, ui.pixel_ratio,
    )
    clip_group = ui.cache.get_scissor(
        (widget_id, 'lv_clip'),
        scissor_px,
        order=ui.layer(graphics.LAYER_WIDGET_FG),
        parent=ui.current_clip,
    )

    raw_cur = prop.get_prop(data, active_index_key)
    current_idx: int | None = None if raw_cur is None else int(raw_cur)
    in_view = ui.hit_test(clip_rect, widget_id)
    item_r = max(0.0, r - 1.5)
    t_pad = theme['text_padding']

    for idx, item in enumerate(items):
        iy = y + pad + idx * row_h - scroll_y
        if iy + row_h < y + pad or iy > y + h - pad:
            continue
        item_rect = (x + pad, iy, item_w, row_h)
        selected = idx == current_idx
        hovered = in_view and ui.point_in_rect(item_rect)

        if selected:
            bg = theme['accent']
            fg = theme['text_on_accent']
        elif hovered:
            bg = theme['widget_hot']
            fg = theme['text']
        elif idx % 2 == 1:
            bg = theme['list_row_alt']
            fg = theme['text']
        else:
            bg = None
            fg = theme['text']

        if bg is not None:
            ui.cache.rect(
                (widget_id, 'lv_row', idx),
                graphics.to_gl_rect(item_rect, ui.win_height),
                bg,
                0,
                parent=clip_group,
                radii=(item_r, item_r, item_r, item_r) if selected else (
                    0.0, 0.0, 0.0, 0.0
                ),
            )

        if label_fn is not None:
            caption = label_fn(item)
        elif isinstance(item, dict):
            raw_lbl = item.get('label', item.get('name'))
            caption = str(item) if raw_lbl is None else str(raw_lbl)
        else:
            caption = str(item)

        if icon_fn is not None:
            ico_src = icon_fn(item)
        elif icon_key:
            ico_src = (
                item.get(icon_key)
                if isinstance(item, dict)
                else getattr(item, icon_key, None)
            )
        else:
            ico_src = None

        lbl_x = x + pad + t_pad
        if ico_src is not None:
            ico_sz = max(10.0, row_h - 8.0)
            ico_rect = (lbl_x, iy + (row_h - ico_sz) * 0.5, ico_sz, ico_sz)
            if draw_icon(
                ui, (widget_id, 'lv_ico', idx), ico_rect, ico_src,
                1, parent=clip_group,
            ):
                lbl_x += ico_sz + 6.0

        gl_y = ui.win_height - iy - row_h * 0.5
        ui.cache.label(
            (widget_id, 'lv_lbl', idx),
            caption,
            lbl_x,
            gl_y,
            fg,
            theme['font_name'],
            theme['font_size'],
            'left',
            'center',
            1,
            parent=clip_group,
        )


def _flatten_tree(
    ui: Any,
    tree_id: Any,
    nodes: list[Any] | tuple[Any, ...],
    id_key: str,
    label_key: str,
    children_key: str,
    default_open: bool,
    depth: int = 0,
    out: list[tuple[Any, str, int, bool, bool, Any, Any, Any]] | None = None,
    icon_key: str | None = 'icon',
    parent_id: Any = None,
) -> list[tuple[Any, str, int, bool, bool, Any, Any, Any]]:
    """Flatten visible tree rows to (id, lbl, d, kids, op, ico, node, pid)."""
    rows = [] if out is None else out
    for node in nodes:
        nid = prop.get_prop(node, id_key)
        lbl = str(prop.get_prop(node, label_key))
        kids = (
            node.get(children_key, ())
            if isinstance(node, dict)
            else getattr(node, children_key, ())
        )
        ico = (
            (
                node.get(icon_key)
                if isinstance(node, dict)
                else getattr(node, icon_key, None)
            )
            if icon_key
            else None
        )
        has_kids = bool(kids)
        is_open = (
            ui.get_tree_open(tree_id, nid, default_open)
            if has_kids
            else False
        )
        rows.append((nid, lbl, depth, has_kids, is_open, ico, node, parent_id))
        if has_kids and is_open:
            _flatten_tree(
                ui, tree_id, kids, id_key, label_key, children_key,
                default_open, depth + 1, rows, icon_key=icon_key,
                parent_id=nid,
            )
    return rows


def interact_tree_view(
    ui: Any,
    widget_id: Any,
    rect: Rect | None,
    nodes: list[Any] | tuple[Any, ...],
    data: Any,
    active_id_key: str,
    id_key: str = 'id',
    label_key: str = 'name',
    children_key: str = 'children',
    default_open: bool = True,
    on_activate: Callable[[Any, Any], None] | None = None,
) -> bool:
    """Handle clicks, expand/collapse, double-click, and keys in tree_view."""
    if rect is None:
        return False
    rows = _flatten_tree(
        ui, widget_id, nodes, id_key, label_key, children_key, default_open,
        icon_key=None,
    )
    count = len(rows)
    theme = ui.theme
    row_h = float(theme['row_height'])
    x, y, w, h = rect
    pad = 2.0
    view_h = max(1.0, h - 2.0 * pad)
    content_h = count * row_h
    sb_w = float(theme['scrollbar_width']) + 4.0
    item_w = max(
        1.0, w - 2.0 * pad - (sb_w if content_h > view_h + 0.5 else 0.0),
    )
    view_rect = (x + pad, y + pad, item_w, view_h)
    scroll_state = ui.get_scroll(widget_id)
    scroll_y = scroll_state[1]
    current_id = prop.get_prop(data, active_id_key)
    changed = False

    if ui.hit_test(view_rect, widget_id) and ui.mouse_pressed:
        hit_i: int | None = None
        for idx in range(count):
            iy = y + pad + idx * row_h - scroll_y
            if iy + row_h < y + pad or iy > y + h - pad:
                continue
            item_rect = (x + pad, iy, item_w, row_h)
            if ui.point_in_rect(item_rect):
                hit_i = idx
                break

        if hit_i is not None:
            ui.focus_widget(widget_id)
            nid, _lbl, depth, has_kids, _op, _ico, node, _pid = rows[hit_i]
            iy = y + pad + hit_i * row_h - scroll_y
            chev_rect = (x + pad + depth * 16.0, iy, 20.0, row_h)
            if has_kids and ui.point_in_rect(chev_rect):
                ui.toggle_tree_open(widget_id, nid, default_open)
            else:
                if ui.ctrl_down and nid == current_id:
                    prop.set_prop(data, active_id_key, None)
                    ui.mark_modified(widget_id)
                    current_id = None
                    changed = True
                elif nid != current_id:
                    prop.set_prop(data, active_id_key, nid)
                    ui.mark_modified(widget_id)
                    current_id = nid
                    changed = True
                if ui.double_clicked:
                    if on_activate is not None:
                        on_activate(nid, node)
                    elif has_kids:
                        ui.toggle_tree_open(widget_id, nid, default_open)
        else:
            if ui.focused_id == widget_id:
                ui.focused_id = None
            if current_id is not None:
                prop.set_prop(data, active_id_key, None)
                ui.mark_modified(widget_id)
                current_id = None
                changed = True

    if (
        ui.focused_id == widget_id
        and ui.focused_editor is None
        and ui.open_menu is None
        and count > 0
    ):
        cur_i: int | None = next(
            (i for i, row in enumerate(rows) if row[0] == current_id), None,
        )
        page = max(1, int(view_h // max(1.0, row_h)))
        base = 0 if cur_i is None else cur_i
        nxt_i: int | None = None

        if ui.consume_key(graphics.KEY_UP):
            nxt_i = max(0, base - 1) if cur_i is not None else 0
        elif ui.consume_key(graphics.KEY_DOWN):
            nxt_i = min(count - 1, base + 1) if cur_i is not None else 0
        elif ui.consume_key(graphics.KEY_HOME):
            nxt_i = 0
        elif ui.consume_key(graphics.KEY_END):
            nxt_i = count - 1
        elif ui.consume_key(graphics.KEY_PAGEUP):
            nxt_i = max(0, base - page) if cur_i is not None else 0
        elif ui.consume_key(graphics.KEY_PAGEDOWN):
            nxt_i = min(count - 1, base + page) if cur_i is not None else 0
        elif ui.consume_key(graphics.KEY_RIGHT):
            if cur_i is not None:
                nid, _l, _d, has_kids, is_open, _ic, _nd, _p = rows[cur_i]
                if has_kids and not is_open:
                    ui.toggle_tree_open(widget_id, nid, default_open)
                elif has_kids and is_open and cur_i + 1 < count:
                    nxt_i = cur_i + 1
            else:
                nxt_i = 0
        elif ui.consume_key(graphics.KEY_LEFT):
            if cur_i is not None:
                nid, _l, _d, has_kids, is_open, _ic, _nd, pid = rows[cur_i]
                if has_kids and is_open:
                    ui.toggle_tree_open(widget_id, nid, default_open)
                elif pid is not None:
                    nxt_i = next(
                        (i for i, r in enumerate(rows) if r[0] == pid), None,
                    )
            else:
                nxt_i = 0
        elif (
            ui.consume_key(graphics.KEY_RETURN)
            or ui.consume_key(graphics.KEY_ENTER)
        ):
            if cur_i is not None:
                nid, _l, _d, has_kids, _op, _ic, node, _p = rows[cur_i]
                if on_activate is not None:
                    on_activate(nid, node)
                elif has_kids:
                    ui.toggle_tree_open(widget_id, nid, default_open)

        if nxt_i is not None and nxt_i != cur_i:
            prop.set_prop(data, active_id_key, rows[nxt_i][0])
            _rows_ensure_visible(
                nxt_i, row_h, content_h, view_h, scroll_state,
            )
            ui.mark_modified(widget_id)
            changed = True

    return changed


def render_tree_view(
    ui: Any,
    widget_id: Any,
    rect: Rect,
    nodes: list[Any] | tuple[Any, ...],
    data: Any,
    active_id_key: str,
    id_key: str = 'id',
    label_key: str = 'name',
    children_key: str = 'children',
    icon_key: str | None = 'icon',
    default_open: bool = True,
    radii: Radii | None = None,
) -> None:
    """Render a Blender Outliner-style collapsible hierarchical tree_view."""
    theme = ui.theme
    r = float(theme['corner_radius'])
    rad = (r, r, r, r) if radii is None else radii
    x, y, w, h = rect
    pad = 2.0
    row_h = float(theme['row_height'])

    focused = ui.focused_id == widget_id
    ui.cache.bordered_rect(
        (widget_id, 'tv_bg'),
        graphics.to_gl_rect(rect, ui.win_height),
        theme['frame_bg'],
        theme['focus_border'] if focused else theme['border'],
        theme['border_width'],
        ui.layer(graphics.LAYER_WIDGET),
        parent=ui.current_clip,
        radii=rad,
    )

    rows = _flatten_tree(
        ui, widget_id, nodes, id_key, label_key, children_key, default_open,
        icon_key=icon_key,
    )
    content_h = len(rows) * row_h
    view_h = max(1.0, h - 2.0 * pad)
    has_sb = content_h > view_h + 0.5
    sb_reserve = (float(theme['scrollbar_width']) + 4.0) if has_sb else 0.0
    item_w = max(1.0, w - 2.0 * pad - sb_reserve)
    inner_rect = (x + pad, y + pad, max(1.0, w - 2.0 * pad), view_h)
    scroll_state = ui.get_scroll(widget_id)

    handle_scrollbar_v(ui, widget_id, inner_rect, content_h, scroll_state)
    scroll_y = scroll_state[1]

    clip_rect = (x + pad, y + pad, item_w, view_h)
    scissor_px = graphics.to_gl_scissor(
        clip_rect, ui.win_height, ui.pixel_ratio,
    )
    clip_group = ui.cache.get_scissor(
        (widget_id, 'tv_clip'),
        scissor_px,
        order=ui.layer(graphics.LAYER_WIDGET_FG),
        parent=ui.current_clip,
    )

    current_id = prop.get_prop(data, active_id_key)
    in_view = ui.hit_test(clip_rect, widget_id)
    item_r = max(0.0, r - 1.5)

    for idx, row in enumerate(rows):
        nid, lbl, depth, has_kids, is_open, ico = row[:6]
        iy = y + pad + idx * row_h - scroll_y
        if iy + row_h < y + pad or iy > y + h - pad:
            continue
        item_rect = (x + pad, iy, item_w, row_h)
        selected = nid == current_id
        hovered = in_view and ui.point_in_rect(item_rect)

        if selected:
            bg = theme['accent']
            fg = theme['text_on_accent']
            chev_col = theme['text_on_accent']
        elif hovered:
            bg = theme['widget_hot']
            fg = theme['text']
            chev_col = theme['text']
        elif idx % 2 == 1:
            bg = theme['list_row_alt']
            fg = theme['text']
            chev_col = theme['text_muted']
        else:
            bg = None
            fg = theme['text']
            chev_col = theme['text_muted']

        if bg is not None:
            ui.cache.rect(
                (widget_id, 'tv_row', idx),
                graphics.to_gl_rect(item_rect, ui.win_height),
                bg,
                0,
                parent=clip_group,
                radii=(item_r, item_r, item_r, item_r) if selected else (
                    0.0, 0.0, 0.0, 0.0
                ),
            )

        indent = depth * 16.0
        gl_y = ui.win_height - iy - row_h * 0.5
        if has_kids:
            cx = x + pad + indent + 10.0
            ui.cache.chevron(
                (widget_id, 'tv_ch', idx),
                cx,
                gl_y,
                6.0,
                'down' if is_open else 'right',
                chev_col,
                1,
                parent=clip_group,
            )

        lbl_x = x + pad + indent + 20.0
        if ico is not None:
            ico_sz = max(10.0, row_h - 8.0)
            ico_rect = (lbl_x, iy + (row_h - ico_sz) * 0.5, ico_sz, ico_sz)
            if draw_icon(
                ui, (widget_id, 'tv_ico', idx), ico_rect, ico,
                1, parent=clip_group,
            ):
                lbl_x += ico_sz + 5.0

        ui.cache.label(
            (widget_id, 'tv_lbl', idx),
            lbl,
            lbl_x,
            gl_y,
            fg,
            theme['font_name'],
            theme['font_size'],
            'left',
            'center',
            1,
            parent=clip_group,
        )


def _normalize_table_columns(
    columns: list[Any] | tuple[Any, ...],
) -> list[dict[str, Any]]:
    """Normalize table column specs into uniform dicts."""
    out: list[dict[str, Any]] = []
    for col in columns:
        if isinstance(col, dict):
            key = col['key']
            raw_lbl = col.get('label')
            label = (
                str(raw_lbl)
                if raw_lbl is not None
                else (
                    prop.default_label(key)
                    if isinstance(key, str)
                    else str(key)
                )
            )
            widget = col.get('widget')
            items_spec = col.get('items')
            if widget is None and items_spec is not None:
                widget = 'enum'
            def_align = 'center' if widget == 'button' else 'left'
            align = str(col.get('align', def_align))
            min_val = col.get('min_val')
            max_val = col.get('max_val')
            precision = int(col.get('precision', 2))
            text_spec = col.get('text')
            on_click = col.get('on_click')
        elif isinstance(col, (tuple, list)) and len(col) >= 2:
            key = col[0]
            label = str(col[1])
            align = str(col[2]) if len(col) >= 3 else 'left'
            items_spec = col[3] if len(col) >= 4 else None
            widget = 'enum' if items_spec is not None else None
            min_val = None
            max_val = None
            precision = 2
            text_spec = None
            on_click = None
        else:
            key = col
            label = (
                prop.default_label(col)
                if isinstance(col, str)
                else str(col)
            )
            align = 'left'
            widget = None
            items_spec = None
            min_val = None
            max_val = None
            precision = 2
            text_spec = None
            on_click = None
        if align not in ('left', 'center', 'right'):
            align = 'left'
        out.append({
            'key': key,
            'label': label,
            'align': align,
            'widget': widget,
            'items': items_spec,
            'min_val': min_val,
            'max_val': max_val,
            'precision': precision,
            'text': text_spec,
            'on_click': on_click,
        })
    return out


def _resolve_table_cell_items(
    items_spec: Any, row: Any,
) -> list[tuple[Any, str, Any]]:
    """Resolve per-column or per-row enum items into (val, lbl, icon)."""
    if items_spec is None:
        return []
    raw = items_spec(row) if callable(items_spec) else items_spec
    return normalize_items(raw)


def _open_table_enum_menu(
    ui: Any,
    widget_id: Any,
    cell_rect: Rect,
    row: Any,
    key: Any,
    items: list[tuple[Any, str, Any]],
) -> None:
    """Open the shared floating dropdown overlay anchored to a table cell."""
    ui.open_menu = {
        'id': widget_id,
        'kind': 'dropdown',
        'rect': cell_rect,
        'data': row,
        'key': key,
        'items': items,
    }
    ui.request_redraw()


def _read_table_cell(row: Any, key: Any) -> Any:
    """Read a cell value from a dict, sequence, or plain Python object."""
    if isinstance(row, dict):
        return row.get(key, '')
    if isinstance(row, (list, tuple)) and isinstance(key, int):
        return row[key] if 0 <= key < len(row) else ''
    return getattr(row, str(key), '')


def _table_sort_key(value: Any) -> tuple[int, int, Any]:
    """Build a type-safe sort key handling mixed numbers, strings, and None."""
    if value is None:
        return (1, 0, '')
    if isinstance(value, bool):
        return (0, 0, float(int(value)))
    if isinstance(value, (int, float)):
        return (0, 0, float(value))
    if isinstance(value, str):
        return (0, 1, value.lower())
    return (0, 2, str(value).lower())


def _sorted_table_indices(
    rows: list[Any] | tuple[Any, ...],
    cols: list[dict[str, Any]],
    sort_col: int | None,
    sort_desc: bool,
) -> list[int]:
    """Return original row indices ordered by the active sort column."""
    indices = list(range(len(rows)))
    if sort_col is None or not (0 <= sort_col < len(cols)):
        return indices
    key = cols[sort_col]['key']
    indices.sort(
        key=lambda i: _table_sort_key(_read_table_cell(rows[i], key)),
        reverse=sort_desc,
    )
    return indices


def _table_col_weights(
    ui: Any,
    widget_id: Any,
    count: int,
    weights: list[float] | tuple[float, ...] | None,
) -> list[float]:
    """Resolve and persist normalized column weights for a table."""
    if count <= 0:
        return []
    if weights is not None and len(weights) > 0:
        raw = [max(0.01, float(weights[i])) if i < len(weights) else 1.0
               for i in range(count)]
        total = sum(raw)
        defaults = [v / total for v in raw]
    else:
        defaults = [1.0 / count] * count
    return ui.get_split_weights((widget_id, 't_cols'), defaults)


def _table_col_spans(
    x0: float,
    total_w: float,
    col_weights: list[float],
) -> list[tuple[float, float]]:
    """Convert normalized column weights into (x, width) pixel spans."""
    spans: list[tuple[float, float]] = []
    cx = x0
    rem = total_w
    last = len(col_weights) - 1
    for idx, wt in enumerate(col_weights):
        cw = rem if idx == last else max(1.0, total_w * wt)
        spans.append((cx, cw))
        cx += cw
        rem = max(1.0, rem - cw)
    return spans


def _table_geometry(
    ui: Any,
    rect: Rect,
    row_count: int,
) -> tuple[float, float, float, float, float, float, float, bool]:
    """Return shared (pad, hdr_h, y_hdr, y_body, body_h, item_w, ch, sb)."""
    theme = ui.theme
    _, y, w, h = rect
    pad = 2.0
    hdr_h = float(theme['panel_header_height'])
    row_h = float(theme['row_height'])
    y_hdr = y + pad
    y_body = y_hdr + hdr_h
    body_h = max(1.0, h - 2.0 * pad - hdr_h)
    content_h = row_count * row_h
    has_sb = content_h > body_h + 0.5
    sb_reserve = (float(theme['scrollbar_width']) + 4.0) if has_sb else 0.0
    item_w = max(1.0, w - 2.0 * pad - sb_reserve)
    return pad, hdr_h, y_hdr, y_body, body_h, item_w, content_h, has_sb


def _is_table_col_editable(editable: Any, key: Any) -> bool:
    """Return True if column ``key`` allows inline editing."""
    if isinstance(editable, bool):
        return editable
    return key in editable


def _set_table_cell(row: Any, key: Any, value: Any) -> None:
    """Write ``value`` into a dict, list, or plain Python object row."""
    if isinstance(row, dict):
        row[key] = value
    elif isinstance(row, list) and isinstance(key, int):
        if 0 <= key < len(row):
            row[key] = value
    else:
        setattr(row, str(key), value)


def _write_table_cell(row: Any, key: Any, raw: str, orig_val: Any) -> bool:
    """Parse ``raw`` using ``orig_val``'s type and write back to ``row``."""
    if isinstance(orig_val, int) and not isinstance(orig_val, bool):
        parsed = prop.parse_number(raw, True)
        if parsed is None:
            return False
        new_val: Any = int(parsed)
    elif isinstance(orig_val, float):
        parsed = prop.parse_number(raw, False)
        if parsed is None:
            return False
        new_val = float(parsed)
    else:
        new_val = raw
    _set_table_cell(row, key, new_val)
    return new_val != orig_val


def _read_table_active(data: Any, key: str) -> int | None:
    """Read optional active row index (None means no row selected)."""
    val = prop.get_prop(data, key)
    return None if val is None else int(val)


def _table_checkbox_rect(
    cx: float,
    iy: float,
    cw: float,
    row_h: float,
    align: str,
    t_pad: float,
) -> Rect:
    """Return the (x, y, size, size) rect for an inline table checkbox."""
    size = min(14.0, max(10.0, row_h - 8.0))
    if align == 'center':
        bx = cx + (cw - size) * 0.5
    elif align == 'right':
        bx = cx + cw - t_pad - size
    else:
        bx = cx + t_pad
    by = iy + (row_h - size) * 0.5
    return (bx, by, size, size)


def _scroll_table_row_into_view(
    scroll_state: list[float],
    vis_idx: int,
    row_h: float,
    body_h: float,
    content_h: float,
) -> None:
    """Adjust vertical scroll offset so ``vis_idx`` stays fully visible."""
    top = vis_idx * row_h
    bot = top + row_h
    if top < scroll_state[1]:
        scroll_state[1] = top
    elif bot > scroll_state[1] + body_h:
        scroll_state[1] = bot - body_h
    max_s = max(0.0, content_h - body_h)
    scroll_state[1] = max(0.0, min(max_s, scroll_state[1]))


def _table_slider_value(
    mouse_x: float,
    sx: float,
    sw: float,
    min_v: float,
    max_v: float,
    is_int: bool,
    precision: int,
) -> int | float:
    """Map horizontal pointer position inside a slider cell to a value."""
    ratio = max(0.0, min(1.0, (mouse_x - sx) / max(1.0, sw)))
    raw = min_v + ratio * (max_v - min_v)
    if is_int:
        return int(round(raw))
    return round(float(raw), precision)


def interact_table(
    ui: Any,
    widget_id: Any,
    rect: Rect | None,
    columns: list[Any] | tuple[Any, ...],
    rows: list[Any] | tuple[Any, ...],
    data: Any,
    active_index_key: str,
    weights: list[float] | tuple[float, ...] | None = None,
    resizable: bool = True,
    sortable: bool = True,
    editable: bool | list[Any] | tuple[Any, ...] | set[Any] = False,
) -> bool:
    """Process keyboard nav, cell edit, column resize, sort, and row clicks."""
    cols = _normalize_table_columns(columns)
    if rect is None or not cols:
        return ui.was_modified(widget_id)
    x, _, w, _ = rect
    pad, hdr_h, y_hdr, y_body, body_h, item_w, content_h, _ = _table_geometry(
        ui, rect, len(rows),
    )
    col_weights = _table_col_weights(ui, widget_id, len(cols), weights)
    spans = _table_col_spans(x + pad, item_w, col_weights)
    split_id = (widget_id, 't_cols')
    slider_id = (widget_id, 't_slider')
    row_h = float(ui.theme['row_height'])

    # Active inline slider drag
    sdrag = ui.drag_state
    if sdrag is not None and sdrag.get('id') == slider_id:
        if ui.mouse_down:
            new_v = _table_slider_value(
                ui.mouse_x,
                sdrag['x'],
                sdrag['w'],
                sdrag['min_val'],
                sdrag['max_val'],
                sdrag['is_int'],
                sdrag['precision'],
            )
            old_v = _read_table_cell(sdrag['row'], sdrag['key'])
            ui.set_cursor('size_ew')
            if new_v != old_v:
                _set_table_cell(sdrag['row'], sdrag['key'], new_v)
                ui.mark_modified(widget_id)
                return True
            return ui.was_modified(widget_id)
        ui.drag_state = None

    # Keyboard navigation & edit shortcut when table is focused
    if (
        ui.focused_id == widget_id
        and ui.focused_editor is None
        and ui.open_menu is None
        and rows
    ):
        sort_col, sort_desc = ui.get_table_sort(widget_id)
        order = _sorted_table_indices(rows, cols, sort_col, sort_desc)
        current_idx = _read_table_active(data, active_index_key)
        has_sel = current_idx is not None and current_idx in order
        cur_vis = order.index(current_idx) if has_sel else -1
        cur_col = ui.get_table_col(widget_id, len(cols))
        new_vis: int | None = None
        if ui.consume_key(graphics.KEY_UP):
            new_vis = max(0, cur_vis - 1) if has_sel else len(order) - 1
        elif ui.consume_key(graphics.KEY_DOWN):
            new_vis = min(len(order) - 1, cur_vis + 1) if has_sel else 0
        elif ui.consume_key(graphics.KEY_HOME):
            new_vis = 0
        elif ui.consume_key(graphics.KEY_END):
            new_vis = len(order) - 1
        elif ui.consume_key(graphics.KEY_LEFT):
            if cur_col > 0:
                ui.set_table_col(widget_id, cur_col - 1)
            return ui.was_modified(widget_id)
        elif ui.consume_key(graphics.KEY_RIGHT):
            if cur_col < len(cols) - 1:
                ui.set_table_col(widget_id, cur_col + 1)
            return ui.was_modified(widget_id)

        if new_vis is not None:
            _scroll_table_row_into_view(
                ui.get_scroll(widget_id), new_vis, row_h, body_h, content_h,
            )
            orig_idx = order[new_vis]
            if orig_idx != current_idx:
                prop.set_prop(data, active_index_key, orig_idx)
                ui.mark_modified(widget_id)
                return True
            ui.request_redraw()
            return ui.was_modified(widget_id)

        if (
            ui.consume_key(graphics.KEY_ENTER)
            or ui.consume_key(graphics.KEY_F1 + 1)
            or ui.consume_key(graphics.KEY_SPACE)
        ):
            if current_idx is not None and 0 <= current_idx < len(rows):
                col_spec = cols[cur_col]
                c_key = col_spec['key']
                c_widget = col_spec['widget']
                if c_widget == 'button':
                    cb = col_spec['on_click']
                    if callable(cb):
                        cb(rows[current_idx])
                    ui.mark_modified(widget_id)
                    return True
                if editable and _is_table_col_editable(editable, c_key):
                    norm_items = _resolve_table_cell_items(
                        col_spec['items'], rows[current_idx],
                    )
                    cell_val = _read_table_cell(rows[current_idx], c_key)
                    if norm_items and has_sel:
                        cx, cw = spans[cur_col]
                        iy = y_body + cur_vis * row_h - ui.get_scroll(
                            widget_id,
                        )[1]
                        _open_table_enum_menu(
                            ui,
                            widget_id,
                            (cx, iy, cw, row_h),
                            rows[current_idx],
                            c_key,
                            norm_items,
                        )
                    elif isinstance(cell_val, bool):
                        _set_table_cell(
                            rows[current_idx], c_key, not cell_val,
                        )
                        ui.mark_modified(widget_id)
                        return True
                    else:
                        ui.table_edit_pending = (
                            widget_id, current_idx, cur_col,
                        )
                        ui.request_redraw()

    # Active column divider drag
    drag = ui.split_drag
    if drag is not None and drag['id'] == split_id:
        if ui.mouse_down:
            idx = int(drag['index'])
            delta = (ui.mouse_x - drag['start_mouse']) / max(1.0, drag['span'])
            w_a = drag['start_weights'][idx]
            w_b = drag['start_weights'][idx + 1]
            pair_sum = w_a + w_b
            min_f = min(pair_sum * 0.45, 24.0 / max(1.0, drag['span']))
            new_a = max(min_f, min(pair_sum - min_f, w_a + delta))
            col_weights[idx] = new_a
            col_weights[idx + 1] = pair_sum - new_a
            ui.set_cursor('size_ew')
            return ui.was_modified(widget_id)
        ui.split_drag = None

    # Header divider hover/drag and column sort click
    hdr_rect = (x + pad, y_hdr, max(1.0, w - 2.0 * pad), hdr_h)
    if ui.hit_test(hdr_rect, widget_id):
        if resizable and len(cols) > 1:
            for idx in range(len(cols) - 1):
                bx = spans[idx][0] + spans[idx][1]
                if abs(ui.mouse_x - bx) <= 6.0:
                    ui.set_cursor('size_ew')
                    if ui.mouse_pressed:
                        ui.split_drag = {
                            'id': split_id,
                            'index': idx,
                            'start_mouse': ui.mouse_x,
                            'start_weights': list(col_weights),
                            'span': max(1.0, item_w),
                        }
                    return ui.was_modified(widget_id)
        if sortable and ui.mouse_pressed:
            for idx, (cx, cw) in enumerate(spans):
                if cx <= ui.mouse_x <= cx + cw:
                    ui.cycle_table_sort(widget_id, idx)
                    return ui.was_modified(widget_id)

    # Row click selection & double-click inline cell edit
    if not rows:
        return ui.was_modified(widget_id)
    body_rect = (x + pad, y_body, item_w, body_h)
    if not ui.hit_test(body_rect, widget_id) or not ui.mouse_pressed:
        return ui.was_modified(widget_id)

    ui.focus_widget(widget_id)
    scroll_y = ui.get_scroll(widget_id)[1]
    vis_idx = int((ui.mouse_y - y_body + scroll_y) // row_h)
    sort_col, sort_desc = ui.get_table_sort(widget_id)
    order = _sorted_table_indices(rows, cols, sort_col, sort_desc)
    current_idx = _read_table_active(data, active_index_key)
    if not (0 <= vis_idx < len(order)):
        if current_idx is not None:
            prop.set_prop(data, active_index_key, None)
            ui.mark_modified(widget_id)
            return True
        return ui.was_modified(widget_id)

    orig_idx = order[vis_idx]
    if ui.ctrl_down and orig_idx == current_idx:
        prop.set_prop(data, active_index_key, None)
        ui.mark_modified(widget_id)
        return True

    changed = False
    if orig_idx != current_idx:
        prop.set_prop(data, active_index_key, orig_idx)
        ui.mark_modified(widget_id)
        changed = True

    clicked_col: int | None = None
    for c_idx, (cx, cw) in enumerate(spans):
        if cx <= ui.mouse_x <= cx + cw:
            clicked_col = c_idx
            ui.set_table_col(widget_id, c_idx)
            break

    if not ui.ctrl_down and clicked_col is not None:
        col_spec = cols[clicked_col]
        c_key = col_spec['key']
        c_align = col_spec['align']
        c_widget = col_spec['widget']
        cx, cw = spans[clicked_col]
        iy = y_body + vis_idx * row_h - scroll_y

        if c_widget == 'button':
            btn_rect = (
                cx + 3.0, iy + 2.0, max(4.0, cw - 6.0), max(10.0, row_h - 4.0),
            )
            if ui.point_in_rect(btn_rect):
                cb = col_spec['on_click']
                if callable(cb):
                    cb(rows[orig_idx])
                ui.mark_modified(widget_id)
                return True
        elif editable and _is_table_col_editable(editable, c_key):
            norm_items = _resolve_table_cell_items(
                col_spec['items'], rows[orig_idx],
            )
            cell_val = _read_table_cell(rows[orig_idx], c_key)
            if c_widget == 'slider':
                if ui.double_clicked:
                    ui.table_edit_pending = (widget_id, orig_idx, clicked_col)
                    ui.request_redraw()
                else:
                    sx = cx + 3.0
                    sw = max(1.0, cw - 6.0)
                    min_v = (
                        0.0 if col_spec['min_val'] is None
                        else float(col_spec['min_val'])
                    )
                    max_v = (
                        1.0 if col_spec['max_val'] is None
                        else float(col_spec['max_val'])
                    )
                    is_int = (
                        isinstance(cell_val, int)
                        and not isinstance(cell_val, bool)
                    )
                    prec = int(col_spec['precision'])
                    new_v = _table_slider_value(
                        ui.mouse_x, sx, sw, min_v, max_v, is_int, prec,
                    )
                    ui.drag_state = {
                        'id': slider_id,
                        'row': rows[orig_idx],
                        'key': c_key,
                        'x': sx,
                        'w': sw,
                        'min_val': min_v,
                        'max_val': max_v,
                        'is_int': is_int,
                        'precision': prec,
                    }
                    ui.set_cursor('size_ew')
                    if new_v != cell_val:
                        _set_table_cell(rows[orig_idx], c_key, new_v)
                        ui.mark_modified(widget_id)
                        return True
            elif norm_items:
                chev_hit = (cx + cw - 18.0, iy, 18.0, row_h)
                if ui.point_in_rect(chev_hit) or ui.double_clicked:
                    _open_table_enum_menu(
                        ui,
                        widget_id,
                        (cx, iy, cw, row_h),
                        rows[orig_idx],
                        c_key,
                        norm_items,
                    )
            elif isinstance(cell_val, bool):
                cbx, cby, cbs, _ = _table_checkbox_rect(
                    cx, iy, cw, row_h, c_align,
                    float(ui.theme['text_padding']),
                )
                cb_hit = (cbx - 3.0, cby - 3.0, cbs + 6.0, cbs + 6.0)
                if ui.point_in_rect(cb_hit) or ui.double_clicked:
                    _set_table_cell(rows[orig_idx], c_key, not cell_val)
                    ui.mark_modified(widget_id)
                    return True
            elif ui.double_clicked:
                ui.table_edit_pending = (widget_id, orig_idx, clicked_col)
                ui.request_redraw()

    return changed or ui.was_modified(widget_id)


def render_table(
    ui: Any,
    widget_id: Any,
    rect: Rect,
    columns: list[Any] | tuple[Any, ...],
    rows: list[Any] | tuple[Any, ...],
    data: Any,
    active_index_key: str,
    weights: list[float] | tuple[float, ...] | None = None,
    resizable: bool = True,
    sortable: bool = True,
    editable: bool | list[Any] | tuple[Any, ...] | set[Any] = False,
    radii: Radii | None = None,
) -> None:
    """Render a sortable, resizable, editable, scrollable multi-col table."""
    cols = _normalize_table_columns(columns)
    if not cols:
        return
    is_editing_this = (
        isinstance(ui.focused_id, tuple)
        and len(ui.focused_id) == 4
        and ui.focused_id[0] == widget_id
        and ui.focused_id[1] == 't_edit'
    )
    if ui.disabled and (ui.focused_id == widget_id or is_editing_this):
        ui.clear_focus(commit=False)
        is_editing_this = False
    if not ui.disabled:
        ui.register_focusable(
            widget_id, lambda: ui.focus_widget(widget_id),
        )

    theme = ui.theme
    r = float(theme['corner_radius'])
    rad = (r, r, r, r) if radii is None else radii
    x, y, w, h = rect
    row_h = float(theme['row_height'])
    t_pad = float(theme['text_padding'])
    pad, hdr_h, y_hdr, y_body, body_h, item_w, content_h, _ = _table_geometry(
        ui, rect, len(rows),
    )

    focused_table = (
        not ui.disabled and (ui.focused_id == widget_id or is_editing_this)
    )
    ui.cache.bordered_rect(
        (widget_id, 'tb_bg'),
        graphics.to_gl_rect(rect, ui.win_height),
        theme['frame_bg'],
        theme['focus_border'] if focused_table else theme['border'],
        theme['border_width'],
        ui.layer(graphics.LAYER_WIDGET),
        parent=ui.current_clip,
        radii=rad,
    )

    col_weights = _table_col_weights(ui, widget_id, len(cols), weights)
    spans = _table_col_spans(x + pad, item_w, col_weights)
    sort_col, sort_desc = ui.get_table_sort(widget_id)

    # Header bar
    hdr_w = max(1.0, w - 2.0 * pad)
    hdr_rect = (x + pad, y_hdr, hdr_w, hdr_h)
    item_r = max(0.0, r - 1.5)
    ui.cache.rect(
        (widget_id, 'tb_hdr'),
        graphics.to_gl_rect(hdr_rect, ui.win_height),
        theme['panel_header'],
        ui.layer(graphics.LAYER_WIDGET) + 1,
        parent=ui.current_clip,
        radii=(item_r, item_r, 0.0, 0.0),
    )
    ui.cache.rect(
        (widget_id, 'tb_hdr_sep'),
        graphics.to_gl_rect(
            (x + pad, y_body - 1.0, hdr_w, 1.0), ui.win_height,
        ),
        theme['border'],
        ui.layer(graphics.LAYER_WIDGET_FG) + 2,
        parent=ui.current_clip,
        radii=(0.0, 0.0, 0.0, 0.0),
    )

    split_id = (widget_id, 't_cols')
    drag = ui.split_drag
    drag_idx = (
        int(drag['index'])
        if drag is not None and drag['id'] == split_id
        else -1
    )
    in_hdr = ui.hit_test(hdr_rect, widget_id)
    hover_div = -1
    if resizable and in_hdr and len(cols) > 1:
        for idx in range(len(cols) - 1):
            bx = spans[idx][0] + spans[idx][1]
            if abs(ui.mouse_x - bx) <= 6.0:
                hover_div = idx
                break

    hdr_gl_y = ui.win_height - y_hdr - hdr_h * 0.5
    for idx, col_spec in enumerate(cols):
        label = col_spec['label']
        align = col_spec['align']
        cx, cw = spans[idx]
        cell_rect = (cx, y_hdr, cw, hdr_h)
        is_sorted = idx == sort_col
        is_hot = (
            sortable
            and in_hdr
            and hover_div < 0
            and drag_idx < 0
            and ui.point_in_rect(cell_rect)
        )
        if is_hot:
            ui.cache.rect(
                (widget_id, 'tb_hhot', idx),
                graphics.to_gl_rect(cell_rect, ui.win_height),
                theme['panel_header_hot'],
                ui.layer(graphics.LAYER_WIDGET) + 2,
                parent=ui.current_clip,
                radii=(
                    item_r if idx == 0 else 0.0,
                    item_r if idx == len(cols) - 1 else 0.0,
                    0.0,
                    0.0,
                ),
            )
        chevron_pad = 14.0 if is_sorted else 0.0
        hclip_rect = (
            cx + 2.0,
            y_hdr,
            max(1.0, cw - 4.0 - chevron_pad),
            hdr_h,
        )
        hclip = ui.cache.get_scissor(
            (widget_id, 'tb_hclip', idx),
            graphics.to_gl_scissor(hclip_rect, ui.win_height, ui.pixel_ratio),
            order=ui.layer(graphics.LAYER_WIDGET_FG),
            parent=ui.current_clip,
        )
        if align == 'right':
            tx = cx + cw - t_pad - chevron_pad
        elif align == 'center':
            tx = cx + (cw - chevron_pad) * 0.5
        else:
            tx = cx + t_pad
        ui.cache.label(
            (widget_id, 'tb_hlbl', idx),
            label,
            tx,
            hdr_gl_y,
            theme['text'] if (is_sorted or is_hot) else theme['text_muted'],
            theme['font_name'],
            theme['font_size'],
            align,
            'center',
            1,
            parent=hclip,
        )
        if is_sorted:
            ui.cache.chevron(
                (widget_id, 'tb_sort', idx),
                cx + cw - 9.0,
                hdr_gl_y,
                5.5,
                'down' if sort_desc else 'up',
                theme['accent'],
                ui.layer(graphics.LAYER_WIDGET_FG) + 2,
                parent=ui.current_clip,
            )
        if idx < len(cols) - 1:
            bx = cx + cw
            div_active = idx == drag_idx
            div_hot = idx == hover_div
            div_col = (
                theme['accent']
                if div_active
                else (
                    theme['scrollbar_thumb_hot']
                    if div_hot
                    else theme['separator']
                )
            )
            div_w = 2.0 if (div_active or div_hot) else 1.0
            div_h = max(1.0, hdr_h - 6.0)
            ui.cache.rect(
                (widget_id, 'tb_hdiv', idx),
                graphics.to_gl_rect(
                    (bx - div_w * 0.5, y_hdr + 3.0, div_w, div_h),
                    ui.win_height,
                ),
                div_col,
                ui.layer(graphics.LAYER_WIDGET_FG) + 2,
                parent=ui.current_clip,
                radii=(0.0, 0.0, 0.0, 0.0),
            )

    # Scrollable body
    body_inner = (x + pad, y_body, hdr_w, body_h)
    scroll_state = ui.get_scroll(widget_id)
    handle_scrollbar_v(ui, widget_id, body_inner, content_h, scroll_state)
    scroll_y = scroll_state[1]

    body_clip_rect = (x + pad, y_body, item_w, body_h)
    body_clip = ui.cache.get_scissor(
        (widget_id, 'tb_clip'),
        graphics.to_gl_scissor(body_clip_rect, ui.win_height, ui.pixel_ratio),
        order=ui.layer(graphics.LAYER_WIDGET_FG),
        parent=ui.current_clip,
    )

    order = _sorted_table_indices(rows, cols, sort_col, sort_desc)
    current_idx = _read_table_active(data, active_index_key)
    in_body = ui.hit_test(body_clip_rect, widget_id)

    visible_rows: list[tuple[int, int, float, Color]] = []
    for vis_idx, orig_idx in enumerate(order):
        iy = y_body + vis_idx * row_h - scroll_y
        if iy + row_h < y_body or iy > y_body + body_h:
            continue
        row_rect = (x + pad, iy, item_w, row_h)
        selected = current_idx is not None and orig_idx == current_idx
        hovered = in_body and ui.point_in_rect(row_rect)

        if selected:
            bg = theme['accent']
            fg = theme['text_on_accent']
        elif hovered:
            bg = theme['widget_hot']
            fg = theme['text']
        elif vis_idx % 2 == 1:
            bg = theme['list_row_alt']
            fg = theme['text']
        else:
            bg = None
            fg = theme['text']

        if bg is not None:
            ui.cache.rect(
                (widget_id, 'tb_row', vis_idx),
                graphics.to_gl_rect(row_rect, ui.win_height),
                bg,
                0,
                parent=body_clip,
                radii=(item_r, item_r, item_r, item_r) if selected else (
                    0.0, 0.0, 0.0, 0.0
                ),
            )
        visible_rows.append((vis_idx, orig_idx, iy, fg))

    # Resolve active or newly-started inline cell editor
    edit_orig: int | None = None
    edit_col: int | None = None
    just_started = False
    pending = ui.table_edit_pending
    if (
        editable
        and not ui.disabled
        and pending is not None
        and pending[0] == widget_id
    ):
        edit_orig, edit_col = pending[1], pending[2]
        ui.table_edit_pending = None
        just_started = True
    elif is_editing_this:
        edit_orig, edit_col = ui.focused_id[2], ui.focused_id[3]

    active_col = ui.get_table_col(widget_id, len(cols))
    show_active_cell = (
        focused_table
        and edit_orig is None
        and bool(editable)
        and current_idx is not None
    )

    # Per-column clipped cell labels + subtle column guides
    for col_idx, col_spec in enumerate(cols):
        key = col_spec['key']
        align = col_spec['align']
        c_widget = col_spec['widget']
        items_spec = col_spec['items']
        cx, cw = spans[col_idx]
        if col_idx < len(cols) - 1:
            ui.cache.rect(
                (widget_id, 'tb_cdiv', col_idx),
                graphics.to_gl_rect(
                    (cx + cw - 0.5, y_body, 1.0, body_h), ui.win_height,
                ),
                theme['border'],
                1,
                parent=body_clip,
                radii=(0.0, 0.0, 0.0, 0.0),
            )
        cclip_rect = (cx + 2.0, y_body, max(1.0, cw - 4.0), body_h)
        cclip = ui.cache.get_scissor(
            (widget_id, 'tb_cclip', col_idx),
            graphics.to_gl_scissor(cclip_rect, ui.win_height, ui.pixel_ratio),
            order=2,
            parent=body_clip,
        )
        if align == 'right':
            tx = cx + cw - t_pad
        elif align == 'center':
            tx = cx + cw * 0.5
        else:
            tx = cx + t_pad

        for vis_idx, orig_idx, iy, fg in visible_rows:
            val = _read_table_cell(rows[orig_idx], key)
            if orig_idx == edit_orig and col_idx == edit_col:
                edit_rect = (
                    cx + 1.0,
                    iy + 1.0,
                    max(8.0, cw - 2.0),
                    max(14.0, row_h - 2.0),
                )
                ui.cache.bordered_rect(
                    (widget_id, 'tb_ebg'),
                    graphics.to_gl_rect(edit_rect, ui.win_height),
                    theme['input_bg'],
                    theme['focus_border'],
                    theme['border_width'],
                    3,
                    parent=body_clip,
                    radii=(item_r, item_r, item_r, item_r),
                )
                in_rect = (
                    edit_rect[0] + t_pad,
                    edit_rect[1] + 1.0,
                    max(4.0, edit_rect[2] - 2.0 * t_pad),
                    max(4.0, edit_rect[3] - 2.0),
                )
                bundle = ui.cache.text_input(
                    (widget_id, 'tb_edit'),
                    graphics.to_gl_rect(in_rect, ui.win_height),
                    theme,
                    4,
                    multiline=False,
                    parent=body_clip,
                )
                cell_id = (widget_id, 't_edit', orig_idx, col_idx)

                def _commit(
                    raw: str,
                    r_obj: Any = rows[orig_idx],
                    c_key: Any = key,
                    o_val: Any = val,
                ) -> None:
                    if _write_table_cell(r_obj, c_key, raw, o_val):
                        ui.mark_modified(widget_id)

                if just_started:
                    bundle['doc'].text = '' if val is None else str(val)
                    ui.focus_text_editor(
                        cell_id,
                        bundle,
                        edit_rect,
                        on_change=None,
                        on_commit=_commit,
                        multiline=False,
                        select_all=True,
                    )
                else:
                    ui.register_focused_editor(
                        cell_id,
                        bundle,
                        edit_rect,
                        on_change=None,
                        on_commit=_commit,
                        multiline=False,
                    )
                    bundle['caret'].visible = True
                if in_body and ui.point_in_rect(edit_rect):
                    ui.set_cursor('text')
                continue

            if (
                show_active_cell
                and orig_idx == current_idx
                and col_idx == active_col
            ):
                cell_hl = (
                    cx + 1.0,
                    iy + 1.0,
                    max(4.0, cw - 2.0),
                    max(4.0, row_h - 2.0),
                )
                ui.cache.bordered_rect(
                    (widget_id, 'tb_acell'),
                    graphics.to_gl_rect(cell_hl, ui.win_height),
                    (0.0, 0.0, 0.0, 0.11),
                    theme['text_on_accent'],
                    1.2,
                    1,
                    parent=body_clip,
                    radii=(item_r, item_r, item_r, item_r),
                )

            if c_widget == 'button':
                btn_rect = (
                    cx + 3.0,
                    iy + 2.0,
                    max(4.0, cw - 6.0),
                    max(10.0, row_h - 4.0),
                )
                btn_r = min(3.0, float(theme['corner_radius']))
                btn_hot = (
                    in_body and not ui.disabled and ui.point_in_rect(btn_rect)
                )
                ui.cache.bordered_rect(
                    (widget_id, 'tb_btn', col_idx, vis_idx),
                    graphics.to_gl_rect(btn_rect, ui.win_height),
                    theme['widget_hot'] if btn_hot else theme['widget_bg'],
                    theme['border'],
                    theme['border_width'],
                    1,
                    parent=cclip,
                    radii=(btn_r, btn_r, btn_r, btn_r),
                )
                t_spec = col_spec['text']
                if callable(t_spec):
                    btn_lbl = str(t_spec(rows[orig_idx]))
                elif t_spec is not None:
                    btn_lbl = str(t_spec)
                else:
                    btn_lbl = str(col_spec['label'])
                gl_y = ui.win_height - iy - row_h * 0.5
                ui.cache.label(
                    (widget_id, 'tb_blbl', col_idx, vis_idx),
                    btn_lbl,
                    btn_rect[0] + btn_rect[2] * 0.5,
                    gl_y,
                    theme['text'],
                    theme['font_name'],
                    theme['font_size'],
                    'center',
                    'center',
                    2,
                    parent=cclip,
                )
                continue

            if c_widget == 'slider':
                sl_rect = (
                    cx + 3.0,
                    iy + 2.0,
                    max(4.0, cw - 6.0),
                    max(10.0, row_h - 4.0),
                )
                sl_r = min(3.0, float(theme['corner_radius']))
                min_v = (
                    0.0 if col_spec['min_val'] is None
                    else float(col_spec['min_val'])
                )
                max_v = (
                    1.0 if col_spec['max_val'] is None
                    else float(col_spec['max_val'])
                )
                num = float(val) if isinstance(val, (int, float)) else min_v
                span_v = max(1e-6, max_v - min_v)
                frac = max(0.0, min(1.0, (num - min_v) / span_v))
                sl_hot = (
                    in_body
                    and not ui.disabled
                    and _is_table_col_editable(editable, key)
                    and ui.point_in_rect(sl_rect)
                )
                if sl_hot:
                    ui.set_cursor('size_ew')
                ui.cache.bordered_rect(
                    (widget_id, 'tb_sl', col_idx, vis_idx),
                    graphics.to_gl_rect(sl_rect, ui.win_height),
                    theme['input_hot'] if sl_hot else theme['input_bg'],
                    theme['border'],
                    theme['border_width'],
                    1,
                    parent=cclip,
                    radii=(sl_r, sl_r, sl_r, sl_r),
                )
                fill_w = max(0.0, (sl_rect[2] - 2.0) * frac)
                if fill_w > 0.5:
                    fill_rect = (
                        sl_rect[0] + 1.0,
                        sl_rect[1] + 1.0,
                        fill_w,
                        max(1.0, sl_rect[3] - 2.0),
                    )
                    ui.cache.rect(
                        (widget_id, 'tb_slf', col_idx, vis_idx),
                        graphics.to_gl_rect(fill_rect, ui.win_height),
                        theme['slider_fill'],
                        2,
                        parent=cclip,
                        radii=(
                            max(0.0, sl_r - 1.0),
                            max(0.0, sl_r - 1.0) if frac > 0.98 else 0.0,
                            max(0.0, sl_r - 1.0) if frac > 0.98 else 0.0,
                            max(0.0, sl_r - 1.0),
                        ),
                    )
                is_int = isinstance(val, int) and not isinstance(val, bool)
                sl_txt = prop.format_number(
                    num, is_int, int(col_spec['precision']),
                )
                gl_y = ui.win_height - iy - row_h * 0.5
                ui.cache.label(
                    (widget_id, 'tb_sll', col_idx, vis_idx),
                    sl_txt,
                    sl_rect[0] + sl_rect[2] * 0.5,
                    gl_y,
                    theme['text_active'],
                    theme['font_name'],
                    theme['font_size'],
                    'center',
                    'center',
                    3,
                    parent=cclip,
                )
                continue

            if isinstance(val, bool):
                cb_rect = _table_checkbox_rect(
                    cx, iy, cw, row_h, align, t_pad,
                )
                cb_r = min(3.0, float(theme['corner_radius']))
                row_sel = current_idx is not None and orig_idx == current_idx
                cb_hot = (
                    in_body
                    and not ui.disabled
                    and _is_table_col_editable(editable, key)
                    and ui.point_in_rect(cb_rect)
                )
                if row_sel:
                    cb_bg = theme['widget_bg'] if val else theme['input_bg']
                    cb_bd = theme['border']
                    cb_mk = theme['text_on_accent']
                else:
                    cb_bg = (
                        theme['accent']
                        if val
                        else (
                            theme['input_hot'] if cb_hot else theme['input_bg']
                        )
                    )
                    cb_bd = theme['border']
                    cb_mk = theme['text_on_accent']
                ui.cache.bordered_rect(
                    (widget_id, 'tb_cb', col_idx, vis_idx),
                    graphics.to_gl_rect(cb_rect, ui.win_height),
                    cb_bg,
                    cb_bd,
                    theme['border_width'],
                    1,
                    parent=cclip,
                    radii=(cb_r, cb_r, cb_r, cb_r),
                )
                if val:
                    mk_x = cb_rect[0] + cb_rect[2] * 0.5
                    mk_y = ui.win_height - (cb_rect[1] + cb_rect[3] * 0.5)
                    ui.cache.chevron(
                        (widget_id, 'tb_cbm', col_idx, vis_idx),
                        mk_x,
                        mk_y,
                        cb_rect[2] * 0.58,
                        'check',
                        cb_mk,
                        2,
                        thickness=1.05,
                        parent=cclip,
                    )
                continue

            norm_items = _resolve_table_cell_items(items_spec, rows[orig_idx])
            cell_icon: Any = None
            if norm_items:
                text_val = '' if val is None else str(val)
                for it_val, it_lbl, it_ico in norm_items:
                    if it_val == val:
                        text_val = it_lbl
                        cell_icon = it_ico
                        break
            else:
                text_val = '' if val is None else str(val)

            has_dd = bool(norm_items) and _is_table_col_editable(editable, key)
            gl_y = ui.win_height - iy - row_h * 0.5
            lbl_x = tx - 14.0 if (has_dd and align == 'right') else tx
            if cell_icon is not None and align == 'left':
                ico_sz = max(10.0, row_h - 8.0)
                ico_rect = (
                    cx + t_pad, iy + (row_h - ico_sz) * 0.5, ico_sz, ico_sz,
                )
                if draw_icon(
                    ui, (widget_id, 'tb_ico', col_idx, vis_idx),
                    ico_rect, cell_icon, 1, parent=cclip,
                ):
                    lbl_x += ico_sz + 5.0
            ui.cache.label(
                (widget_id, 'tb_cell', col_idx, vis_idx),
                text_val,
                lbl_x,
                gl_y,
                fg,
                theme['font_name'],
                theme['font_size'],
                align,
                'center',
                1,
                parent=cclip,
            )
            if has_dd:
                row_sel = current_idx is not None and orig_idx == current_idx
                dd_col = (
                    theme['text_on_accent'] if row_sel else theme['text_muted']
                )
                ui.cache.chevron(
                    (widget_id, 'tb_dd', col_idx, vis_idx),
                    cx + cw - 9.0,
                    gl_y,
                    5.0,
                    'down',
                    dd_col,
                    2,
                    parent=cclip,
                )


def interact_tabs(
    ui: Any,
    widget_id: Any,
    rect: Rect | None,
    data: Any,
    key: str,
    items: list[tuple[Any, str, Any]],
) -> Any:
    """Handle clicks on a horizontal tab bar and return current active tab."""
    current = prop.get_prop(data, key)
    if rect is None or not items:
        return current
    x, y, w, h = rect
    count = len(items)
    border = float(ui.theme['border_width'])
    step_w = (w + border * (count - 1)) / count
    for idx, (val, _lbl, _ico) in enumerate(items):
        tx = x + idx * (step_w - border)
        tw = (x + w - tx) if idx == count - 1 else step_w
        tab_id = (widget_id, 'tab', idx)
        hovered = ui.hit_test((tx, y, tw, h), tab_id)
        if hovered:
            ui.hot_id = tab_id
        if ui.handle_button_click(tab_id, hovered):
            if current != val:
                prop.set_prop(data, key, val)
                current = val
                ui.mark_modified(widget_id)
    return current


def render_tabs(
    ui: Any,
    widget_id: Any,
    rect: Rect,
    data: Any,
    key: str,
    items: list[tuple[Any, str, Any]],
) -> None:
    """Render a Blender-style top-rounded tab bar with active accent strip."""
    if not items:
        return
    theme = ui.theme
    current = prop.get_prop(data, key)
    x, y, w, h = rect
    count = len(items)
    border = float(theme['border_width'])
    r = float(theme['corner_radius'])
    step_w = (w + border * (count - 1)) / count

    for idx, (val, lbl, ico) in enumerate(items):
        tx = x + idx * (step_w - border)
        tw = (x + w - tx) if idx == count - 1 else step_w
        tab_rect = (tx, y, tw, h)
        tab_id = (widget_id, 'tab', idx)
        ui.store_rect(tab_id, tab_rect)
        active = val == current
        hovered = ui.hit_test(tab_rect, tab_id)

        if active:
            bg = theme['panel_header_hot']
            fg = theme['text_active']
        elif hovered:
            bg = theme['widget_hot']
            fg = theme['text']
        else:
            bg = theme['box_bg']
            fg = theme['text_muted']

        order = ui.layer(graphics.LAYER_WIDGET + (1 if active else 0))
        ui.cache.bordered_rect(
            (tab_id, 'bg'),
            graphics.to_gl_rect(tab_rect, ui.win_height),
            bg,
            theme['border'],
            border,
            order,
            parent=ui.current_clip,
            radii=(r, r, 0.0, 0.0),
        )
        if active:
            bar_rect = (tx + 1.0, y + h - 2.0, max(1.0, tw - 2.0), 2.0)
            ui.cache.rect(
                (tab_id, 'ind'),
                graphics.to_gl_rect(bar_rect, ui.win_height),
                theme['accent'],
                ui.layer(graphics.LAYER_WIDGET_FG),
                parent=ui.current_clip,
            )
        gl_y = ui.win_height - y - h * 0.5
        content_layer = ui.layer(graphics.LAYER_CONTENT)
        drew_ico = False
        ico_sz = max(10.0, min(h - 8.0, tw - 8.0))
        if ico is not None:
            if not lbl:
                ico_rect = (
                    tx + (tw - ico_sz) * 0.5,
                    y + (h - ico_sz) * 0.5,
                    ico_sz,
                    ico_sz,
                )
                drew_ico = draw_icon(
                    ui, (tab_id, 'ico'), ico_rect, ico,
                    content_layer, parent=ui.current_clip,
                )
            else:
                gap = 5.0
                est_tw = len(lbl) * (float(theme['font_size']) * 0.62)
                grp_w = min(tw - 10.0, ico_sz + gap + est_tw)
                start_x = tx + max(5.0, (tw - grp_w) * 0.5)
                ico_rect = (
                    start_x, y + (h - ico_sz) * 0.5, ico_sz, ico_sz,
                )
                drew_ico = draw_icon(
                    ui, (tab_id, 'ico'), ico_rect, ico,
                    content_layer, parent=ui.current_clip,
                )
                if drew_ico:
                    ui.cache.label(
                        (tab_id, 'lbl'),
                        lbl,
                        start_x + ico_sz + gap,
                        gl_y,
                        fg,
                        theme['font_name'],
                        theme['font_size'],
                        'left',
                        'center',
                        content_layer,
                        parent=ui.current_clip,
                    )
        if lbl and not drew_ico:
            ui.cache.label(
                (tab_id, 'lbl'),
                lbl,
                tx + tw * 0.5,
                gl_y,
                fg,
                theme['font_name'],
                theme['font_size'],
                'center',
                'center',
                content_layer,
                parent=ui.current_clip,
            )


_IMAGE_EXTS = frozenset({
    '.png', '.jpg', '.jpeg', '.webp', '.bmp', '.gif', '.tif', '.tiff',
    '.ico', '.svg',
})


def _image_dimensions(img: Any) -> tuple[float, float]:
    """Return (width, height) for a Pyglet image or Qt QPixmap/QImage."""
    w = img.width() if callable(img.width) else img.width
    h = img.height() if callable(img.height) else img.height
    return (max(1.0, float(w)), max(1.0, float(h)))


def _fit_label(text: str, max_w: float, font_size: float) -> str:
    """Truncate text with ellipsis so it stays within max_w pixels."""
    if not text:
        return ''
    char_w = max(5.0, font_size * 0.62)
    max_chars = max(1, int(max_w / char_w))
    if len(text) <= max_chars:
        return text
    if max_chars <= 3:
        return text[:max_chars]
    return text[:max_chars - 2] + '..'


def _grid_extract_item(
    item: Any,
    image_key: str,
    color_key: str,
    label_key: str,
    subtitle_key: str,
) -> tuple[bool, Any, Any, str, str]:
    """Return (has_img, img_src, color, label, subtitle) for a grid item."""
    if isinstance(item, (str, Path)):
        p = Path(item)
        if p.suffix.lower() in _IMAGE_EXTS:
            return (True, item, None, p.name, '')
        return (False, None, None, str(item), '')
    if hasattr(item, 'width') and hasattr(item, 'height'):
        return (True, item, None, '', '')
    if isinstance(item, dict):
        has_img = image_key in item
        img_src = item.get(image_key)
        col = item.get(color_key)
        lbl = item.get(label_key)
        if lbl is None and 'name' in item:
            lbl = item['name']
        if lbl is None and isinstance(img_src, (str, Path)):
            lbl = Path(img_src).name
        sub = item.get(subtitle_key, '')
        return (
            has_img,
            img_src,
            col,
            '' if lbl is None else str(lbl),
            '' if sub is None else str(sub),
        )
    has_img = hasattr(item, image_key)
    img_src = getattr(item, image_key, None) if has_img else None
    col = getattr(item, color_key, None)
    lbl = getattr(item, label_key, None)
    if lbl is None and hasattr(item, 'name'):
        lbl = getattr(item, 'name')
    if lbl is None and isinstance(img_src, (str, Path)):
        lbl = Path(img_src).name
    sub = getattr(item, subtitle_key, '')
    return (
        has_img,
        img_src,
        col,
        str(item) if lbl is None else str(lbl),
        '' if sub is None else str(sub),
    )


def _grid_metrics(
    rect: Rect,
    count: int,
    item_size: float | tuple[float, float],
    spacing: float,
    mode: str,
    show_label: str,
    theme: dict[str, Any],
) -> dict[str, Any]:
    """Compute virtualized grid or list geometry inside rect."""
    x, y, w, h = rect
    pad = 6.0
    gap = max(0.0, float(spacing))
    sb_w = float(theme['scrollbar_width']) + 4.0
    if isinstance(item_size, (int, float)):
        iw = ih = max(24.0, float(item_size))
    else:
        iw = max(24.0, float(item_size[0]))
        ih = max(24.0, float(item_size[1]))

    view_h = max(1.0, h - 2.0)
    is_list = mode == 'list'
    if is_list:
        lbl_h = 0.0
        tile_h = max(float(theme['row_height']) + 4.0, min(ih, 96.0))
        cols = 1
        rows = count
        content_h = 2.0 * pad + rows * tile_h + max(0, rows - 1) * gap
        has_sb = content_h > view_h + 0.5
        avail_w = max(1.0, w - 2.0 * pad - (sb_w if has_sb else 0.0))
        tile_w = avail_w
    else:
        lbl_h = 18.0 if show_label == 'below' else 0.0
        tile_h = ih + lbl_h
        raw_w = max(1.0, w - 2.0 * pad)
        cols = max(1, int((raw_w + gap) // (iw + gap)))
        rows = (count + cols - 1) // cols if count > 0 else 0
        content_h = 2.0 * pad + rows * tile_h + max(0, rows - 1) * gap
        has_sb = content_h > view_h + 0.5
        avail_w = max(1.0, raw_w - (sb_w if has_sb else 0.0))
        if has_sb:
            cols = max(1, int((avail_w + gap) // (iw + gap)))
            rows = (count + cols - 1) // cols if count > 0 else 0
            content_h = 2.0 * pad + rows * tile_h + max(0, rows - 1) * gap
        tile_w = min(iw, avail_w)

    return {
        'pad': pad,
        'gap': gap,
        'iw': iw,
        'ih': ih,
        'lbl_h': lbl_h,
        'tile_w': tile_w,
        'tile_h': tile_h,
        'cols': cols,
        'rows': rows,
        'content_h': content_h,
        'has_sb': has_sb,
        'view_rect': (
            x + 1.0,
            y + 1.0,
            max(1.0, w - 2.0 - (sb_w if has_sb else 0.0)),
            view_h,
        ),
        'inner_rect': (x + 1.0, y + 1.0, max(1.0, w - 2.0), view_h),
        'stride_x': tile_w + gap,
        'stride_y': tile_h + gap,
    }


def _grid_tile_rect(
    rect: Rect,
    m: dict[str, Any],
    idx: int,
    scroll_y: float,
) -> Rect:
    """Compute Top-Left screen rect for item index idx."""
    cols = m['cols']
    row = idx // cols
    col = idx % cols
    tx = rect[0] + m['pad'] + col * m['stride_x']
    ty = rect[1] + m['pad'] + row * m['stride_y'] - scroll_y
    return (tx, ty, m['tile_w'], m['tile_h'])


def _grid_ensure_visible(
    rect: Rect,
    m: dict[str, Any],
    idx: int,
    scroll_state: list[float],
) -> None:
    """Scroll vertically so item idx lies inside the visible viewport."""
    row = idx // m['cols']
    top = m['pad'] + row * m['stride_y']
    bot = top + m['tile_h'] + m['pad']
    view_h = m['view_rect'][3]
    if top < scroll_state[1]:
        scroll_state[1] = max(0.0, top - m['pad'])
    elif bot > scroll_state[1] + view_h:
        max_scroll = max(0.0, m['content_h'] - view_h)
        scroll_state[1] = min(max_scroll, bot - view_h)


def interact_grid_view(
    ui: Any,
    widget_id: Any,
    rect: Rect | None,
    items: list[Any] | tuple[Any, ...],
    data: Any,
    active_index_key: str,
    item_size: float | tuple[float, float] = (140.0, 100.0),
    spacing: float = 6.0,
    mode: str = 'grid',
    show_label: str = 'below',
    on_activate: Callable[[int, Any], None] | None = None,
) -> bool:
    """Handle clicks, double-click activation, and arrow nav in grid_view."""
    if rect is None:
        return False
    count = len(items)
    theme = ui.theme
    m = _grid_metrics(rect, count, item_size, spacing, mode, show_label, theme)
    scroll_state = ui.get_scroll(widget_id)
    scroll_y = scroll_state[1]
    raw_cur = prop.get_prop(data, active_index_key)
    cur_idx: int | None = None if raw_cur is None else int(raw_cur)
    changed = False

    if ui.hit_test(m['view_rect'], widget_id) and ui.mouse_pressed:
        hit_idx: int | None = None
        if count > 0:
            first_row = max(
                0, int((scroll_y - m['pad']) // max(1.0, m['stride_y'])),
            )
            last_row = min(
                m['rows'] - 1,
                int((scroll_y + m['view_rect'][3]) // max(1.0, m['stride_y']))
                + 1,
            )
            start_i = first_row * m['cols']
            end_i = min(count, (last_row + 1) * m['cols'])
            for idx in range(start_i, end_i):
                t_rect = _grid_tile_rect(rect, m, idx, scroll_y)
                if ui.point_in_rect(t_rect):
                    hit_idx = idx
                    break

        if hit_idx is not None:
            ui.focus_widget(widget_id)
            if ui.ctrl_down and hit_idx == cur_idx:
                prop.set_prop(data, active_index_key, None)
                ui.mark_modified(widget_id)
                cur_idx = None
                changed = True
            elif hit_idx != cur_idx:
                prop.set_prop(data, active_index_key, hit_idx)
                ui.mark_modified(widget_id)
                cur_idx = hit_idx
                changed = True
            if ui.double_clicked and on_activate is not None:
                on_activate(hit_idx, items[hit_idx])
        else:
            if ui.focused_id == widget_id:
                ui.focused_id = None
            if cur_idx is not None:
                prop.set_prop(data, active_index_key, None)
                ui.mark_modified(widget_id)
                cur_idx = None
                changed = True

    if (
        ui.focused_id == widget_id
        and ui.focused_editor is None
        and ui.open_menu is None
        and count > 0
    ):
        cols = m['cols']
        base = 0 if cur_idx is None else max(0, min(count - 1, cur_idx))
        nxt: int | None = None
        if ui.consume_key(graphics.KEY_LEFT):
            nxt = max(0, base - 1) if cur_idx is not None else 0
        elif ui.consume_key(graphics.KEY_RIGHT):
            nxt = min(count - 1, base + 1) if cur_idx is not None else 0
        elif ui.consume_key(graphics.KEY_UP):
            nxt = max(0, base - cols) if cur_idx is not None else 0
        elif ui.consume_key(graphics.KEY_DOWN):
            nxt = min(count - 1, base + cols) if cur_idx is not None else 0
        elif ui.consume_key(graphics.KEY_HOME):
            nxt = 0
        elif ui.consume_key(graphics.KEY_END):
            nxt = count - 1
        elif (
            ui.consume_key(graphics.KEY_RETURN)
            or ui.consume_key(graphics.KEY_ENTER)
        ):
            if cur_idx is not None and 0 <= cur_idx < count:
                if on_activate is not None:
                    on_activate(cur_idx, items[cur_idx])

        if nxt is not None and nxt != cur_idx:
            prop.set_prop(data, active_index_key, nxt)
            _grid_ensure_visible(rect, m, nxt, scroll_state)
            ui.mark_modified(widget_id)
            changed = True

    return changed


def _render_grid_preview(
    ui: Any,
    widget_id: Any,
    idx: int,
    box_rect: Rect,
    has_img: bool,
    img_src: Any,
    color: Any,
    fit: str,
    clip_group: Any,
    radii: Radii,
) -> None:
    """Render an image thumbnail, color swatch, or loading placeholder."""
    theme = ui.theme
    bx, by, bw, bh = box_rect
    if has_img:
        img = ui.cache.resolve_image(img_src)
        if img is None:
            ui.cache.label(
                (widget_id, 'g_load', idx),
                '...' if img_src is None else 'no image',
                bx + bw * 0.5,
                ui.win_height - by - bh * 0.5,
                theme['text_muted'],
                theme['font_name'],
                max(7.5, float(theme['font_size']) - 1.5),
                'center',
                'center',
                2,
                parent=clip_group,
            )
            return
        img_w, img_h = _image_dimensions(img)
        if fit == 'stretch':
            dw, dh = bw, bh
        elif fit == 'cover':
            scale = max(bw / img_w, bh / img_h)
            dw, dh = img_w * scale, img_h * scale
        else:
            scale = min(bw / img_w, bh / img_h)
            dw, dh = img_w * scale, img_h * scale
        dx = bx + (bw - dw) * 0.5
        dy = by + (bh - dh) * 0.5
        spr_parent = clip_group
        if fit == 'cover':
            sc_px = graphics.to_gl_scissor(
                box_rect, ui.win_height, ui.pixel_ratio,
            )
            spr_parent = ui.cache.get_scissor(
                (widget_id, 'gt_clip', idx),
                sc_px,
                order=2,
                parent=clip_group,
            )
        ui.cache.sprite(
            (widget_id, 'g_img', idx),
            img,
            graphics.to_gl_rect((dx, dy, dw, dh), ui.win_height),
            2 if spr_parent is clip_group else 0,
            parent=spr_parent,
        )
    elif color is not None:
        ui.cache.bordered_rect(
            (widget_id, 'g_col', idx),
            graphics.to_gl_rect(box_rect, ui.win_height),
            color,
            theme['border'],
            theme['border_width'],
            2,
            parent=clip_group,
            radii=radii,
        )


def render_grid_view(
    ui: Any,
    widget_id: Any,
    rect: Rect,
    items: list[Any] | tuple[Any, ...],
    data: Any,
    active_index_key: str,
    item_size: float | tuple[float, float] = (140.0, 100.0),
    spacing: float = 6.0,
    mode: str = 'grid',
    fit: str = 'contain',
    show_label: str = 'below',
    image_key: str = 'image',
    color_key: str = 'color',
    label_key: str = 'label',
    subtitle_key: str = 'subtitle',
    radii: Radii | None = None,
) -> None:
    """Render a virtualized selectable grid or list of tiles."""
    theme = ui.theme
    r = float(theme['corner_radius'])
    rad = (r, r, r, r) if radii is None else radii
    focused = ui.focused_id == widget_id
    count = len(items)
    m = _grid_metrics(rect, count, item_size, spacing, mode, show_label, theme)

    ui.cache.bordered_rect(
        (widget_id, 'gv_bg'),
        graphics.to_gl_rect(rect, ui.win_height),
        theme['frame_bg'],
        theme['focus_border'] if focused else theme['border'],
        theme['border_width'],
        ui.layer(graphics.LAYER_WIDGET),
        parent=ui.current_clip,
        radii=rad,
    )

    scroll_state = ui.get_scroll(widget_id)
    handle_scrollbar_v(
        ui, widget_id, m['inner_rect'], m['content_h'], scroll_state,
    )
    scroll_y = scroll_state[1]
    if count == 0:
        return

    view_rect = m['view_rect']
    scissor_px = graphics.to_gl_scissor(
        view_rect, ui.win_height, ui.pixel_ratio,
    )
    clip_group = ui.cache.get_scissor(
        (widget_id, 'gv_clip'),
        scissor_px,
        order=ui.layer(graphics.LAYER_WIDGET_FG),
        parent=ui.current_clip,
    )

    raw_cur = prop.get_prop(data, active_index_key)
    cur_idx: int | None = None if raw_cur is None else int(raw_cur)
    in_view = ui.hit_test(view_rect, widget_id)
    tile_r = max(0.0, r)
    tile_rad = (tile_r, tile_r, tile_r, tile_r)
    inner_r = max(0.0, tile_r - 1.0)
    inner_rad = (inner_r, inner_r, inner_r, inner_r)
    pill_r = min(tile_r, 2.5)
    font_sz = float(theme['font_size'])
    sub_sz = max(7.5, font_sz - 1.5)
    is_list = mode == 'list'

    first_row = max(0, int((scroll_y - m['pad']) // max(1.0, m['stride_y'])))
    last_row = min(
        m['rows'] - 1,
        int((scroll_y + view_rect[3]) // max(1.0, m['stride_y'])) + 1,
    )
    start_i = first_row * m['cols']
    end_i = min(count, (last_row + 1) * m['cols'])

    for idx in range(start_i, end_i):
        t_rect = _grid_tile_rect(rect, m, idx, scroll_y)
        tx, ty, tw, th = t_rect
        selected = idx == cur_idx
        hovered = in_view and ui.point_in_rect(t_rect)
        has_img, img_src, col, lbl, sub = _grid_extract_item(
            items[idx], image_key, color_key, label_key, subtitle_key,
        )
        has_visual = has_img or col is not None

        if is_list:
            row_bg = (
                theme['accent']
                if selected
                else (
                    theme['widget_hot']
                    if hovered
                    else (
                        theme['list_row_alt']
                        if idx % 2 == 1
                        else theme['box_bg']
                    )
                )
            )
            ui.cache.bordered_rect(
                (widget_id, 'g_tile', idx),
                graphics.to_gl_rect(t_rect, ui.win_height),
                row_bg,
                theme['focus_border'] if selected else theme['border'],
                theme['border_width'],
                1,
                parent=clip_group,
                radii=tile_rad,
            )
            text_x = tx + 8.0
            if has_visual:
                thumb_h = max(12.0, th - 8.0)
                aspect = m['iw'] / max(1.0, m['ih'])
                thumb_w = min(tw * 0.35, max(16.0, thumb_h * aspect))
                thumb_rect = (tx + 4.0, ty + 4.0, thumb_w, thumb_h)
                if has_img:
                    ui.cache.rect(
                        (widget_id, 'g_pbg', idx),
                        graphics.to_gl_rect(thumb_rect, ui.win_height),
                        theme['input_bg'],
                        1,
                        parent=clip_group,
                        radii=inner_rad,
                    )
                _render_grid_preview(
                    ui, widget_id, idx, thumb_rect, has_img, img_src, col,
                    fit, clip_group, inner_rad,
                )
                text_x = tx + thumb_w + 12.0

            avail_tw = max(12.0, tx + tw - text_x - 8.0)
            fg = theme['text_on_accent'] if selected else theme['text']
            sub_fg = (
                theme['text_on_accent'] if selected else theme['text_muted']
            )
            if sub and th >= 36.0:
                ui.cache.label(
                    (widget_id, 'g_lbl', idx),
                    _fit_label(lbl, avail_tw, font_sz),
                    text_x,
                    ui.win_height - (ty + th * 0.36),
                    fg,
                    theme['font_name'],
                    font_sz,
                    'left',
                    'center',
                    4,
                    parent=clip_group,
                )
                ui.cache.label(
                    (widget_id, 'g_sub', idx),
                    _fit_label(sub, avail_tw, sub_sz),
                    text_x,
                    ui.win_height - (ty + th * 0.68),
                    sub_fg,
                    theme['font_name'],
                    sub_sz,
                    'left',
                    'center',
                    4,
                    parent=clip_group,
                )
            elif lbl:
                ui.cache.label(
                    (widget_id, 'g_lbl', idx),
                    _fit_label(lbl, avail_tw, font_sz),
                    text_x,
                    ui.win_height - (ty + th * 0.5),
                    fg,
                    theme['font_name'],
                    font_sz,
                    'left',
                    'center',
                    4,
                    parent=clip_group,
                )
            continue

        # --- Grid tile mode ---
        preview_h = max(12.0, th - m['lbl_h'])
        preview_rect = (tx, ty, tw, preview_h)
        card_bg = (
            theme['input_bg']
            if has_img
            else (
                theme['accent']
                if (selected and not has_visual)
                else (theme['widget_hot'] if hovered else theme['box_bg'])
            )
        )
        card_bd = (
            theme['focus_border']
            if selected
            else (theme['separator'] if hovered else theme['border'])
        )
        bd_w = 1.5 if selected else theme['border_width']
        ui.cache.bordered_rect(
            (widget_id, 'g_tile', idx),
            graphics.to_gl_rect(preview_rect, ui.win_height),
            card_bg,
            card_bd,
            bd_w,
            1,
            parent=clip_group,
            radii=tile_rad,
        )

        if has_visual:
            inset = 2.0
            inner_box = (
                tx + inset,
                ty + inset,
                max(2.0, tw - 2.0 * inset),
                max(2.0, preview_h - 2.0 * inset),
            )
            _render_grid_preview(
                ui, widget_id, idx, inner_box, has_img, img_src, col,
                fit, clip_group, inner_rad,
            )
            if show_label == 'below' and lbl:
                lbl_rect = (tx, ty + preview_h + 2.0, tw, m['lbl_h'] - 2.0)
                if selected:
                    ui.cache.rect(
                        (widget_id, 'g_lbg', idx),
                        graphics.to_gl_rect(lbl_rect, ui.win_height),
                        theme['accent'],
                        3,
                        parent=clip_group,
                        radii=(pill_r, pill_r, pill_r, pill_r),
                    )
                ui.cache.label(
                    (widget_id, 'g_lbl', idx),
                    _fit_label(lbl, tw - 6.0, sub_sz),
                    tx + tw * 0.5,
                    ui.win_height - (lbl_rect[1] + lbl_rect[3] * 0.5),
                    theme['text_on_accent'] if selected else theme['text'],
                    theme['font_name'],
                    sub_sz,
                    'center',
                    'center',
                    4,
                    parent=clip_group,
                )
            elif lbl and (
                show_label == 'always'
                or (show_label == 'hover' and (hovered or selected))
            ):
                pill_h = min(18.0, preview_h * 0.45)
                pill_rect = (
                    tx + 2.0, ty + preview_h - pill_h - 2.0,
                    max(4.0, tw - 4.0), pill_h,
                )
                ui.cache.rect(
                    (widget_id, 'g_lbg', idx),
                    graphics.to_gl_rect(pill_rect, ui.win_height),
                    (0.06, 0.06, 0.06, 0.78),
                    3,
                    parent=clip_group,
                    radii=(0.0, 0.0, pill_r, pill_r),
                )
                ui.cache.label(
                    (widget_id, 'g_lbl', idx),
                    _fit_label(lbl, tw - 10.0, sub_sz),
                    tx + tw * 0.5,
                    ui.win_height - (pill_rect[1] + pill_h * 0.5),
                    theme['text_active'],
                    theme['font_name'],
                    sub_sz,
                    'center',
                    'center',
                    4,
                    parent=clip_group,
                )
        else:
            # Text / card tile (no image and no color)
            fg = theme['text_on_accent'] if selected else theme['text']
            sub_fg = (
                theme['text_on_accent'] if selected else theme['text_muted']
            )
            if sub and preview_h >= 40.0:
                ui.cache.label(
                    (widget_id, 'g_lbl', idx),
                    _fit_label(lbl, tw - 10.0, font_sz),
                    tx + tw * 0.5,
                    ui.win_height - (ty + preview_h * 0.40),
                    fg,
                    theme['font_name'],
                    font_sz,
                    'center',
                    'center',
                    4,
                    parent=clip_group,
                )
                ui.cache.label(
                    (widget_id, 'g_sub', idx),
                    _fit_label(sub, tw - 10.0, sub_sz),
                    tx + tw * 0.5,
                    ui.win_height - (ty + preview_h * 0.66),
                    sub_fg,
                    theme['font_name'],
                    sub_sz,
                    'center',
                    'center',
                    4,
                    parent=clip_group,
                )
            elif lbl:
                ui.cache.label(
                    (widget_id, 'g_lbl', idx),
                    _fit_label(lbl, tw - 10.0, font_sz),
                    tx + tw * 0.5,
                    ui.win_height - (ty + preview_h * 0.5),
                    fg,
                    theme['font_name'],
                    font_sz,
                    'center',
                    'center',
                    4,
                    parent=clip_group,
                )


def render_image_widget(
    ui: Any,
    widget_id: Any,
    rect: Rect,
    source: Any,
    fit: str = 'contain',
    border: bool = True,
    opacity: int = 255,
    radii: Radii | None = None,
) -> None:
    """Render a cached Pyglet image/texture inside a clipped layout box."""
    theme = ui.theme
    r = float(theme['corner_radius'])
    rad = (r, r, r, r) if radii is None else radii
    x, y, w, h = rect

    if border:
        ui.cache.bordered_rect(
            (widget_id, 'img_bg'),
            graphics.to_gl_rect(rect, ui.win_height),
            theme['input_bg'],
            theme['border'],
            theme['border_width'],
            ui.layer(graphics.LAYER_WIDGET),
            parent=ui.current_clip,
            radii=rad,
        )

    img = ui.cache.resolve_image(source)
    if img is None:
        gl_y = ui.win_height - y - h * 0.5
        ui.cache.label(
            (widget_id, 'img_miss'),
            'No Image',
            x + w * 0.5,
            gl_y,
            theme['text_muted'],
            theme['font_name'],
            theme['font_size'],
            'center',
            'center',
            ui.layer(graphics.LAYER_CONTENT),
            parent=ui.current_clip,
        )
        return

    pad = 2.0 if border else 0.0
    vx, vy = x + pad, y + pad
    vw, vh = max(1.0, w - 2.0 * pad), max(1.0, h - 2.0 * pad)
    img_w, img_h = _image_dimensions(img)

    if fit == 'stretch':
        dw, dh = vw, vh
    elif fit == 'cover':
        scale = max(vw / img_w, vh / img_h)
        dw, dh = img_w * scale, img_h * scale
    else:
        scale = min(vw / img_w, vh / img_h)
        dw, dh = img_w * scale, img_h * scale

    dx = vx + (vw - dw) * 0.5
    dy = vy + (vh - dh) * 0.5
    scissor_px = graphics.to_gl_scissor(
        (vx, vy, vw, vh), ui.win_height, ui.pixel_ratio,
    )
    clip_group = ui.cache.get_scissor(
        (widget_id, 'img_clip'),
        scissor_px,
        order=ui.layer(graphics.LAYER_WIDGET_FG),
        parent=ui.current_clip,
    )
    ui.cache.sprite(
        (widget_id, 'img_spr'),
        img,
        graphics.to_gl_rect((dx, dy, dw, dh), ui.win_height),
        0,
        parent=clip_group,
        opacity=opacity,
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
    r = max(0.0, float(theme['corner_radius']) - 1.0)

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

    row_h = float(theme['row_height'])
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
    r = float(theme['corner_radius'])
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
                pos = (selectable.index(kb_idx) + 1) % len(selectable)
                kb_idx = selectable[pos]
            else:
                kb_idx = selectable[0]
            menu['kb_idx'] = kb_idx
            ui.request_redraw()
        elif ui.consume_key(graphics.KEY_UP):
            if kb_idx in selectable:
                pos = (selectable.index(kb_idx) - 1) % len(selectable)
                kb_idx = selectable[pos]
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
                menu_x + 6.0, cy + _SEP_HEIGHT * 0.5, max(1.0, menu_w - 12.0),
                1.0,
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
    font_size = float(theme['font_size'])
    est_w = max(40.0, len(text) * (font_size * 0.64) + 2.0 * pad_x)
    est_h = font_size + 2.0 * pad_y + 6.0

    tx = ui.mouse_x + 12.0
    ty = ui.mouse_y + 18.0
    if tx + est_w > ui.win_width - 4.0:
        tx = max(4.0, ui.win_width - est_w - 4.0)
    if ty + est_h > ui.win_height - 4.0:
        ty = max(4.0, ui.mouse_y - est_h - 8.0)

    tip_rect = (tx, ty, est_w, est_h)
    r = float(theme['corner_radius'])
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
