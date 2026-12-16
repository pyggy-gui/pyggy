"""Scrollbars and collection views: list_view, tree_view, table, grid_view."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from pyggy import common as graphics, overlays, prop

Rect = tuple[float, float, float, float]
Radii = tuple[float, float, float, float]
Color = graphics.Color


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
    sb_w = theme['scrollbar_width']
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


def _row_bg_fg(
    theme: dict[str, Any],
    selected: bool,
    hovered: bool,
    idx: int,
) -> tuple[Color | None, Color]:
    """Resolve row background and text colors for list/tree/table views."""
    if selected:
        return theme['accent'], theme['text_on_accent']
    if hovered:
        return theme['widget_hot'], theme['text']
    if idx % 2 == 1:
        return theme['list_row_alt'], theme['text']
    return None, theme['text']


# ---------------------------------------------------------------------------
# list_view
# ---------------------------------------------------------------------------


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
    row_h = theme['row_height']
    x, y, w, h = rect
    pad = 2.0
    sb_w = theme['scrollbar_width'] + 4.0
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
            if ui.point_in_rect((x + pad, iy, item_w, row_h)):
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
    r = theme['corner_radius']
    rad = (r, r, r, r) if radii is None else radii
    x, y, w, h = rect
    pad = 2.0
    row_h = theme['row_height']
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
    sb_reserve = (theme['scrollbar_width'] + 4.0) if has_sb else 0.0
    item_w = max(1.0, w - 2.0 * pad - sb_reserve)
    inner_rect = (x + pad, y + pad, max(1.0, w - 2.0 * pad), view_h)
    scroll_state = ui.get_scroll(widget_id)

    handle_scrollbar_v(ui, widget_id, inner_rect, content_h, scroll_state)
    scroll_y = scroll_state[1]

    clip_rect = (x + pad, y + pad, item_w, view_h)
    clip_group = ui.cache.get_scissor(
        (widget_id, 'lv_clip'),
        graphics.to_gl_scissor(clip_rect, ui.win_height, ui.pixel_ratio),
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
        bg, fg = _row_bg_fg(theme, selected, hovered, idx)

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
            if overlays.draw_icon(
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


# ---------------------------------------------------------------------------
# tree_view
# ---------------------------------------------------------------------------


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
    row_h = theme['row_height']
    x, y, w, h = rect
    pad = 2.0
    view_h = max(1.0, h - 2.0 * pad)
    content_h = count * row_h
    sb_w = theme['scrollbar_width'] + 4.0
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
            if ui.point_in_rect((x + pad, iy, item_w, row_h)):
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
    r = theme['corner_radius']
    rad = (r, r, r, r) if radii is None else radii
    x, y, w, h = rect
    pad = 2.0
    row_h = theme['row_height']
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
    sb_reserve = (theme['scrollbar_width'] + 4.0) if has_sb else 0.0
    item_w = max(1.0, w - 2.0 * pad - sb_reserve)
    inner_rect = (x + pad, y + pad, max(1.0, w - 2.0 * pad), view_h)
    scroll_state = ui.get_scroll(widget_id)

    handle_scrollbar_v(ui, widget_id, inner_rect, content_h, scroll_state)
    scroll_y = scroll_state[1]

    clip_rect = (x + pad, y + pad, item_w, view_h)
    clip_group = ui.cache.get_scissor(
        (widget_id, 'tv_clip'),
        graphics.to_gl_scissor(clip_rect, ui.win_height, ui.pixel_ratio),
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
        bg, fg = _row_bg_fg(theme, selected, hovered, idx)
        chev_col = (
            theme['text_on_accent'] if selected
            else (theme['text'] if hovered else theme['text_muted'])
        )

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
            ui.cache.chevron(
                (widget_id, 'tv_ch', idx),
                x + pad + indent + 10.0,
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
            if overlays.draw_icon(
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


# ---------------------------------------------------------------------------
# table
# ---------------------------------------------------------------------------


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
                str(raw_lbl) if raw_lbl is not None else (
                    prop.default_label(key) if isinstance(key, str)
                    else str(key)
                )
            )
            widget = col.get('widget')
            items_spec = col.get('items')
            if widget is None and items_spec is not None:
                widget = 'enum'
            def_align = 'center' if widget == 'button' else 'left'
            align = str(col.get('align', def_align))
            spec = {
                'key': key,
                'label': label,
                'align': align if align in ('left', 'center', 'right')
                else 'left',
                'widget': widget,
                'items': items_spec,
                'min_val': col.get('min_val'),
                'max_val': col.get('max_val'),
                'precision': int(col.get('precision', 2)),
                'text': col.get('text'),
                'on_click': col.get('on_click'),
            }
        elif isinstance(col, (tuple, list)) and len(col) >= 2:
            align = str(col[2]) if len(col) >= 3 else 'left'
            items_spec = col[3] if len(col) >= 4 else None
            spec = {
                'key': col[0],
                'label': str(col[1]),
                'align': align if align in ('left', 'center', 'right')
                else 'left',
                'widget': 'enum' if items_spec is not None else None,
                'items': items_spec,
                'min_val': None,
                'max_val': None,
                'precision': 2,
                'text': None,
                'on_click': None,
            }
        else:
            label = (
                prop.default_label(col) if isinstance(col, str) else str(col)
            )
            spec = {
                'key': col,
                'label': label,
                'align': 'left',
                'widget': None,
                'items': None,
                'min_val': None,
                'max_val': None,
                'precision': 2,
                'text': None,
                'on_click': None,
            }
        out.append(spec)
    return out


def _resolve_table_cell_items(
    items_spec: Any, row: Any,
) -> list[tuple[Any, str, Any]]:
    """Resolve per-column or per-row enum items into (val, lbl, icon)."""
    if items_spec is None:
        return []
    raw = items_spec(row) if callable(items_spec) else items_spec
    return overlays.normalize_items(raw)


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
        return (0, 0, int(value))
    if isinstance(value, (int, float)):
        return (0, 0, value)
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
    if weights:
        raw = [
            max(0.01, weights[i]) if i < len(weights) else 1.0
            for i in range(count)
        ]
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
    hdr_h = theme['panel_header_height']
    row_h = theme['row_height']
    y_hdr = y + pad
    y_body = y_hdr + hdr_h
    body_h = max(1.0, h - 2.0 * pad - hdr_h)
    content_h = row_count * row_h
    has_sb = content_h > body_h + 0.5
    sb_reserve = (theme['scrollbar_width'] + 4.0) if has_sb else 0.0
    item_w = max(1.0, w - 2.0 * pad - sb_reserve)
    return pad, hdr_h, y_hdr, y_body, body_h, item_w, content_h, has_sb


def _is_table_col_editable(editable: Any, key: Any) -> bool:
    """Return True if column key allows inline editing."""
    if isinstance(editable, bool):
        return editable
    return key in editable


def _set_table_cell(row: Any, key: Any, value: Any) -> None:
    """Write value into a dict, list, or plain Python object row."""
    if isinstance(row, dict):
        row[key] = value
    elif isinstance(row, list) and isinstance(key, int):
        if 0 <= key < len(row):
            row[key] = value
    else:
        setattr(row, str(key), value)


def _write_table_cell(row: Any, key: Any, raw: str, orig_val: Any) -> bool:
    """Parse raw using orig_val's type and write back to row."""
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
    return (bx, iy + (row_h - size) * 0.5, size, size)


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
    return round(raw, precision)


def _interact_table_keys(
    ui: Any,
    widget_id: Any,
    cols: list[dict[str, Any]],
    rows: list[Any] | tuple[Any, ...],
    data: Any,
    active_index_key: str,
    spans: list[tuple[float, float]],
    y_body: float,
    body_h: float,
    content_h: float,
    row_h: float,
    editable: Any,
) -> bool | None:
    """Handle keyboard navigation/activation when table is focused."""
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
        _rows_ensure_visible(
            new_vis, row_h, content_h, body_h, ui.get_scroll(widget_id),
        )
        orig_idx = order[new_vis]
        if orig_idx != current_idx:
            prop.set_prop(data, active_index_key, orig_idx)
            ui.mark_modified(widget_id)
            return True
        ui.request_redraw()
        return ui.was_modified(widget_id)

    if not (
        ui.consume_key(graphics.KEY_ENTER)
        or ui.consume_key(graphics.KEY_F1 + 1)
        or ui.consume_key(graphics.KEY_SPACE)
    ):
        return None

    if current_idx is None or not (0 <= current_idx < len(rows)):
        return None
    col_spec = cols[cur_col]
    c_key = col_spec['key']
    if col_spec['widget'] == 'button':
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
            iy = y_body + cur_vis * row_h - ui.get_scroll(widget_id)[1]
            _open_table_enum_menu(
                ui, widget_id, (cx, iy, cw, row_h),
                rows[current_idx], c_key, norm_items,
            )
        elif isinstance(cell_val, bool):
            _set_table_cell(rows[current_idx], c_key, not cell_val)
            ui.mark_modified(widget_id)
            return True
        else:
            ui.table_edit_pending = (widget_id, current_idx, cur_col)
            ui.request_redraw()
    return None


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
    row_h = ui.theme['row_height']

    # Active inline slider drag
    sdrag = ui.drag_state
    if sdrag is not None and sdrag.get('id') == slider_id:
        if ui.mouse_down:
            new_v = _table_slider_value(
                ui.mouse_x, sdrag['x'], sdrag['w'], sdrag['min_val'],
                sdrag['max_val'], sdrag['is_int'], sdrag['precision'],
            )
            old_v = _read_table_cell(sdrag['row'], sdrag['key'])
            ui.set_cursor('size_ew')
            if new_v != old_v:
                _set_table_cell(sdrag['row'], sdrag['key'], new_v)
                ui.mark_modified(widget_id)
                return True
            return ui.was_modified(widget_id)
        ui.drag_state = None

    if (
        ui.focused_id == widget_id
        and ui.focused_editor is None
        and ui.open_menu is None
        and rows
    ):
        kb_res = _interact_table_keys(
            ui, widget_id, cols, rows, data, active_index_key,
            spans, y_body, body_h, content_h, row_h, editable,
        )
        if kb_res is not None:
            return kb_res

    # Active column divider drag
    drag = ui.split_drag
    if drag is not None and drag['id'] == split_id:
        if ui.mouse_down:
            idx = drag['index']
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

    # Row click selection & inline cell interactions
    body_rect = (x + pad, y_body, item_w, body_h)
    if (
        not rows
        or not ui.hit_test(body_rect, widget_id)
        or not ui.mouse_pressed
    ):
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

    if ui.ctrl_down or clicked_col is None:
        return changed or ui.was_modified(widget_id)

    col_spec = cols[clicked_col]
    c_key = col_spec['key']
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
                sx, sw = cx + 3.0, max(1.0, cw - 6.0)
                min_v = (
                    0.0 if col_spec['min_val'] is None else col_spec['min_val']
                )
                max_v = (
                    1.0 if col_spec['max_val'] is None else col_spec['max_val']
                )
                is_int = (
                    isinstance(cell_val, int)
                    and not isinstance(cell_val, bool)
                )
                prec = col_spec['precision']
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
                    ui, widget_id, (cx, iy, cw, row_h),
                    rows[orig_idx], c_key, norm_items,
                )
        elif isinstance(cell_val, bool):
            cbx, cby, cbs, _ = _table_checkbox_rect(
                cx, iy, cw, row_h, col_spec['align'],
                ui.theme['text_padding'],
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


def _render_table_header(
    ui: Any,
    widget_id: Any,
    cols: list[dict[str, Any]],
    spans: list[tuple[float, float]],
    hdr_rect: Rect,
    y_body: float,
    item_r: float,
    sort_col: int | None,
    sort_desc: bool,
    resizable: bool,
    sortable: bool,
) -> None:
    """Render the table header bar, sort indicators, and column dividers."""
    theme = ui.theme
    hx, y_hdr, hdr_w, hdr_h = hdr_rect
    t_pad = theme['text_padding']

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
        graphics.to_gl_rect((hx, y_body - 1.0, hdr_w, 1.0), ui.win_height),
        theme['border'],
        ui.layer(graphics.LAYER_WIDGET_FG) + 2,
        parent=ui.current_clip,
    )

    split_id = (widget_id, 't_cols')
    drag = ui.split_drag
    drag_idx = (
        drag['index'] if drag is not None and drag['id'] == split_id else -1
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
            cx + 2.0, y_hdr, max(1.0, cw - 4.0 - chevron_pad), hdr_h,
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
            col_spec['label'],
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
                theme['accent'] if div_active else (
                    theme['scrollbar_thumb_hot'] if div_hot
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
            )


def _render_table_edit_cell(
    ui: Any,
    widget_id: Any,
    row_obj: Any,
    key: Any,
    val: Any,
    orig_idx: int,
    col_idx: int,
    cell_rect: Rect,
    item_r: float,
    just_started: bool,
    in_body: bool,
    body_clip: Any,
) -> None:
    """Render an inline text input editor inside an active table cell."""
    theme = ui.theme
    t_pad = theme['text_padding']
    cx, iy, cw, row_h = cell_rect
    edit_rect = (
        cx + 1.0, iy + 1.0, max(8.0, cw - 2.0), max(14.0, row_h - 2.0),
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

    def _commit(raw: str) -> None:
        if _write_table_cell(row_obj, key, raw, val):
            ui.mark_modified(widget_id)

    if just_started:
        bundle['doc'].text = '' if val is None else str(val)
        ui.focus_text_editor(
            cell_id, bundle, edit_rect, on_change=None, on_commit=_commit,
            multiline=False, select_all=True,
        )
    else:
        ui.register_focused_editor(
            cell_id, bundle, edit_rect, on_change=None, on_commit=_commit,
            multiline=False,
        )
        bundle['caret'].visible = True
    if in_body and ui.point_in_rect(edit_rect):
        ui.set_cursor('text')


def _render_table_button_cell(
    ui: Any,
    widget_id: Any,
    col_spec: dict[str, Any],
    row_obj: Any,
    col_idx: int,
    vis_idx: int,
    cell_rect: Rect,
    in_body: bool,
    cclip: Any,
) -> None:
    """Render an inline push button inside a table cell."""
    theme = ui.theme
    cx, iy, cw, row_h = cell_rect
    btn_rect = (cx + 3.0, iy + 2.0, max(4.0, cw - 6.0), max(10.0, row_h - 4.0))
    btn_r = min(3.0, theme['corner_radius'])
    btn_hot = in_body and not ui.disabled and ui.point_in_rect(btn_rect)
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
        btn_lbl = str(t_spec(row_obj))
    elif t_spec is not None:
        btn_lbl = str(t_spec)
    else:
        btn_lbl = str(col_spec['label'])
    ui.cache.label(
        (widget_id, 'tb_blbl', col_idx, vis_idx),
        btn_lbl,
        btn_rect[0] + btn_rect[2] * 0.5,
        ui.win_height - iy - row_h * 0.5,
        theme['text'],
        theme['font_name'],
        theme['font_size'],
        'center',
        'center',
        2,
        parent=cclip,
    )


def _render_table_slider_cell(
    ui: Any,
    widget_id: Any,
    col_spec: dict[str, Any],
    val: Any,
    col_idx: int,
    vis_idx: int,
    cell_rect: Rect,
    editable: Any,
    in_body: bool,
    cclip: Any,
) -> None:
    """Render a draggable horizontal slider inside a table cell."""
    theme = ui.theme
    cx, iy, cw, row_h = cell_rect
    sl_rect = (cx + 3.0, iy + 2.0, max(4.0, cw - 6.0), max(10.0, row_h - 4.0))
    sl_r = min(3.0, theme['corner_radius'])
    min_v = 0.0 if col_spec['min_val'] is None else col_spec['min_val']
    max_v = 1.0 if col_spec['max_val'] is None else col_spec['max_val']
    num = float(val) if isinstance(val, (int, float)) else min_v
    frac = max(0.0, min(1.0, (num - min_v) / max(1e-6, max_v - min_v)))
    sl_hot = (
        in_body
        and not ui.disabled
        and _is_table_col_editable(editable, col_spec['key'])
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
        fr = max(0.0, sl_r - 1.0)
        fill_rect = (
            sl_rect[0] + 1.0, sl_rect[1] + 1.0, fill_w,
            max(1.0, sl_rect[3] - 2.0),
        )
        ui.cache.rect(
            (widget_id, 'tb_slf', col_idx, vis_idx),
            graphics.to_gl_rect(fill_rect, ui.win_height),
            theme['slider_fill'],
            2,
            parent=cclip,
            radii=(fr, fr if frac > 0.98 else 0.0,
                   fr if frac > 0.98 else 0.0, fr),
        )
    is_int = isinstance(val, int) and not isinstance(val, bool)
    sl_txt = prop.format_number(num, is_int, col_spec['precision'])
    ui.cache.label(
        (widget_id, 'tb_sll', col_idx, vis_idx),
        sl_txt,
        sl_rect[0] + sl_rect[2] * 0.5,
        ui.win_height - iy - row_h * 0.5,
        theme['text_active'],
        theme['font_name'],
        theme['font_size'],
        'center',
        'center',
        3,
        parent=cclip,
    )


def _render_table_bool_cell(
    ui: Any,
    widget_id: Any,
    key: Any,
    align: str,
    val: bool,
    col_idx: int,
    vis_idx: int,
    cell_rect: Rect,
    row_sel: bool,
    editable: Any,
    in_body: bool,
    cclip: Any,
) -> None:
    """Render an inline checkbox for a boolean table cell."""
    theme = ui.theme
    cx, iy, cw, row_h = cell_rect
    cb_rect = _table_checkbox_rect(
        cx, iy, cw, row_h, align, theme['text_padding'],
    )
    cb_r = min(3.0, theme['corner_radius'])
    cb_hot = (
        in_body
        and not ui.disabled
        and _is_table_col_editable(editable, key)
        and ui.point_in_rect(cb_rect)
    )
    if row_sel:
        cb_bg = theme['widget_bg'] if val else theme['input_bg']
    else:
        cb_bg = (
            theme['accent'] if val else (
                theme['input_hot'] if cb_hot else theme['input_bg']
            )
        )
    ui.cache.bordered_rect(
        (widget_id, 'tb_cb', col_idx, vis_idx),
        graphics.to_gl_rect(cb_rect, ui.win_height),
        cb_bg,
        theme['border'],
        theme['border_width'],
        1,
        parent=cclip,
        radii=(cb_r, cb_r, cb_r, cb_r),
    )
    if val:
        ui.cache.chevron(
            (widget_id, 'tb_cbm', col_idx, vis_idx),
            cb_rect[0] + cb_rect[2] * 0.5,
            ui.win_height - (cb_rect[1] + cb_rect[3] * 0.5),
            cb_rect[2] * 0.58,
            'check',
            theme['text_on_accent'],
            2,
            thickness=1.05,
            parent=cclip,
        )


def _render_table_text_cell(
    ui: Any,
    widget_id: Any,
    col_spec: dict[str, Any],
    row_obj: Any,
    val: Any,
    col_idx: int,
    vis_idx: int,
    cell_rect: Rect,
    tx: float,
    fg: Color,
    row_sel: bool,
    editable: Any,
    cclip: Any,
) -> None:
    """Render a plain text, numeric, or enum dropdown table cell."""
    theme = ui.theme
    cx, iy, cw, row_h = cell_rect
    align = col_spec['align']
    t_pad = theme['text_padding']
    norm_items = _resolve_table_cell_items(col_spec['items'], row_obj)
    cell_icon: Any = None
    text_val = '' if val is None else str(val)
    if norm_items:
        for it_val, it_lbl, it_ico in norm_items:
            if it_val == val:
                text_val = it_lbl
                cell_icon = it_ico
                break

    has_dd = bool(norm_items) and _is_table_col_editable(
        editable, col_spec['key'],
    )
    gl_y = ui.win_height - iy - row_h * 0.5
    lbl_x = tx - 14.0 if (has_dd and align == 'right') else tx
    if cell_icon is not None and align == 'left':
        ico_sz = max(10.0, row_h - 8.0)
        ico_rect = (cx + t_pad, iy + (row_h - ico_sz) * 0.5, ico_sz, ico_sz)
        if overlays.draw_icon(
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
        ui.cache.chevron(
            (widget_id, 'tb_dd', col_idx, vis_idx),
            cx + cw - 9.0,
            gl_y,
            5.0,
            'down',
            theme['text_on_accent'] if row_sel else theme['text_muted'],
            2,
            parent=cclip,
        )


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
        ui.register_focusable(widget_id, lambda: ui.focus_widget(widget_id))

    theme = ui.theme
    r = theme['corner_radius']
    rad = (r, r, r, r) if radii is None else radii
    x, _, w, _ = rect
    row_h = theme['row_height']
    t_pad = theme['text_padding']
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
    hdr_w = max(1.0, w - 2.0 * pad)
    item_r = max(0.0, r - 1.5)
    _render_table_header(
        ui, widget_id, cols, spans, (x + pad, y_hdr, hdr_w, hdr_h),
        y_body, item_r, sort_col, sort_desc, resizable, sortable,
    )

    scroll_state = ui.get_scroll(widget_id)
    handle_scrollbar_v(
        ui, widget_id, (x + pad, y_body, hdr_w, body_h),
        content_h, scroll_state,
    )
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
        bg, fg = _row_bg_fg(theme, selected, hovered, vis_idx)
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

    for col_idx, col_spec in enumerate(cols):
        key = col_spec['key']
        align = col_spec['align']
        c_widget = col_spec['widget']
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
            )
        cclip = ui.cache.get_scissor(
            (widget_id, 'tb_cclip', col_idx),
            graphics.to_gl_scissor(
                (cx + 2.0, y_body, max(1.0, cw - 4.0), body_h),
                ui.win_height,
                ui.pixel_ratio,
            ),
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
            row_obj = rows[orig_idx]
            val = _read_table_cell(row_obj, key)
            cell_rect = (cx, iy, cw, row_h)

            if orig_idx == edit_orig and col_idx == edit_col:
                _render_table_edit_cell(
                    ui, widget_id, row_obj, key, val, orig_idx, col_idx,
                    cell_rect, item_r, just_started, in_body, body_clip,
                )
                continue

            if (
                show_active_cell
                and orig_idx == current_idx
                and col_idx == active_col
            ):
                cell_hl = (
                    cx + 1.0, iy + 1.0, max(4.0, cw - 2.0),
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

            row_sel = current_idx is not None and orig_idx == current_idx
            if c_widget == 'button':
                _render_table_button_cell(
                    ui, widget_id, col_spec, row_obj, col_idx, vis_idx,
                    cell_rect, in_body, cclip,
                )
            elif c_widget == 'slider':
                _render_table_slider_cell(
                    ui, widget_id, col_spec, val, col_idx, vis_idx,
                    cell_rect, editable, in_body, cclip,
                )
            elif isinstance(val, bool):
                _render_table_bool_cell(
                    ui, widget_id, key, align, val, col_idx, vis_idx,
                    cell_rect, row_sel, editable, in_body, cclip,
                )
            else:
                _render_table_text_cell(
                    ui, widget_id, col_spec, row_obj, val, col_idx, vis_idx,
                    cell_rect, tx, fg, row_sel, editable, cclip,
                )


# ---------------------------------------------------------------------------
# grid_view
# ---------------------------------------------------------------------------


def _fit_label(ui: Any, text: str, max_w: float, font_size: float) -> str:
    """Truncate text with ellipsis so it stays within max_w pixels."""
    if not text or ui.text_width(text, font_size) <= max_w:
        return text
    for end in range(len(text) - 1, 0, -1):
        if ui.text_width(text[:end] + '..', font_size) <= max_w:
            return text[:end] + '..'
    return text[:1]


def _grid_extract_item(
    item: Any,
    image_key: str,
    color_key: str,
    label_key: str,
    subtitle_key: str,
    image_exts: frozenset[str],
) -> tuple[bool, Any, Any, str, str]:
    """Return (has_img, img_src, color, label, subtitle) for a grid item."""
    if isinstance(item, (str, Path)):
        p = Path(item)
        if p.suffix.lower() in image_exts:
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
            has_img, img_src, col,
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
        has_img, img_src, col,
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
    gap = max(0.0, spacing)
    sb_w = theme['scrollbar_width'] + 4.0
    if isinstance(item_size, (int, float)):
        iw = ih = max(24.0, item_size)
    else:
        iw = max(24.0, item_size[0])
        ih = max(24.0, item_size[1])

    view_h = max(1.0, h - 2.0)
    if mode == 'list':
        lbl_h = 0.0
        tile_h = max(theme['row_height'] + 4.0, min(ih, 96.0))
        cols = 1
        rows = count
        content_h = 2.0 * pad + rows * tile_h + max(0, rows - 1) * gap
        has_sb = content_h > view_h + 0.5
        tile_w = max(1.0, w - 2.0 * pad - (sb_w if has_sb else 0.0))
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
            x + 1.0, y + 1.0,
            max(1.0, w - 2.0 - (sb_w if has_sb else 0.0)), view_h,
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
    m = _grid_metrics(
        rect, count, item_size, spacing, mode, show_label, ui.theme,
    )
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
            for idx in range(
                first_row * m['cols'], min(count, (last_row + 1) * m['cols']),
            ):
                if ui.point_in_rect(_grid_tile_rect(rect, m, idx, scroll_y)):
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
            _grid_ensure_visible(m, nxt, scroll_state)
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
                max(7.5, theme['font_size'] - 1.5),
                'center',
                'center',
                2,
                parent=clip_group,
            )
            return
        img_w, img_h = overlays.image_dimensions(img)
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
            spr_parent = ui.cache.get_scissor(
                (widget_id, 'gt_clip', idx),
                graphics.to_gl_scissor(
                    box_rect, ui.win_height, ui.pixel_ratio,
                ),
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


def _render_grid_list_row(
    ui: Any,
    widget_id: Any,
    idx: int,
    t_rect: Rect,
    m: dict[str, Any],
    parsed: tuple[bool, Any, Any, str, str],
    selected: bool,
    hovered: bool,
    fit: str,
    tile_rad: Radii,
    inner_rad: Radii,
    clip_group: Any,
) -> None:
    """Render one horizontal row when grid_view is in list mode."""
    theme = ui.theme
    tx, ty, tw, th = t_rect
    has_img, img_src, col, lbl, sub = parsed
    has_visual = has_img or col is not None
    font_sz = theme['font_size']
    sub_sz = max(7.5, font_sz - 1.5)

    row_bg = (
        theme['accent'] if selected else (
            theme['widget_hot'] if hovered else (
                theme['list_row_alt'] if idx % 2 == 1 else theme['box_bg']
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
    sub_fg = theme['text_on_accent'] if selected else theme['text_muted']
    if sub and th >= 36.0:
        ui.cache.label(
            (widget_id, 'g_lbl', idx),
            _fit_label(ui, lbl, avail_tw, font_sz),
            text_x, ui.win_height - (ty + th * 0.36), fg,
            theme['font_name'], font_sz, 'left', 'center', 4,
            parent=clip_group,
        )
        ui.cache.label(
            (widget_id, 'g_sub', idx),
            _fit_label(ui, sub, avail_tw, sub_sz),
            text_x, ui.win_height - (ty + th * 0.68), sub_fg,
            theme['font_name'], sub_sz, 'left', 'center', 4,
            parent=clip_group,
        )
    elif lbl:
        ui.cache.label(
            (widget_id, 'g_lbl', idx),
            _fit_label(ui, lbl, avail_tw, font_sz),
            text_x, ui.win_height - (ty + th * 0.5), fg,
            theme['font_name'], font_sz, 'left', 'center', 4,
            parent=clip_group,
        )


def _render_grid_tile(
    ui: Any,
    widget_id: Any,
    idx: int,
    t_rect: Rect,
    m: dict[str, Any],
    parsed: tuple[bool, Any, Any, str, str],
    selected: bool,
    hovered: bool,
    fit: str,
    show_label: str,
    tile_rad: Radii,
    inner_rad: Radii,
    pill_r: float,
    clip_group: Any,
) -> None:
    """Render one card tile when grid_view is in grid mode."""
    theme = ui.theme
    tx, ty, tw, th = t_rect
    has_img, img_src, col, lbl, sub = parsed
    has_visual = has_img or col is not None
    font_sz = theme['font_size']
    sub_sz = max(7.5, font_sz - 1.5)

    preview_h = max(12.0, th - m['lbl_h'])
    preview_rect = (tx, ty, tw, preview_h)
    card_bg = (
        theme['input_bg'] if has_img else (
            theme['accent'] if (selected and not has_visual) else (
                theme['widget_hot'] if hovered else theme['box_bg']
            )
        )
    )
    card_bd = (
        theme['focus_border'] if selected else (
            theme['separator'] if hovered else theme['border']
        )
    )
    ui.cache.bordered_rect(
        (widget_id, 'g_tile', idx),
        graphics.to_gl_rect(preview_rect, ui.win_height),
        card_bg,
        card_bd,
        1.5 if selected else theme['border_width'],
        1,
        parent=clip_group,
        radii=tile_rad,
    )

    if has_visual:
        inner_box = (
            tx + 2.0, ty + 2.0,
            max(2.0, tw - 4.0), max(2.0, preview_h - 4.0),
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
                _fit_label(ui, lbl, tw - 6.0, sub_sz),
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
                _fit_label(ui, lbl, tw - 10.0, sub_sz),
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
        return

    fg = theme['text_on_accent'] if selected else theme['text']
    sub_fg = theme['text_on_accent'] if selected else theme['text_muted']
    if sub and preview_h >= 40.0:
        ui.cache.label(
            (widget_id, 'g_lbl', idx),
            _fit_label(ui, lbl, tw - 10.0, font_sz),
            tx + tw * 0.5, ui.win_height - (ty + preview_h * 0.40), fg,
            theme['font_name'], font_sz, 'center', 'center', 4,
            parent=clip_group,
        )
        ui.cache.label(
            (widget_id, 'g_sub', idx),
            _fit_label(ui, sub, tw - 10.0, sub_sz),
            tx + tw * 0.5, ui.win_height - (ty + preview_h * 0.66), sub_fg,
            theme['font_name'], sub_sz, 'center', 'center', 4,
            parent=clip_group,
        )
    elif lbl:
        ui.cache.label(
            (widget_id, 'g_lbl', idx),
            _fit_label(ui, lbl, tw - 10.0, font_sz),
            tx + tw * 0.5, ui.win_height - (ty + preview_h * 0.5), fg,
            theme['font_name'], font_sz, 'center', 'center', 4,
            parent=clip_group,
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
    r = theme['corner_radius']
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
    clip_group = ui.cache.get_scissor(
        (widget_id, 'gv_clip'),
        graphics.to_gl_scissor(view_rect, ui.win_height, ui.pixel_ratio),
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
    is_list = mode == 'list'

    exts_fn = getattr(ui.cache, 'supported_image_exts', None)
    image_exts = (
        exts_fn()
        if exts_fn is not None
        else frozenset({'.png', '.jpg', '.jpeg', '.bmp', '.gif'})
    )
    first_row = max(0, int((scroll_y - m['pad']) // max(1.0, m['stride_y'])))
    last_row = min(
        m['rows'] - 1,
        int((scroll_y + view_rect[3]) // max(1.0, m['stride_y'])) + 1,
    )
    for idx in range(
        first_row * m['cols'], min(count, (last_row + 1) * m['cols']),
    ):
        t_rect = _grid_tile_rect(rect, m, idx, scroll_y)
        selected = idx == cur_idx
        hovered = in_view and ui.point_in_rect(t_rect)
        parsed = _grid_extract_item(
            items[idx], image_key, color_key, label_key, subtitle_key,
            image_exts,
        )
        if is_list:
            _render_grid_list_row(
                ui, widget_id, idx, t_rect, m, parsed, selected, hovered,
                fit, tile_rad, inner_rad, clip_group,
            )
        else:
            _render_grid_tile(
                ui, widget_id, idx, t_rect, m, parsed, selected, hovered,
                fit, show_label, tile_rad, inner_rad, pill_r, clip_group,
            )
